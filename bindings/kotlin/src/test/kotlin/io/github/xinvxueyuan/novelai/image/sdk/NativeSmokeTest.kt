// Loads the bundled native library and calls into it through the generated
// binding, i.e. the same path a consumer takes. A JAR that compiles but has no
// API classes or no library for the host fails here instead of at runtime.

package io.github.xinvxueyuan.novelai.image.sdk

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class NativeSmokeTest {
    @Test
    fun `formatting credentials does not expose their values`() {
        NativeLoader.load()
        val secret = "example-secret-marker"
        for (creds in listOf(Credentials(secret, null, null), Credentials(null, secret, secret))) {
            assertTrue(secret !in creds.toString())
        }
    }

    @Test
    fun `native library loads and answers`() {
        NativeLoader.load()

        assertTrue(version().isNotBlank(), "version() must not be blank")
        // The exact size changes whenever NovelAI adds a model; what must hold
        // is that the catalog decodes and every entry is usable.
        val models = listModels()
        assertTrue(models.isNotEmpty(), "the model catalog is empty")
        assertTrue(
            models.all { it.id.isNotBlank() && it.ucPresets.isNotEmpty() },
            "a model entry failed to decode",
        )
        // 64 is the contract, not a magic number: `ARGON2_HASH_LEN` in
        // `crates/novelai-image-sdk/src/auth.rs` fixes the derived key length,
        // and a shorter result means the FFI round-trip lost bytes.
        assertEquals(
            64,
            deriveAccessKey("user@example.com", "hunter2").length,
            "unexpected access-key length",
        )
    }
}
