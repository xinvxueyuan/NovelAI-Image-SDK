cmake_minimum_required(VERSION 3.20)
# Synced from [workspace.package]. Keep the full release identifier; CMake's
# project(VERSION) only accepts numeric components.
set(NOVELAI_SDK_RELEASE_VERSION "0.3.3")
string(REGEX MATCH "^[0-9]+[.][0-9]+[.][0-9]+" novelai_project_version "${NOVELAI_SDK_RELEASE_VERSION}")
project(novelai_image_sdk_cpp VERSION "${novelai_project_version}" LANGUAGES CXX)

include(GNUInstallDirs)
include(CMakePackageConfigHelpers)
include("${CMAKE_CURRENT_SOURCE_DIR}/cmake/NovelAIRuntime.cmake")

add_library(novelai_image_sdk INTERFACE)
add_library(novelai::novelai_image_sdk ALIAS novelai_image_sdk)
target_include_directories(novelai_image_sdk INTERFACE
    $<BUILD_INTERFACE:${CMAKE_CURRENT_SOURCE_DIR}/include>
    $<INSTALL_INTERFACE:${CMAKE_INSTALL_INCLUDEDIR}>)
target_compile_features(novelai_image_sdk INTERFACE cxx_std_17)

set(NOVELAI_SDK_C_LIBRARY "" CACHE FILEPATH "Path to a locally built C ABI linker library")
set(NOVELAI_SDK_C_RUNTIME "" CACHE FILEPATH "Windows DLL paired with a custom import library")

if(NOVELAI_SDK_C_LIBRARY)
    set(native_lib "${NOVELAI_SDK_C_LIBRARY}")
else()
    if(WIN32 AND CMAKE_SIZEOF_VOID_P EQUAL 8 AND NOT
       "${CMAKE_GENERATOR_PLATFORM};${CMAKE_SYSTEM_PROCESSOR}" MATCHES "[Aa][Rr][Mm]")
        set(path "win-x64/novelai_image_sdk_c.dll.lib")
    elseif(APPLE OR CMAKE_SYSTEM_NAME STREQUAL "Linux")
        if(CMAKE_SYSTEM_PROCESSOR MATCHES "^(arm64|aarch64)$")
            set(arch arm64)
        elseif(CMAKE_SYSTEM_PROCESSOR MATCHES "^(x86_64|AMD64|amd64)$")
            set(arch x64)
        else()
            message(FATAL_ERROR "No packaged native library for ${CMAKE_SYSTEM_PROCESSOR}")
        endif()
        if(APPLE)
            set(path "mac-${arch}/libnovelai_image_sdk_c.dylib")
        else()
            set(path "linux-${arch}/libnovelai_image_sdk_c.so")
        endif()
    else()
        message(FATAL_ERROR "No packaged native library for this target; specify NOVELAI_SDK_C_LIBRARY")
    endif()
    set(native_lib "${CMAKE_CURRENT_SOURCE_DIR}/lib/${path}")
endif()
if(NOT EXISTS "${native_lib}")
    message(FATAL_ERROR "Missing C ABI library: ${native_lib}; specify NOVELAI_SDK_C_LIBRARY")
endif()

set(native_dll "${NOVELAI_SDK_C_RUNTIME}")
if(WIN32 AND NOT native_dll AND native_lib MATCHES "\\.dll\\.lib$")
    # Rust/MSVC places name.dll beside name.dll.lib.
    string(REGEX REPLACE "\\.lib$" "" native_dll "${native_lib}")
endif()
if(native_dll AND NOT EXISTS "${native_dll}")
    message(FATAL_ERROR "Missing C ABI runtime DLL: ${native_dll}; specify NOVELAI_SDK_C_RUNTIME")
endif()

novelai_import_native("${native_lib}" "${native_dll}")
target_link_libraries(novelai_image_sdk INTERFACE novelai::c_native)

option(NOVELAI_SDK_BUILD_TESTS "Build the C++ smoke test" OFF)
if(NOVELAI_SDK_BUILD_TESTS AND EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/tests/smoke.cpp")
    enable_testing()
    add_executable(novelai_smoke tests/smoke.cpp)
    target_link_libraries(novelai_smoke PRIVATE novelai_image_sdk)
    novelai_deploy_runtime(novelai_smoke)
    add_test(NAME novelai_smoke COMMAND novelai_smoke)
endif()

set(cmake_dir "${CMAKE_INSTALL_LIBDIR}/cmake/novelai-image-sdk")
get_filename_component(native_lib_name "${native_lib}" NAME)
get_filename_component(native_dll_name "${native_dll}" NAME)
install(DIRECTORY include/ DESTINATION "${CMAKE_INSTALL_INCLUDEDIR}")
install(FILES "${native_lib}" DESTINATION "${CMAKE_INSTALL_LIBDIR}")
if(native_dll)
    install(FILES "${native_dll}" DESTINATION "${CMAKE_INSTALL_BINDIR}")
endif()
install(TARGETS novelai_image_sdk EXPORT novelai_image_sdkTargets)
install(EXPORT novelai_image_sdkTargets NAMESPACE novelai:: DESTINATION "${cmake_dir}")
configure_package_config_file(cmake/novelai-image-sdkConfig.cmake.in
    "${CMAKE_CURRENT_BINARY_DIR}/novelai-image-sdkConfig.cmake"
    INSTALL_DESTINATION "${cmake_dir}" PATH_VARS CMAKE_INSTALL_LIBDIR CMAKE_INSTALL_BINDIR)
# Do not assume ABI compatibility between different 0.x patch releases.
# Retain CMake's architecture check: the installation contains a native library.
set(version_file "${CMAKE_CURRENT_BINARY_DIR}/novelai-image-sdkConfigVersion.cmake")
write_basic_package_version_file("${version_file}"
    VERSION "${NOVELAI_SDK_RELEASE_VERSION}" COMPATIBILITY ExactVersion)
if(NOT NOVELAI_SDK_RELEASE_VERSION STREQUAL PROJECT_VERSION)
    # A numeric request must not silently select a prerelease or other suffixed
    # build. Its full version is still reported to unversioned consumers.
    file(APPEND "${version_file}" "\nset(PACKAGE_VERSION_COMPATIBLE FALSE)\nset(PACKAGE_VERSION_EXACT FALSE)\n")
endif()
install(FILES "${CMAKE_CURRENT_BINARY_DIR}/novelai-image-sdkConfig.cmake"
    "${version_file}"
    cmake/NovelAIRuntime.cmake DESTINATION "${cmake_dir}")
