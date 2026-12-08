# NovelAI Image SDK for C++

Download `novelai-image-sdk-cpp-<version>.tar.gz` from the release, unpack it
beside your sources and add it:

```cmake
cmake_minimum_required(VERSION 3.20)
project(app LANGUAGES CXX)

add_subdirectory(third_party/novelai)
add_executable(app main.cpp)
target_link_libraries(app PRIVATE novelai::novelai_image_sdk)
```

`add_subdirectory` picks `lib/<platform>/` for the host automatically. For a
library you built yourself, pass `-DNOVELAI_SDK_C_LIBRARY=...`.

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
