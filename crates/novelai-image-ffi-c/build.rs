// The linker copies the dylib's install name into consumers. Do not embed
// Cargo's temporary build path in the C ABI shipped to downstream users.
fn main() {
    // Check the target, not the host running this build script.
    if std::env::var("CARGO_CFG_TARGET_OS").as_deref() == Ok("macos") {
        let install_name = "@rpath/libnovelai_image_sdk_c.dylib";
        println!("cargo::rustc-link-arg-cdylib=-Wl,-install_name,{install_name}");
    }
}
