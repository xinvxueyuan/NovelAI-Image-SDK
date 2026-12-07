// Loads the bundled native library and calls into it through the generated
// binding, i.e. the same path a consumer takes. A JAR that compiles but has no
// API classes or no library for the host fails here instead of at runtime.

package io.github.xinvxueyuan.novelai.image.sdk

import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertTrue

class NativeSmokeTest {
    @Test
    fun `native library loads and answers`() {
        NativeLoader.load()

        assertTrue(version().isNotBlank(), "version() must not be blank")
        assertEquals(15, listModels().size, "the model catalog is truncated")
        assertEquals(
            64,
            deriveAccessKey("user@example.com", "hunter2").length,
            "unexpected access-key length",
        )
    }
}
