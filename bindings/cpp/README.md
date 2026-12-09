# NovelAI Image SDK for C++

Download `novelai-image-sdk-cpp-<version>.tar.gz` from the release, unpack it
beside your sources and add it:

```cmake
cmake_minimum_required(VERSION 3.20)
project(app LANGUAGES CXX)

add_subdirectory(third_party/novelai)
add_executable(app main.cpp)
target_link_libraries(app PRIVATE novelai::novelai_image_sdk)
novelai_deploy_runtime(app) # copies the DLL beside app.exe on Windows
```

`add_subdirectory` picks `lib/<platform>/` for the host automatically. For a
library you built yourself, pass `-DNOVELAI_SDK_C_LIBRARY=...`. On Windows,
point this at the MSVC import library (`.dll.lib`); its sibling `.dll` is
deployed by the helper above. For a differently named import library, pass
`-DNOVELAI_SDK_C_RUNTIME=.../novelai_image_sdk_c.dll` too. Ship the copied
DLL with your executable. The helper is a no-op for static and non-Windows builds.

For an installed package, configure the unpacked SDK, install it to a prefix,
then supply that prefix to the consumer through `CMAKE_PREFIX_PATH`. Pin the
release you actually downloaded; different 0.x patch versions are not assumed
compatible:

```cmake
find_package(novelai-image-sdk 0.3.2 EXACT CONFIG REQUIRED) # example release
target_link_libraries(app PRIVATE novelai::novelai_image_sdk)
novelai_deploy_runtime(app)
```

CMake only accepts numeric version requests. For a suffixed release, use an
unversioned config lookup and check `novelai-image-sdk_VERSION` against the
full release identifier. An installed prefix may be moved before configuring
the consumer.

```cpp
#include <cstdio>

#include "novelai/image_sdk.hpp"

int main() {
    std::printf("sdk %s\n", novelai::version().c_str());

    novelai::Client client(R"({"token":"pst-..."})");
    const auto images = client.generate(R"({"prompt":"1girl, cinematic lighting"})");
    std::printf("%s\n", images.c_str());
}
```

The wrapper is header-only and has no JSON dependency: requests and results
are JSON strings, so use whichever library your project already has. Field
names match the other bindings (`prompt`, `negative_prompt`,
`character_prompts`, ...). Images come back as
`{"filename": "...", "data_base64": "..."}`.

Failures throw `novelai::Error`, which carries the raw envelope plus
`kind()`, `code()` and `explanation()`; `what()` is the formatted message
including NovelAI's ` [code X: explanation]` suffix.
