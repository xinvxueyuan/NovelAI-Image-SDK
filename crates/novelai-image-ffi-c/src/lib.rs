//! C ABI for `novelai-image-sdk`.
//!
//! Go, .NET and C++ share this surface. UniFFI's three generators pin three
//! different contract versions (0.31 / 0.32 / 0.33), so using them would mean
//! pinning the core three different ways. A small JSON call surface over the
//! blocking client has no such coupling and can be tested from every language.
//!
//! The protocol is deliberately tiny:
//!
//! ```text
//! nai_client_new(payload, &error)         -> handle | NULL
//! nai_call(handle, method, payload, &out) -> 0, out = {"ok":true,"value":...}
//!                                              | {"ok":false,"error":{...}}
//! nai_buffer_free(&out)
//! nai_client_free(handle)
//! ```
//!
//! `payload` is UTF-8 JSON; `handle` may be NULL for the stateless methods
//! (`version`, `list_models`, `error_explanation`, `derive_access_key`,
//! `browser_headers`).

mod call;
mod json;

#[cfg(test)]
mod tests;

use std::ffi::{CStr, c_char};
use std::panic::{AssertUnwindSafe, catch_unwind};

use novelai_image_sdk::blocking::BlockingNovAiClient;

/// A byte buffer owned by the SDK until [`nai_buffer_free`] is called.
#[repr(C)]
pub struct NaiBuffer {
    /// UTF-8 JSON, or `NULL` when `len` is zero.
    pub data: *mut u8,
    /// Number of valid bytes.
    pub len: usize,
    /// Capacity handed back to the allocator (equal to `len`).
    pub cap: usize,
}

impl NaiBuffer {
    fn empty() -> Self {
        Self {
            data: std::ptr::null_mut(),
            len: 0,
            cap: 0,
        }
    }

    fn from_vec(bytes: Vec<u8>) -> Self {
        if bytes.is_empty() {
            return Self::empty();
        }
        let mut boxed = bytes.into_boxed_slice();
        let len = boxed.len();
        let data = boxed.as_mut_ptr();
        std::mem::forget(boxed);
        Self {
            data,
            len,
            cap: len,
        }
    }
}

/// An opaque client handle.
pub struct NaiClient {
    client: BlockingNovAiClient,
}

/// Build a client from a JSON payload.
///
/// ```json
/// {"credentials":{"token":"..."},
///  "options":{"timeout_secs":120,"image_base_url":"https://..."}}
/// ```
///
/// Returns `NULL` on failure and, when `error` is not NULL, writes the same
/// error envelope [`nai_call`] uses into it.
///
/// # Safety
///
/// `payload` must be a NUL-terminated UTF-8 string or NULL. `error` must be
/// NULL or point at writable `NaiBuffer` storage.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn nai_client_new(
    payload: *const c_char,
    error: *mut NaiBuffer,
) -> *mut NaiClient {
    let outcome = catch_unwind(AssertUnwindSafe(|| {
        let payload = unsafe { read_string(payload) }?;
        call::new_client(payload)
    }));
    match outcome {
        Ok(Ok(client)) => {
            unsafe { write_buffer(error, NaiBuffer::empty()) };
            Box::into_raw(Box::new(NaiClient { client }))
        }
        Ok(Err(failure)) => {
            let envelope = json::error_envelope(&failure);
            unsafe { write_buffer(error, NaiBuffer::from_vec(envelope)) };
            std::ptr::null_mut()
        }
        Err(_) => {
            let envelope = json::panic_envelope();
            unsafe { write_buffer(error, NaiBuffer::from_vec(envelope)) };
            std::ptr::null_mut()
        }
    }
}

/// Release a handle returned by [`nai_client_new`].
///
/// # Safety
///
/// `client` must be NULL or a handle that has not been freed yet.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn nai_client_free(client: *mut NaiClient) {
    if client.is_null() {
        return;
    }
    drop(unsafe { Box::from_raw(client) });
}

/// Call a method and return a JSON envelope.
///
/// Writes the envelope into `out` and returns 0, or returns -1 when `out` is
/// NULL. The envelope itself carries success or failure:
///
/// ```text
/// {"ok":true,"value":...} | {"ok":false,"error":{"kind":...,"reason":...}}
/// ```
///
/// # Safety
///
/// `client` must be NULL or a live handle; `method` must be a NUL-terminated
/// UTF-8 string; `payload` must be a NUL-terminated UTF-8 string or NULL;
/// `out` must point at writable `NaiBuffer` storage.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn nai_call(
    client: *const NaiClient,
    method: *const c_char,
    payload: *const c_char,
    out: *mut NaiBuffer,
) -> i32 {
    if out.is_null() {
        return -1;
    }
    let bytes = catch_unwind(AssertUnwindSafe(|| {
        let method = match unsafe { read_string(method) } {
            Ok(Some(method)) => method,
            Ok(None) => {
                return json::error_envelope(&json::failure("validation", "method is NULL", None));
            }
            Err(failure) => return json::error_envelope(&failure),
        };
        let payload = match unsafe { read_string(payload) } {
            Ok(payload) => payload,
            Err(failure) => return json::error_envelope(&failure),
        };
        let handle = if client.is_null() {
            None
        } else {
            Some(unsafe { &*client })
        };
        match call::dispatch(handle, method, payload) {
            Ok(value) => json::ok_envelope(value),
            Err(failure) => json::error_envelope(&failure),
        }
    }))
    .unwrap_or_else(|_| json::panic_envelope());
    unsafe { write_buffer(out, NaiBuffer::from_vec(bytes)) };
    0
}

/// Release a buffer returned by [`nai_call`] or [`nai_client_new`].
///
/// # Safety
///
/// `buffer` must point at a buffer this library filled and not freed yet.
#[unsafe(no_mangle)]
pub unsafe extern "C" fn nai_buffer_free(buffer: *mut NaiBuffer) {
    if buffer.is_null() {
        return;
    }
    let value = unsafe { std::ptr::replace(buffer, NaiBuffer::empty()) };
    if value.data.is_null() || value.cap == 0 {
        return;
    }
    drop(unsafe { Vec::from_raw_parts(value.data, value.len, value.cap) });
}

/// # Safety
///
/// `ptr` must be NULL or NUL-terminated.
unsafe fn read_string<'a>(ptr: *const c_char) -> Result<Option<&'a str>, json::Failure> {
    if ptr.is_null() {
        return Ok(None);
    }
    unsafe { CStr::from_ptr(ptr) }
        .to_str()
        .map(Some)
        .map_err(|error| json::failure("validation", format!("input is not UTF-8: {error}"), None))
}

/// # Safety
///
/// `ptr` must be NULL or writable `NaiBuffer` storage.
unsafe fn write_buffer(ptr: *mut NaiBuffer, buffer: NaiBuffer) {
    if !ptr.is_null() {
        unsafe { ptr.write(buffer) };
    }
}
