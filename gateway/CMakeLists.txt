cmake_minimum_required(VERSION 3.25)
project(soundcard_gateway LANGUAGES C CXX)

# The compiled gateway between the engine's shared memory and the pages (notes/framework/framework_plan.md, Section 36):
# a port of frontend/gateway.py. It includes the engine's own layout headers (engine/src) and serves frontend/web.

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

set(ENGINE_SRC "${CMAKE_CURRENT_SOURCE_DIR}/../engine/src")
set(WEB_DIR "${CMAKE_CURRENT_SOURCE_DIR}/../frontend/web")

# CivetWeb (MIT licence): HTTP and WebSocket, without TLS, CGI, Lua, server-side includes or access to files. Local
# changes in README.md, "CivetWeb". USE_IPV6 builds in its IPv6 listening, which the gateway uses only when asked
# (--ipv6 or an IPv6 address in --host; src/listen_address.h). NO_FILES and NO_FILESYSTEMS (notes/framework/
# framework_plan.md, Section 168) leave out everything of CivetWeb that reaches files: the mapping of addresses to a
# document root with WebDAV, the authentication by password files (these two hold CivetWeb's uses of MD5 in a server
# without TLS), the directory listings, the log files and mg_send_file; the gateway sends its files itself
# (src/server.cpp: http_send_file for the pages, http_send_download for the data folder's files).
add_library(civetweb STATIC third_party/civetweb/civetweb.c)
target_include_directories(civetweb PUBLIC third_party/civetweb)
target_compile_definitions(civetweb PUBLIC NO_SSL USE_WEBSOCKET NO_CGI NO_CACHING USE_IPV6 NO_FILES NO_FILESYSTEMS)
# Without file access CivetWeb has no error log file and no access log file, and takes both functions from outside:
# civetweb_local/external_mg_cry_internal_impl.inl and external_log_access.inl, its own functions without the files,
# so that its error messages still reach the gateway's log_message callback.
target_compile_definitions(civetweb PRIVATE MG_EXTERNAL_FUNCTION_mg_cry_internal_impl MG_EXTERNAL_FUNCTION_log_access)
target_include_directories(civetweb PRIVATE civetweb_local)
if(MSVC)
    target_compile_options(civetweb PRIVATE /W0)
    target_compile_definitions(civetweb PRIVATE _CRT_SECURE_NO_WARNINGS)
    # /O2 puts each function in its own section (/Gy), and a release link drops those that nothing calls (/OPT:REF)
else()
    target_compile_options(civetweb PRIVATE -w)
    # Each function and datum in its own section, and every program or library that links CivetWeb links with
    # --gc-sections, which drops the sections that nothing calls: what NO_FILESYSTEMS leaves of CivetWeb that the
    # gateway never calls (its public mg_md5 and the MD5 behind it, the functions that write password files) is then
    # not in the gateway at all, as with MSVC (Section 168).
    target_compile_options(civetweb PRIVATE -ffunction-sections -fdata-sections)
    target_link_options(civetweb INTERFACE "LINKER:--gc-sections")
endif()

# yyjson (MIT licence): JSON reading and writing.
add_library(yyjson STATIC third_party/yyjson/yyjson.c)
target_include_directories(yyjson PUBLIC third_party/yyjson)
# Every reading (a preset, a page message, a calibration or an impedance set, the store) refuses JSON nested deeper
# than 64 levels, the user's choice (notes/framework/framework_plan.md, Section 147.5, fix A): a value nested some
# 10^4 deep would otherwise overflow the stack where it is copied by recursion. The program's own JSON nests 11 deep
# at most. yyjson leaves the outermost array or object out of its count and refuses a nested level at or above its
# limit, so 64 lets 64 levels through, the outermost one included (preset_check.cpp, check_nesting_limit).
target_compile_definitions(yyjson PUBLIC YYJSON_READER_DEPTH_LIMIT=64)

file(GLOB GATEWAY_SOURCES CONFIGURE_DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/src/*.cpp")
list(REMOVE_ITEM GATEWAY_SOURCES "${CMAKE_CURRENT_SOURCE_DIR}/src/main.cpp")
# the crash report (crash_report.h): the engine's, for the gateway and the recorder; and the dB levels of the
# spectrogram's rows (db_levels.h), the engine's own conversion
set(ENGINE_SHARED "${ENGINE_SRC}/fft.cpp" "${ENGINE_SRC}/crash_report.cpp" "${ENGINE_SRC}/db_levels.cpp"
    "${ENGINE_SRC}/db_levels_log.cpp")
# as engine/CMakeLists.txt builds it: fast-math for this one file's compilation under GCC and MSVC, which then call
# their own vector log10, never for the link; clang builds the portable logarithm the file holds for it as the rest are
# built
if(MSVC)
    set_source_files_properties("${ENGINE_SRC}/db_levels_log.cpp" PROPERTIES COMPILE_OPTIONS "/fp:fast")
elseif(CMAKE_CXX_COMPILER_ID STREQUAL "GNU")
    set_source_files_properties("${ENGINE_SRC}/db_levels_log.cpp" PROPERTIES COMPILE_OPTIONS "-ffast-math")
endif()
if(WIN32)
    list(APPEND ENGINE_SHARED "${ENGINE_SRC}/shm_win.cpp")
elseif(ANDROID)
    # no POSIX shared-memory objects in bionic: ASharedMemory regions (framework_plan.md, Section 159.9)
    list(APPEND ENGINE_SHARED "${ENGINE_SRC}/shm_android.cpp")
else()
    list(APPEND ENGINE_SHARED "${ENGINE_SRC}/shm_posix.cpp")  # objects in /dev/shm (interfaces.md, Section 27.1)
endif()
# The package's build with the shared FFT library (SCM_FFT_SHARED, engine/CMakeLists.txt): the gateway links the
# engine's library, scmfft, instead of compiling fft.cpp, and so takes the engine's FFT library with it
# (framework_plan.md, Section 178.6). The library is the engine's target, so the gateway's own build cannot have it.
# The Android build makes the engine and the gateway as two CMake projects (build_android.sh), so the gateway takes the
# engine's FFT library as that build made it: SCM_FFT_LIBRARY names the file, which build_android.sh gives, and the
# gateway links it as the root build's gateway links the engine's target (framework_plan.md, Section 178.10).
set(SCM_FFT_LIBRARY "" CACHE FILEPATH "The engine's FFT library, libscmfft.so, as the engine's own build made it")
if(SCM_FFT_LIBRARY AND NOT TARGET scmfft)
    add_library(scmfft SHARED IMPORTED)
    set_target_properties(scmfft PROPERTIES IMPORTED_LOCATION "${SCM_FFT_LIBRARY}"
                          INTERFACE_INCLUDE_DIRECTORIES "${ENGINE_SRC}" INTERFACE_COMPILE_DEFINITIONS SCM_FFT_SHARED)
    set(scm_fft_imported ON)
endif()
if(SCM_FFT_SHARED AND NOT TARGET scmfft)
    message(FATAL_ERROR "SCM_FFT_SHARED: the gateway links the engine's shared FFT library, which the root "
                        "CMakeLists.txt builds; configure the root folder, or the gateway without SCM_FFT_SHARED.")
endif()
if(TARGET scmfft)
    list(REMOVE_ITEM ENGINE_SHARED "${ENGINE_SRC}/fft.cpp")
endif()

# Everything but main(), so that the checks link the same code.
add_library(gateway_lib STATIC ${GATEWAY_SOURCES} ${ENGINE_SHARED})
target_include_directories(gateway_lib PUBLIC src "${ENGINE_SRC}")
# pocketfft (BSD-3), as the engine vendors it, for the engine's fft.cpp
target_include_directories(gateway_lib SYSTEM PUBLIC "${ENGINE_SRC}/../third_party/pocketfft")
target_link_libraries(gateway_lib PUBLIC civetweb yyjson)
# FFTW 3.3.10 (GPL-2.0-or-later) for the engine's fft.cpp, as the engine takes it (engine/CMakeLists.txt, ENGINE_FFTW):
# the static FFTW found through FFTW3_ROOT; without it, pocketfft.
option(GATEWAY_FFTW "Use the static FFTW found through FFTW3_ROOT for the double-precision transforms" OFF)
# oneMKL instead, as the engine takes it (engine/cmake/scm_mkl.cmake, ENGINE_MKL).
option(GATEWAY_MKL "Use oneMKL, dynamically linked, found through MKL_ROOT, instead of FFTW" OFF)
# PFFFT for its lengths with pocketfft for the others, as the engine takes it (engine/CMakeLists.txt, ENGINE_PFFFT).
option(GATEWAY_PFFFT "Use PFFFT (AArch64 only) for its lengths and pocketfft for the others" OFF)
if((GATEWAY_FFTW AND GATEWAY_MKL) OR (GATEWAY_PFFFT AND (GATEWAY_FFTW OR GATEWAY_MKL)))
    message(FATAL_ERROR "GATEWAY_FFTW, GATEWAY_MKL and GATEWAY_PFFFT: the double-precision transform is one of them")
endif()
if(scm_fft_imported)  # the engine's build chose its FFT library; this build's GATEWAY_* options do not apply
    target_link_libraries(gateway_lib PUBLIC scmfft)
    message(STATUS "Gateway FFT: the engine's library ${SCM_FFT_LIBRARY}, imported")
elseif(TARGET scmfft)
    # one FFT library for both programs: the gateway's options must name the engine's
    foreach(side ENGINE GATEWAY)
        set(scm_${side}_fft pocketfft)
        foreach(lib FFTW MKL PFFFT)
            if(${side}_${lib})
                set(scm_${side}_fft ${lib})
            endif()
        endforeach()
    endforeach()
    if(NOT scm_ENGINE_fft STREQUAL scm_GATEWAY_fft)
        message(FATAL_ERROR "SCM_FFT_SHARED: the gateway takes the engine's FFT library (${scm_ENGINE_fft}), but its "
                            "options name ${scm_GATEWAY_fft}: set GATEWAY_FFTW, GATEWAY_MKL and GATEWAY_PFFFT as the "
                            "engine's.")
    endif()
    target_link_libraries(gateway_lib PUBLIC scmfft)
    message(STATUS "Gateway FFT: the engine's shared library scmfft (${scm_ENGINE_fft})")
elseif(GATEWAY_FFTW)
    find_package(FFTW3 CONFIG REQUIRED)
    target_compile_definitions(gateway_lib PUBLIC SCM_FFTW)
    target_link_libraries(gateway_lib PUBLIC FFTW3::fftw3)
    message(STATUS "Gateway FFT: FFTW ${FFTW3_VERSION} from ${FFTW3_DIR}")
elseif(GATEWAY_MKL)
    include("${ENGINE_SRC}/../cmake/scm_mkl.cmake")
    scm_link_mkl(gateway_lib)
elseif(GATEWAY_PFFFT)
    include("${ENGINE_SRC}/../cmake/scm_pffft.cmake")
    scm_add_pffft(gateway_pffft "${ENGINE_SRC}/../third_party/pffft")
    target_compile_definitions(gateway_lib PUBLIC SCM_PFFFT)
    target_link_libraries(gateway_lib PUBLIC gateway_pffft)
    message(STATUS "Gateway FFT: PFFFT 1.3.2 for its lengths, pocketfft for the others")
else()
    message(STATUS "Gateway FFT: pocketfft")
endif()
# zlib-ng 2.2.4 (zlib licence), its own interface (zng_ functions, apart from HDF5's zlib), for the persistence
# pictures: deflated after their zero-run coding (interfaces.md, Section 24.5). The static zlib-ng that
# packaging/build_deps_* builds, found through zlib-ng_ROOT (its install folder). Without it, the zero-run coding alone.
option(GATEWAY_ZLIBNG "Deflate the persistence pictures with the static zlib-ng found through zlib-ng_ROOT" OFF)
if(GATEWAY_ZLIBNG)
    find_package(zlib-ng CONFIG REQUIRED)
    target_compile_definitions(gateway_lib PUBLIC SCM_ZLIBNG)
    target_link_libraries(gateway_lib PUBLIC zlib-ng::zlib)
    message(STATUS "Gateway persistence pictures: zero-run coding and zlib-ng ${zlib-ng_VERSION} from ${zlib-ng_DIR}")
else()
    message(STATUS "Gateway persistence pictures: zero-run coding")
endif()
# HDF5 is an optional native dependency. Without it, the recorder still writes raw, WAV and RF64.
option(GATEWAY_HDF5 "Enable native HDF5 exports if HDF5 is available" ON)
option(GATEWAY_HDF5_STATIC "Require the static HDF5 C library when HDF5 exports are enabled" OFF)
option(GATEWAY_ZLIB_STATIC "With GATEWAY_HDF5_STATIC: link HDF5's zlib (the deflate filter) as a static library" OFF)
if(GATEWAY_HDF5)
    if(GATEWAY_HDF5_STATIC)
        # A Windows .lib can be a DLL import library. Use a package target that identifies itself as static.
        find_package(HDF5 QUIET CONFIG COMPONENTS C static)
        foreach(candidate IN ITEMS hdf5::hdf5-static hdf5-static hdf5::hdf5)
            if(TARGET "${candidate}")
                get_target_property(hdf5_type "${candidate}" TYPE)
                if(hdf5_type STREQUAL "STATIC_LIBRARY")
                    set(gateway_hdf5_target "${candidate}")
                    break()
                endif()
            endif()
        endforeach()
        if(NOT HDF5_FOUND OR NOT gateway_hdf5_target)
            message(FATAL_ERROR
                "GATEWAY_HDF5_STATIC=ON requires a static HDF5 C package. "
                "Set HDF5_ROOT to its install prefix or HDF5_DIR to the folder containing hdf5-config.cmake.")
        endif()
        message(STATUS "Gateway HDF5 exports: static (${gateway_hdf5_target})")
        # zlib: HDF5's deflate filter, which the snapshots' HDF5 files use (files_data.cpp, gzip level 4 as in Python).
        # A static HDF5 built against an external zlib names the target ZLIB::ZLIB in its link interface, and its
        # package does not look zlib up for the program that links it: the gateway finds it here, static when
        # GATEWAY_ZLIB_STATIC is on. A zlib that HDF5 built itself comes with HDF5's package and needs nothing here.
        get_target_property(hdf5_links "${gateway_hdf5_target}" INTERFACE_LINK_LIBRARIES)
        if(hdf5_links AND "${hdf5_links}" MATCHES "ZLIB::ZLIB")
            if(TARGET ZLIB::ZLIB)
                if(GATEWAY_ZLIB_STATIC)
                    message(WARNING "GATEWAY_ZLIB_STATIC=ON, but ZLIB::ZLIB was already defined before the gateway "
                                    "looked for zlib; whether it is static was not checked.")
                endif()
            else()
                set(gateway_zlib_kind "")
                if(GATEWAY_ZLIB_STATIC)
                    # FindZLIB (CMake 3.24 and later) then searches the static names only (zlibstatic, libz.a, ...)
                    set(ZLIB_USE_STATIC_LIBS ON)
                    set(gateway_zlib_kind " as a static library (GATEWAY_ZLIB_STATIC=ON)")
                endif()
                find_package(ZLIB)
                if(NOT ZLIB_FOUND)
                    message(FATAL_ERROR
                        "The static HDF5 package links zlib (ZLIB::ZLIB), which was not found"
                        "${gateway_zlib_kind}. Set ZLIB_ROOT to the install prefix of the zlib HDF5 was built with.")
                endif()
                if(GATEWAY_ZLIB_STATIC)
                    message(STATUS "Gateway zlib for HDF5: static (${ZLIB_LIBRARIES})")
                else()
                    message(STATUS "Gateway zlib for HDF5: ${ZLIB_LIBRARIES} (GATEWAY_ZLIB_STATIC=ON to require static)")
                endif()
            endif()
        elseif(hdf5_ENABLE_Z_LIB_SUPPORT OR HDF5_ENABLE_Z_LIB_SUPPORT)
            message(STATUS "Gateway zlib for HDF5: supplied by HDF5's own package")
        else()
            message(WARNING "This HDF5 package was built without zlib: the snapshots' HDF5 files, which use the deflate "
                            "filter, cannot be compressed. Rebuild HDF5 with HDF5_ENABLE_Z_LIB_SUPPORT=ON.")
        endif()
    else()
        find_package(HDF5 QUIET COMPONENTS C)
        if(GATEWAY_ZLIB_STATIC)
            message(WARNING "GATEWAY_ZLIB_STATIC applies with GATEWAY_HDF5_STATIC=ON only; a shared HDF5 brings its "
                            "own zlib.")
        endif()
        if(HDF5_FOUND)
            set(gateway_hdf5_target HDF5::HDF5)
            message(STATUS "Gateway HDF5 exports: enabled (CMake's default HDF5 linkage)")
        endif()
    endif()
    if(gateway_hdf5_target)
        target_compile_definitions(gateway_lib PRIVATE GATEWAY_HAS_HDF5)
        target_link_libraries(gateway_lib PRIVATE "${gateway_hdf5_target}")
    else()
        message(STATUS "Gateway HDF5 exports: disabled (HDF5 C library not found)")
    endif()
else()
    message(STATUS "Gateway HDF5 exports: disabled (GATEWAY_HDF5=OFF)")
endif()
# A developer's build finds the pages in the source tree when no web/ lies beside the program (main.cpp); a package
# (the root CMakeLists.txt) turns this off, so that no path of the build computer is compiled into the program.
option(GATEWAY_SOURCE_WEB "Compile in the source tree's frontend/web as the last place to look for the pages" ON)
if(GATEWAY_SOURCE_WEB)
    target_compile_definitions(gateway_lib PUBLIC GATEWAY_DEFAULT_WEB="${WEB_DIR}")
endif()
# The checks' reference data (checks/data); only the check programs use it.
target_compile_definitions(gateway_lib PUBLIC GATEWAY_SOURCE_DIR="${CMAKE_CURRENT_SOURCE_DIR}")
# The program's version (../packaging/scm_version.cmake; framework_plan.md, Sections 38.12 and 86.14), written into the
# files the gateway makes (a preset's "program") and sent to the pages in the state message (its "program"): the
# package's when built as part of it, else found here, from the builder's SCM_BUILD_NUMBER and SCM_COMMIT or from git
# (asked without its optional locks, so that a checkout's index is never written).
if(NOT DEFINED SCM_VERSION)
    include("${CMAKE_CURRENT_SOURCE_DIR}/../packaging/scm_version.cmake")
    scm_version("${CMAKE_CURRENT_SOURCE_DIR}")
endif()
if(SCM_DIRTY)
    set(scm_dirty 1)
else()
    set(scm_dirty 0)
endif()
target_compile_definitions(gateway_lib PUBLIC SCM_PROGRAM_VERSION="${SCM_VERSION}"
                           SCM_PROGRAM_BUILD=${SCM_BUILD_NUMBER} SCM_PROGRAM_COMMIT="${SCM_COMMIT}"
                           SCM_PROGRAM_DIRTY=${scm_dirty})
if(MSVC)
    target_compile_options(gateway_lib PUBLIC /W4 /permissive- /utf-8 /EHsc /wd4324)
    target_compile_definitions(gateway_lib PUBLIC NOMINMAX WIN32_LEAN_AND_MEAN _CRT_SECURE_NO_WARNINGS)
else()
    target_compile_options(gateway_lib PUBLIC -Wall -Wextra)
endif()
# The announcement by mDNS (src/announce.h; framework_plan.md, Section 112): on by default; OFF builds the gateway
# without it on every system, and it then says at its start that it was built so.
option(SCM_MDNS "Announce the gateway on the network by mDNS" ON)
if(NOT SCM_MDNS)
    target_compile_definitions(gateway_lib PRIVATE SCM_NO_MDNS=1)
    message(STATUS "mDNS: off (SCM_MDNS=OFF)")
endif()
if(WIN32)
    target_link_libraries(gateway_lib PUBLIC ws2_32 iphlpapi)  # iphlpapi: the network addresses (net_addresses.cpp)
else()
    find_package(Threads REQUIRED)
    target_link_libraries(gateway_lib PUBLIC Threads::Threads ${CMAKE_DL_LIBS})
    if(ANDROID)
        target_link_libraries(gateway_lib PUBLIC android)  # ASharedMemory (shm_android.cpp)
    endif()
    # mDNS through Avahi (src/announce_linux.cpp; framework_plan.md, Section 112): its headers at build time only, from
    # libavahi-client-dev; the library is loaded when the gateway starts (dlopen), so that a computer without Avahi
    # runs the gateway unannounced. Without the headers the gateway is built without mDNS and says so when it starts.
    # On Android the app announces the gateway through NsdManager (src/announce_android.cpp; framework_plan.md,
    # Section 159.37), and Avahi has no part.
    if(SCM_MDNS AND NOT ANDROID)
        find_path(AVAHI_CLIENT_INCLUDE_DIR avahi-client/client.h)
    endif()
    if(SCM_MDNS AND ANDROID)
        message(STATUS "mDNS: through the app (NsdManager)")
    elseif(SCM_MDNS AND AVAHI_CLIENT_INCLUDE_DIR)
        target_compile_definitions(gateway_lib PRIVATE SCM_HAVE_AVAHI=1)
        target_include_directories(gateway_lib SYSTEM PRIVATE "${AVAHI_CLIENT_INCLUDE_DIR}")
        message(STATUS "mDNS: Avahi's headers in ${AVAHI_CLIENT_INCLUDE_DIR}")
    elseif(SCM_MDNS)
        message(STATUS "mDNS: Avahi's headers (libavahi-client-dev) not found; the gateway is built without mDNS")
    endif()
endif()

add_executable(gateway src/main.cpp)
target_link_libraries(gateway PRIVATE gateway_lib)
scm_version_resource(gateway "soundcardlab gateway")
# the programs' icons, the drawing with a G and an R on Windows (packaging/make_icons.py; framework_plan.md,
# Section 177)
include("${CMAKE_CURRENT_SOURCE_DIR}/../packaging/app_icon.cmake")
scm_icon_resource(gateway gateway.ico)

target_sources(gateway_lib PRIVATE recorder/recorder_core.cpp recorder/trigger_events.cpp)
target_include_directories(gateway_lib PUBLIC recorder)
add_executable(recorder recorder/recorder_main.cpp)
target_link_libraries(recorder PRIVATE gateway_lib)
scm_version_resource(recorder "soundcardlab recorder")
scm_icon_resource(recorder recorder.ico)
if(WIN32)
    target_link_libraries(recorder PRIVATE shell32)
endif()
# On Android each program is also a shared library, libgateway.so and librecorder.so, which the app's services load and
# whose entry functions scm_gateway_main and scm_recorder_main they call on a thread of their own processes
# (framework_plan.md, Section 159.10); the programs above serve runs from adb's shell.
if(ANDROID)
    add_library(gateway_library SHARED src/main.cpp)
    add_library(recorder_library SHARED recorder/recorder_main.cpp)
    set_target_properties(gateway_library PROPERTIES OUTPUT_NAME gateway)
    set_target_properties(recorder_library PROPERTIES OUTPUT_NAME recorder)
    foreach(lib gateway_library recorder_library)
        target_compile_definitions(${lib} PRIVATE SCM_PROGRAM_LIBRARY)
        target_link_libraries(${lib} PRIVATE gateway_lib)
    endforeach()
endif()

# The checks: one program per file in checks/, printing value, reference, error and tolerance for each check.
# Excluded from the default build so default builds only compile production targets (gateway, recorder); build a
# single check with `--target <name>` or all of them with `--target gateway_checks`.
file(GLOB GATEWAY_CHECKS CONFIGURE_DEPENDS "${CMAKE_CURRENT_SOURCE_DIR}/checks/*_check.cpp")
set(GATEWAY_CHECK_TARGETS "")
foreach(check_src ${GATEWAY_CHECKS})
    get_filename_component(check_name "${check_src}" NAME_WE)
    # check_data_dir.cpp: a data folder of the program's own, never the user's (framework_plan.md, Section 185.18)
    add_executable(${check_name} EXCLUDE_FROM_ALL "${check_src}" "${CMAKE_CURRENT_SOURCE_DIR}/checks/check_data_dir.cpp")
    target_link_libraries(${check_name} PRIVATE gateway_lib)
    # as the engine's diagnostics: the checks fill result headers and settings as aggregates that name their first
    # fields only, the rest zero by design (BUILDING.md, "Notes for a build server"). A source file's options come last
    # on the command line, after gateway_lib's -Wextra, which clang lets turn the warning on again where it follows a
    # target's own -Wno- (gcc keeps an explicit -Wno- whatever its place).
    if(NOT MSVC)
        set_source_files_properties("${check_src}" PROPERTIES COMPILE_OPTIONS -Wno-missing-field-initializers)
    endif()
    if(NOT GATEWAY_SOURCE_WEB)  # the checks serve the source tree's pages; they are never part of a package
        target_compile_definitions(${check_name} PRIVATE GATEWAY_DEFAULT_WEB="${WEB_DIR}")
    endif()
    list(APPEND GATEWAY_CHECK_TARGETS ${check_name})
endforeach()
if(TARGET recorder_check)
    add_dependencies(recorder_check recorder)
endif()
add_dependencies(rec_trigger_check recorder)
add_custom_target(gateway_checks DEPENDS ${GATEWAY_CHECK_TARGETS})
