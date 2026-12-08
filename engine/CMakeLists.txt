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
    # C4324: padding from alignas is intended (counts on their own cache lines).
    add_compile_options(/W4 /permissive- /utf-8 /EHsc /wd4324)
    add_compile_definitions(NOMINMAX WIN32_LEAN_AND_MEAN _CRT_SECURE_NO_WARNINGS)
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

# The portable core: ring, block records, events, shared-memory layout, packet ingest, test source, FFT, spectrum,
# generator, output ring, demodulator and delay estimator. It uses no operating-system interface, so it also builds on Linux (the linux-tsan preset).
add_library(engine_core STATIC
    src/sample.cpp
    src/ingest.cpp
    src/test_source.cpp
    src/fft.cpp
    src/spectrum.cpp
    src/generator.cpp
    src/output.cpp
    src/demod.cpp
    src/xcorr.cpp
    src/xspectrum.cpp
    src/trigger.cpp
    src/fra.cpp
    src/fra_run.cpp
    src/sysfx_journal.cpp
    src/live.cpp
    src/pll.cpp
    src/lockin.cpp)
target_include_directories(engine_core PUBLIC src)
# pocketfft (BSD-3), vendored at a fixed upstream commit; see third_party/pocketfft/README.md.
target_include_directories(engine_core SYSTEM PUBLIC third_party/pocketfft)
target_link_libraries(engine_core PUBLIC Threads::Threads)

# Check runner for the core.
add_executable(core_checks checks/core_checks.cpp)
target_link_libraries(core_checks PRIVATE engine_core)

# Check runner for signal generation and processing (generator, spectrum, trigger, frequency response).
add_executable(dsp_checks checks/dsp_checks.cpp)
target_link_libraries(dsp_checks PRIVATE engine_core)

# The Windows parts: named mappings, the engine host, WASAPI devices and streams.
if(WIN32)
    add_library(engine_win STATIC
        src/shm_win.cpp
        src/engine_host.cpp
        src/wasapi_devices.cpp
        src/wasapi_stream.cpp
        src/wasapi_sysfx.cpp
        src/device_list.cpp)
    target_link_libraries(engine_win PUBLIC engine_core ole32 avrt shell32)

    add_executable(sysfx_tool tools/sysfx_tool.cpp)
    target_link_libraries(sysfx_tool PRIVATE engine_win)

    add_executable(device_lister tools/device_lister.cpp)
    target_link_libraries(device_lister PRIVATE engine_win)

    add_executable(fft_demo apps/fft_demo.cpp)
    target_link_libraries(fft_demo PRIVATE engine_win)

    add_executable(loopback_probe apps/loopback_probe.cpp)
    target_link_libraries(loopback_probe PRIVATE engine_win)
endif()

# The command path (notes/framework/interfaces.md): render-time tone changes in the core, the command and directory
# mappings, the helper library for clients without atomic operations of their own, the engine executable, the layout
# dump for clients in other languages, and the checks of the command path.
target_sources(engine_core PRIVATE src/gen_commands.cpp)
add_library(shm_access SHARED src/shm_access.cpp)
add_executable(command_checks checks/command_checks.cpp)
target_link_libraries(command_checks PRIVATE engine_core)
if(WIN32)
    target_sources(engine_win PRIVATE src/engine_dir.cpp)
    add_executable(engine apps/engine_main.cpp)
    target_link_libraries(engine PRIVATE engine_win)
    add_executable(layout_dump tools/layout_dump.cpp)
    target_link_libraries(layout_dump PRIVATE engine_win)
endif()
