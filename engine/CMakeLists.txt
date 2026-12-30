cmake_minimum_required(VERSION 3.25)
project(soundcard_engine LANGUAGES C CXX)

# The build's version (../packaging/scm_version.cmake; framework_plan.md, Section 38.12), for the engine's Windows
# version resource: the package's when built as part of it, else found here.
if(NOT DEFINED SCM_VERSION)
    include("${CMAKE_CURRENT_SOURCE_DIR}/../packaging/scm_version.cmake")
    scm_version("${CMAKE_CURRENT_SOURCE_DIR}")
endif()

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

option(ENGINE_ASAN "Build with AddressSanitizer (MSVC: /fsanitize=address; use a build type without /RTC)" OFF)
option(ENGINE_TSAN "Build with ThreadSanitizer (Clang or GCC on Linux or macOS only)" OFF)

# ASIO support from Steinberg's ASIO SDK 2.3.5, whose host files the repository holds in third_party/asiosdk (SOURCE.md
# there), used under the SDK's GPLv3 option: a build with ENGINE_WITH_ASIO is distributed under GPLv3 (framework_plan.md,
# Sections 38.4 and 110). Windows only. The three host-side sources are compiled into asio_sdk in a directory of its
# own (cmake/asio_sdk), added here before the engine's directory-wide options and definitions; the Windows audio layer
# links it, and its code sees SCM_ASIO.
option(ENGINE_WITH_ASIO "Build ASIO support from the Steinberg ASIO SDK (GPLv3 option)" OFF)
set(ASIO_SDK_DIR "${CMAKE_CURRENT_SOURCE_DIR}/third_party/asiosdk" CACHE PATH
    "Folder of the ASIO SDK, the one that contains common/asio.h")
if(ENGINE_WITH_ASIO)
    if(NOT WIN32)
        message(FATAL_ERROR "ENGINE_WITH_ASIO is ON, but ASIO is a Windows interface: configure without it here.")
    endif()
    if(NOT EXISTS "${ASIO_SDK_DIR}/common/asio.h")
        message(FATAL_ERROR "ENGINE_WITH_ASIO is ON, but ${ASIO_SDK_DIR}/common/asio.h was not found. The repository "
                            "holds the SDK's host files in third_party/asiosdk: check that the folder is complete, or "
                            "set ASIO_SDK_DIR to another copy of the SDK.")
    endif()
    add_subdirectory(cmake/asio_sdk)
    message(STATUS "ASIO SDK in ${ASIO_SDK_DIR}; builds with ASIO are distributed under GPLv3")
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

# The portable core: ring, block records, events, shared-memory layout, packet ingest, FFT, spectrum,
# generator, output ring, demodulator and delay estimator. It uses no operating-system interface, so it also builds on Linux (the linux-tsan preset).
add_library(engine_core STATIC
    src/harmonic_sum.cpp
    src/sample.cpp
    src/ingest.cpp
    src/asio_core.cpp
    src/fft.cpp
    src/spectrum.cpp
    src/correlation.cpp
    src/generator.cpp
    src/output.cpp
    src/demod.cpp
    src/harmonics.cpp
    src/harmonics_command.cpp
    src/xcorr.cpp
    src/xspectrum.cpp
    src/trigger.cpp
    src/rec_trigger.cpp
    src/fra.cpp
    src/fra_run.cpp
    src/gen_commands.cpp
    src/gen_filter.cpp
    src/gen_mod.cpp
    src/sysfx_journal.cpp
    src/live.cpp
    src/db_levels.cpp
    src/db_levels_log.cpp
    src/pll.cpp
    src/lockin.cpp
    src/zoom.cpp
    src/feedback.cpp
    src/meters.cpp
    src/passthrough.cpp
    src/persistence.cpp
    src/scope_average.cpp
    src/vector_kernels.cpp
    src/input_filter.cpp
    src/codec_parse.cpp
    src/pw_parse.cpp
    src/tool_message.cpp)
# The byte conversion has two separate rounding steps. Fusing 255*sqrt(s)+0.5 can
# change pixels at a half-code boundary on processors with FMA (including AArch64). The FIR over blocks fuses only where
# it says so (plan Section 71), and the streaming filter's other arithmetic (gen_filter.cpp) stays as written, so that a
# stream filtered a block at a time gives the values frame by frame gives, with every compiler.
if(NOT MSVC)
    set_source_files_properties(src/vector_kernels.cpp src/gen_filter.cpp src/gen_mod.cpp PROPERTIES COMPILE_OPTIONS "-ffp-contract=off")
endif()
# The dB levels' logarithm (src/db_levels_log.cpp; performance_review.md, "The dB conversion timed", the user's choice
# L1): GCC and MSVC call their own vector log10 only under fast-math, given to this one file's compilation and never to
# the link (GCC's -ffast-math there would add crtfastmath.o, which flushes subnormal numbers in the whole program).
# clang uses neither vector library, and the file holds a portable logarithm for it, built as the rest are.
if(MSVC)
    set_source_files_properties(src/db_levels_log.cpp PROPERTIES COMPILE_OPTIONS "/fp:fast")
elseif(CMAKE_CXX_COMPILER_ID STREQUAL "GNU")
    set_source_files_properties(src/db_levels_log.cpp PROPERTIES COMPILE_OPTIONS "-ffast-math")
endif()
target_include_directories(engine_core PUBLIC src)
# The harmonic playback's sum (framework_plan.md, Section 133.4): on x86-64 a second copy built for AVX2 and FMA, which
# harmonic_sum.cpp chooses at run time on the processors and systems that have them; that file includes nothing the
# rest of the engine shares, so no code built for AVX2 reaches a processor without it.
if(CMAKE_SYSTEM_PROCESSOR MATCHES "^(x86_64|AMD64|amd64|x64|X64)$")
    target_sources(engine_core PRIVATE src/harmonic_sum_avx2.cpp)
    target_compile_definitions(engine_core PRIVATE SCM_HARMONIC_AVX2)
    if(MSVC)
        set_source_files_properties(src/harmonic_sum_avx2.cpp PROPERTIES COMPILE_OPTIONS "/arch:AVX2")
    else()
        set_source_files_properties(src/harmonic_sum_avx2.cpp PROPERTIES COMPILE_OPTIONS "-mavx2;-mfma")
    endif()
endif()
# yyjson (MIT licence), the gateway's copy (gateway/third_party/yyjson): reads PipeWire's pw-dump output for the
# input's controls (interfaces.md, Section 28).
set(SCM_YYJSON_DIR ${CMAKE_CURRENT_SOURCE_DIR}/../gateway/third_party/yyjson)
add_library(engine_yyjson STATIC ${SCM_YYJSON_DIR}/yyjson.c)
target_include_directories(engine_yyjson SYSTEM PUBLIC ${SCM_YYJSON_DIR})
target_link_libraries(engine_core PUBLIC engine_yyjson)
# pocketfft (BSD-3), vendored at a fixed upstream commit; see third_party/pocketfft/README.md.
target_include_directories(engine_core SYSTEM PUBLIC third_party/pocketfft)
# FFTW 3.3.10 (GPL-2.0-or-later) for the double-precision transforms (fft.h; framework_plan.md, Section 73): the static
# FFTW that packaging/build_deps_* builds, found through FFTW3_ROOT (its install folder). Without it, pocketfft.
option(ENGINE_FFTW "Use the static FFTW found through FFTW3_ROOT for the double-precision transforms" OFF)
# oneMKL instead, linked dynamically, found through MKL_ROOT (cmake/scm_mkl.cmake; framework_plan.md, Section 94).
option(ENGINE_MKL "Use oneMKL, dynamically linked, found through MKL_ROOT, instead of FFTW" OFF)
# PFFFT for its lengths with pocketfft for the others, the Android build's choice (third_party/pffft, BSD-style licence;
# cmake/scm_pffft.cmake; framework_plan.md, Section 159.34): AArch64 only, where its NEON code takes any alignment.
option(ENGINE_PFFFT "Use PFFFT (AArch64 only) for its lengths and pocketfft for the others" OFF)
if((ENGINE_FFTW AND ENGINE_MKL) OR (ENGINE_PFFFT AND (ENGINE_FFTW OR ENGINE_MKL)))
    message(FATAL_ERROR "ENGINE_FFTW, ENGINE_MKL and ENGINE_PFFFT: the double-precision transform is one of them")
endif()
if(ENGINE_FFTW)
    find_package(FFTW3 CONFIG REQUIRED)
    target_compile_definitions(engine_core PUBLIC SCM_FFTW)
    target_link_libraries(engine_core PUBLIC FFTW3::fftw3)
    message(STATUS "Engine FFT: FFTW ${FFTW3_VERSION} from ${FFTW3_DIR}")
elseif(ENGINE_MKL)
    include(cmake/scm_mkl.cmake)
    scm_link_mkl(engine_core)
elseif(ENGINE_PFFFT)
    include(cmake/scm_pffft.cmake)
    scm_add_pffft(engine_pffft "${CMAKE_CURRENT_SOURCE_DIR}/third_party/pffft")
    target_compile_definitions(engine_core PUBLIC SCM_PFFFT)
    target_link_libraries(engine_core PUBLIC engine_pffft)
    message(STATUS "Engine FFT: PFFFT 1.3.2 for its lengths, pocketfft for the others")
else()
    message(STATUS "Engine FFT: pocketfft")
endif()
target_link_libraries(engine_core PUBLIC Threads::Threads)

# The platform layer (framework plan, Section 37.3), in two parts. engine_base: the names' prefix, the clocks, the
# console's stop and the shared memory (platform.h, shm.h), the engine directory (engine_dir.h) and the crash report
# (crash_report.h), which call nothing of the processing core; the launcher links it alone, so that it takes nothing of
# engine_core or of the FFT library behind it (framework_plan.md, Section 43.3, item 4). engine_platform: the engine
# host (engine_host.h), on engine_base and engine_core.
if(WIN32)
    add_library(engine_base STATIC src/platform_win.cpp src/shm_win.cpp src/engine_dir.cpp src/crash_report.cpp)
    # ole32: COM for the threads (platform_win.cpp); dbghelp: the crash report's stack walk
    target_link_libraries(engine_base PUBLIC ole32 dbghelp)
elseif(ANDROID)
    # Android (framework_plan.md, Sections 159.9 and 159.10): bionic has no POSIX shared-memory objects and no separate
    # librt, so the mappings are ASharedMemory regions (shm_android.cpp, libandroid); the crash report names each
    # frame's module through dladdr (libdl).
    add_library(engine_base STATIC src/platform_posix.cpp src/shm_android.cpp src/engine_dir.cpp src/crash_report.cpp)
    target_link_libraries(engine_base PUBLIC android ${CMAKE_DL_LIBS})
else()
    add_library(engine_base STATIC src/platform_posix.cpp src/shm_posix.cpp src/engine_dir.cpp src/crash_report.cpp)
    # shm_open lives in librt with glibc before 2.34 and in libc since; linking rt is harmless on both.
    target_link_libraries(engine_base PUBLIC rt)
endif()
target_include_directories(engine_base PUBLIC src)
target_link_libraries(engine_base PUBLIC Threads::Threads)  # pthread_sigmask (platform_posix.cpp)
add_library(engine_platform STATIC src/engine_host.cpp)
target_link_libraries(engine_platform PUBLIC engine_base engine_core)

# The Windows audio layer: WASAPI devices, streams and the endpoints' enhancements.
if(WIN32)
    add_library(engine_win STATIC
        src/wasapi_devices.cpp
        src/wasapi_stream.cpp
        src/wasapi_sysfx.cpp
        src/wasapi_input_controls.cpp
        src/device_list.cpp)
    target_link_libraries(engine_win PUBLIC engine_platform ole32 avrt shell32)
    if(ENGINE_WITH_ASIO)
        # The ASIO host (asio_host.h: the control thread, the driver list and a driver's description) and its probe
        # (framework_plan.md, Section 110.12, step 4), and the ASIO stream (asio_stream.h, step 5), whose work at each
        # switch is the portable core's (asio_core.h, in engine_core).
        target_sources(engine_win PRIVATE src/asio_host.cpp src/asio_stream.cpp)
        target_link_libraries(engine_win PUBLIC asio_sdk user32)
        target_compile_definitions(engine_win PUBLIC SCM_ASIO)
        add_executable(asio_probe apps/asio_probe.cpp)
        target_link_libraries(asio_probe PRIVATE engine_win)
    endif()

    add_executable(engine apps/engine_main.cpp)
    target_link_libraries(engine PRIVATE engine_win)
    scm_version_resource(engine "soundcardlab engine")
    # the program's icon, the drawing with an E (packaging/make_icons.py; framework_plan.md, Section 177)
    include("${CMAKE_CURRENT_SOURCE_DIR}/../packaging/app_icon.cmake")
    scm_icon_resource(engine engine.ico)
elseif(ANDROID)
    # The Android audio layer (framework_plan.md, Sections 159.9 and 159.13): AAudio behind audio.h (aaudio_stream.h),
    # libaaudio from API 26, the phone's default devices. No system effects to switch (sysfx_none.cpp) and no input
    # controls (input_controls_none.cpp); the output's volume and the input's effects as the app reports them
    # (android_reports.cpp, Section 159.28).
    add_library(engine_android STATIC
        src/aaudio_stream.cpp
        src/android_reports.cpp
        src/sysfx_none.cpp
        src/input_controls_none.cpp
        src/device_list.cpp)
    target_link_libraries(engine_android PUBLIC engine_platform aaudio)

    # The engine twice (Section 159.10): a program for runs from adb's shell, and a shared library, libengine.so, which
    # the app's engine service loads and whose entry function scm_engine_main it calls on a thread of its own process.
    add_executable(engine apps/engine_main.cpp)
    target_link_libraries(engine PRIVATE engine_android)
    add_library(engine_library SHARED apps/engine_main.cpp)
    target_compile_definitions(engine_library PRIVATE SCM_PROGRAM_LIBRARY)
    set_target_properties(engine_library PROPERTIES OUTPUT_NAME engine)
    target_link_libraries(engine_library PRIVATE engine_android)
elseif(CMAKE_SYSTEM_NAME STREQUAL "Linux")
    # The Linux audio layer (framework plan, Section 37): ALSA for both modes, the card's own PCM for exclusive use
    # and PipeWire's ALSA plugin (the PCM "default") for shared use. Needs ALSA's headers (libasound2-dev,
    # alsa-lib-devel; engine/README.md).
    find_package(PkgConfig REQUIRED)
    pkg_check_modules(ALSA REQUIRED IMPORTED_TARGET alsa)
    add_library(engine_linux STATIC
        src/alsa_devices.cpp
        src/alsa_stream.cpp
        src/sysfx_none.cpp
        src/alsa_input_controls.cpp
        src/tool_run_posix.cpp
        src/device_list.cpp)
    target_link_libraries(engine_linux PUBLIC engine_platform PkgConfig::ALSA)

    add_executable(engine apps/engine_main.cpp)
    target_link_libraries(engine PRIVATE engine_linux)
endif()

# Atomics for clients that read and write the engine's shared-memory mappings: the Python client of the checks
# (frontend/scm_client/atomics.py). No program loads it, so it is built with the check programs (the target
# `diagnostics`, below) or by its name, not by the default target (interfaces.md, Section 7.2).
add_library(shm_access SHARED EXCLUDE_FROM_ALL src/shm_access.cpp)

# fft_wisdom, with FFTW only: measures FFTW's plans into the wisdom file that the engine and the gateway read
# (apps/fft_wisdom.cpp; framework_plan.md, Section 98). oneMKL and pocketfft measure nothing.
if(ENGINE_FFTW)
    add_executable(fft_wisdom apps/fft_wisdom.cpp)
    target_link_libraries(fft_wisdom PRIVATE engine_core)
endif()

# The check programs and tools (diagnostics/README.md), built on request: the target `diagnostics` or each by name.
add_subdirectory(diagnostics EXCLUDE_FROM_ALL)
add_dependencies(diagnostics shm_access)  # the Python checks' helper library comes with the check programs
