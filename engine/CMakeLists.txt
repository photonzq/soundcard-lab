cmake_minimum_required(VERSION 3.25)
project(soundcard_engine LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

option(ENGINE_ASAN "Build with AddressSanitizer (MSVC: /fsanitize=address; use a build type without /RTC)" OFF)
option(ENGINE_TSAN "Build with ThreadSanitizer (Clang or GCC on Linux or macOS only)" OFF)

# ASIO support from Steinberg's ASIO SDK, used under the SDK's GPLv3 option: a build with ENGINE_WITH_ASIO is
# distributed under GPLv3. The SDK is not part of the repository; unpack it into third_party/asiosdk (ignored by git)
# or point ASIO_SDK_DIR at it. Nothing uses it yet; the first prototypes use WASAPI.
option(ENGINE_WITH_ASIO "Build ASIO support from the Steinberg ASIO SDK (GPLv3 option)" OFF)
set(ASIO_SDK_DIR "${CMAKE_CURRENT_SOURCE_DIR}/third_party/asiosdk" CACHE PATH
    "Folder of the unpacked ASIO SDK, the one that contains common/asio.h")
if(ENGINE_WITH_ASIO)
    if(NOT EXISTS "${ASIO_SDK_DIR}/common/asio.h")
        message(FATAL_ERROR "ENGINE_WITH_ASIO is ON, but ${ASIO_SDK_DIR}/common/asio.h was not found. Download the "
                            "SDK from https://www.steinberg.net/asiosdk and unpack it there, or set ASIO_SDK_DIR.")
    endif()
    message(STATUS "ASIO SDK found in ${ASIO_SDK_DIR}; builds with ASIO are distributed under GPLv3")
endif()

if(MSVC)
    add_compile_options(/W4 /permissive- /utf-8 /EHsc)
    if(ENGINE_ASAN)
        # AddressSanitizer cannot be combined with /RTC, /ZI, incremental linking or edit-and-continue.
        add_compile_options(/fsanitize=address)
        add_link_options(/INCREMENTAL:NO)
    endif()
else()
    add_compile_options(-Wall -Wextra)
    if(ENGINE_ASAN)
        add_compile_options(-fsanitize=address -fno-omit-frame-pointer)
        add_link_options(-fsanitize=address)
    endif()
    if(ENGINE_TSAN)
        add_compile_options(-fsanitize=thread)
        add_link_options(-fsanitize=thread)
    endif()
endif()

find_package(Threads REQUIRED)

# The portable core: ring buffer and oscillator (headers only).
add_library(engine_core INTERFACE)
target_include_directories(engine_core INTERFACE src)

# Check runner for the core.
add_executable(core_checks checks/core_checks.cpp)
target_link_libraries(core_checks PRIVATE engine_core Threads::Threads)
