// SPDX-FileCopyrightText: 2026 NovelAI Image SDK contributors
// SPDX-License-Identifier: MIT
import io.github.xinvxueyuan.novelai.image.sdk.NativeLoader;
import io.github.xinvxueyuan.novelai.image.sdk.Novelai_image_sdk_ffiKt;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.Arrays;

class ReleaseJarSmoke {
    public static void main(String[] args) throws Exception {
        String library = "libnovelai_image_sdk_ffi.so";
        NativeLoader.load();
        Path extracted = Path.of(System.getProperty("jna.library.path")).resolve(library);
        try (var resource = NativeLoader.class.getResourceAsStream("/" + args[1] + "/" + library)) {
            if (resource == null || !Arrays.equals(resource.readAllBytes(), Files.readAllBytes(extracted))) {
                throw new AssertionError("did not extract the expected architecture from the runtime JAR");
            }
        }
        String version = Novelai_image_sdk_ffiKt.version();
        if (!args[0].equals(version) || Novelai_image_sdk_ffiKt.listModels().isEmpty()) {
            throw new AssertionError("native SDK version/catalog mismatch: " + version);
        }
        System.out.println(args[1] + " packaged JNI/JNA calls OK: " + version);
    }
}
