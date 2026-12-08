cmake_minimum_required(VERSION 3.20)
project(novelai_image_sdk_cpp VERSION 0.3.1 LANGUAGES CXX)

add_library(novelai_image_sdk INTERFACE)
add_library(novelai::novelai_image_sdk ALIAS novelai_image_sdk)
target_include_directories(novelai_image_sdk INTERFACE
    $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
    $<INSTALL_INTERFACE:include>)
target_compile_features(novelai_image_sdk INTERFACE cxx_std_17)

set(NOVELAI_SDK_C_LIBRARY "" CACHE FILEPATH
    "Path to the novelai_image_sdk_c library built by cargo")

if(NOVELAI_SDK_C_LIBRARY)
    # A source build points at target/release directly.
    target_link_libraries(novelai_image_sdk INTERFACE "${NOVELAI_SDK_C_LIBRARY}")
else()
    # The release tarball carries lib/<platform>/ beside include/. Pick the one
    # that matches the host, the way the Go module and the NuGet package do.
    if(WIN32)
        set(novelai_platform win-x64)
        set(novelai_library novelai_image_sdk_c.dll.lib)
    elseif(APPLE)
        if(CMAKE_SYSTEM_PROCESSOR MATCHES "arm64|aarch64")
            set(novelai_platform mac-arm64)
        else()
            set(novelai_platform mac-x64)
        endif()
        set(novelai_library libnovelai_image_sdk_c.dylib)
    else()
        if(CMAKE_SYSTEM_PROCESSOR MATCHES "arm64|aarch64")
            set(novelai_platform linux-arm64)
        else()
            set(novelai_platform linux-x64)
        endif()
        set(novelai_library libnovelai_image_sdk_c.so)
    endif()

    set(novelai_library_path "${CMAKE_CURRENT_SOURCE_DIR}/lib/${novelai_platform}/${novelai_library}")
    if(NOT EXISTS "${novelai_library_path}")
        message(FATAL_ERROR
            "no native library for ${novelai_platform}; expected ${novelai_library_path}. "
            "Set NOVELAI_SDK_C_LIBRARY to the library built by "
            "`cargo build -p novelai-image-ffi-c --release`.")
    endif()
    target_link_libraries(novelai_image_sdk INTERFACE "${novelai_library_path}")
endif()

option(NOVELAI_SDK_BUILD_TESTS "Build the C++ smoke test" OFF)
if(NOVELAI_SDK_BUILD_TESTS AND EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/tests/smoke.cpp")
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
