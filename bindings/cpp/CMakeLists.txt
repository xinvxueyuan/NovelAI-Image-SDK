cmake_minimum_required(VERSION 3.20)
project(novelai_image_sdk_cpp LANGUAGES CXX)

add_library(novelai_image_sdk INTERFACE)
target_include_directories(novelai_image_sdk INTERFACE
    $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
    $<INSTALL_INTERFACE:include>)
target_compile_features(novelai_image_sdk INTERFACE cxx_std_17)

# `NOVELAI_SDK_C_LIBRARY` points at the static/shared library built by
# `cargo build -p novelai-image-ffi-c`. The packaged release uses
# `lib/<platform>/libnovelai_image_sdk_c.a` instead.
if(NOVELAI_SDK_C_LIBRARY)
    target_link_libraries(novelai_image_sdk INTERFACE "${NOVELAI_SDK_C_LIBRARY}")
endif()

option(NOVELAI_SDK_BUILD_TESTS "Build the C++ smoke test" OFF)
if(NOVELAI_SDK_BUILD_TESTS)
    enable_testing()
    add_executable(novelai_smoke tests/smoke.cpp)
    target_link_libraries(novelai_smoke PRIVATE novelai_image_sdk)
    add_test(NAME novelai_smoke COMMAND novelai_smoke)
endif()

include(GNUInstallDirs)
install(DIRECTORY include/ DESTINATION ${CMAKE_INSTALL_INCLUDEDIR})
install(TARGETS novelai_image_sdk EXPORT novelai_image_sdkTargets)
install(EXPORT novelai_image_sdkTargets
    NAMESPACE novelai::
    DESTINATION ${CMAKE_INSTALL_LIBDIR}/cmake/novelai-image-sdk)
