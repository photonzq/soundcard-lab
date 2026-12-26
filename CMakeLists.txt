cmake_minimum_required(VERSION 3.25)
project(soundcardlab VERSION 0.1.0 LANGUAGES C CXX)

# The whole program as one build, for a package to redistribute (notes/framework/framework_plan.md, Section 38): the
# engine, the gateway with its recorder, the launcher, the pages and the licences, installed into one folder that runs
# wherever it is unpacked and needs nothing installed beside it. The engine and the gateway keep their own builds
# (engine/, gateway/) for development; this one adds them as they are.
#
#   cmake --preset package-windows          (or package-linux)
#   cmake --build --preset package-windows
#   cmake --build --preset package-windows --target package    -> soundcardlab-<version>-<system>.zip (.tar.gz)

# ---- the version: the project's, with the commit it was built from ---------------------------------------------------
set(SCM_VERSION "${PROJECT_VERSION}")
find_package(Git QUIET)
if(GIT_FOUND)
    execute_process(COMMAND "${GIT_EXECUTABLE}" describe --always --dirty --abbrev=7
                    WORKING_DIRECTORY "${CMAKE_CURRENT_SOURCE_DIR}" OUTPUT_VARIABLE scm_describe
                    OUTPUT_STRIP_TRAILING_WHITESPACE RESULT_VARIABLE scm_describe_result ERROR_QUIET)
    if(scm_describe_result EQUAL 0 AND scm_describe)
        set(SCM_VERSION "${PROJECT_VERSION}+${scm_describe}")
    endif()
endif()
message(STATUS "Package version ${SCM_VERSION}")

# ---- runtimes linked into the programs, so that the package needs nothing installed ----------------------------------
if(MSVC)
    # The static C and C++ runtime (/MT): no Visual C++ Redistributable on the user's computer. A static HDF5 linked
    # into the gateway must be built with the same runtime (notes/framework/framework_plan.md, Section 38.3).
    set(CMAKE_MSVC_RUNTIME_LIBRARY "MultiThreaded$<$<CONFIG:Debug>:Debug>")
elseif(CMAKE_SYSTEM_NAME STREQUAL "Linux")
    # The C++ runtime linked in, so that the programs run beside an older or newer libstdc++; glibc and ALSA's
    # libasound stay shared, as every distribution has them (glibc: the oldest the package supports is the one it was
    # built on).
    string(APPEND CMAKE_EXE_LINKER_FLAGS " -static-libstdc++ -static-libgcc")
endif()

# No path of the build computer in the programs: the gateway finds the pages beside itself (gateway/src/main.cpp).
set(GATEWAY_SOURCE_WEB OFF)

add_subdirectory(engine)
add_subdirectory(gateway)
add_subdirectory(launcher)

# ---- the package's folder --------------------------------------------------------------------------------------------
#   soundcardlab            the launcher (soundcardlab.exe on Windows)
#   bin/                 engine, gateway, recorder
#   web/                 the pages
#   examples/            Python programs that use the program: its REST routes, and the scripts its FRA page saves
#   licenses/            the program's licence and every component's
#   README.txt, VERSION
install(TARGETS launcher RUNTIME DESTINATION .)
install(TARGETS engine gateway recorder RUNTIME DESTINATION bin)
if(ENGINE_FFTW)  # the program that measures FFTW's plans, which the launcher runs first (Section 98)
    install(TARGETS fft_wisdom RUNTIME DESTINATION bin)
endif()
# The pages; Steinberg's ASIO Compatible logo only in a package whose engine offers ASIO drivers, since Steinberg's usage
# guidelines bind the logo to ASIO-compatible products (framework_plan.md, Section 110.19)
if(ENGINE_WITH_ASIO)
    install(DIRECTORY frontend/web/ DESTINATION web)
else()
    install(DIRECTORY frontend/web/ DESTINATION web PATTERN "asio-compatible-logo.png" EXCLUDE)
endif()
# The examples beside them (framework_plan.md, Section 121): the scripts in frontend/examples and their README, with the
# script the FRA page saved of a measured loop that the scripts' examples take by default
install(DIRECTORY frontend/examples/ DESTINATION examples FILES_MATCHING PATTERN "*.py" PATTERN "README.txt"
        PATTERN "__pycache__" EXCLUDE)

set(SCM_LICENSES "${CMAKE_CURRENT_SOURCE_DIR}/licenses")
if(EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/LICENSE")
    install(FILES LICENSE DESTINATION licenses RENAME soundcardlab-LICENSE.txt)
else()
    message(WARNING "There is no LICENSE file at the repository's root: the package carries no licence of its own, "
                    "and nobody may redistribute it until it has one.")
endif()
install(FILES
    "${SCM_LICENSES}/README.txt"
    "${SCM_LICENSES}/SciPy-LICENSE.txt"
    "${SCM_LICENSES}/NumPy-LICENSE.txt"
    "${SCM_LICENSES}/turbo-colormap-LICENSE.txt"
    DESTINATION licenses)
install(FILES gateway/third_party/civetweb/LICENSE.md DESTINATION licenses RENAME CivetWeb-LICENSE.md)
install(FILES gateway/third_party/yyjson/LICENSE DESTINATION licenses RENAME yyjson-LICENSE.txt)
install(FILES engine/third_party/pocketfft/LICENSE.md DESTINATION licenses RENAME pocketfft-LICENSE.md)
install(FILES frontend/web/fonts/Selawik-LICENSE.txt frontend/web/fonts/scm-icons-LICENSE.txt DESTINATION licenses)
# HDF5 and zlib, when the gateway links them statically (gateway/CMakeLists.txt, GATEWAY_HDF5_STATIC)
if(GATEWAY_HDF5 AND GATEWAY_HDF5_STATIC)
    install(FILES "${SCM_LICENSES}/HDF5-COPYING.txt" "${SCM_LICENSES}/HDF5-COPYING_LBNL.txt"
                  "${SCM_LICENSES}/zlib-LICENSE.txt" DESTINATION licenses)
endif()
# FFTW, when the engine or the gateway links it (ENGINE_FFTW, GATEWAY_FFTW): the GPL's text and FFTW's notice; zlib-ng,
# when the gateway links it (GATEWAY_ZLIBNG)
if(ENGINE_FFTW OR GATEWAY_FFTW)
    install(FILES "${SCM_LICENSES}/FFTW-COPYING.txt" "${SCM_LICENSES}/FFTW-COPYRIGHT.txt" DESTINATION licenses)
endif()
if(GATEWAY_ZLIBNG)
    install(FILES "${SCM_LICENSES}/zlib-ng-LICENSE.md" DESTINATION licenses)
endif()
# ASIO, when the engine is built with it (ENGINE_WITH_ASIO): the SDK's licence, its host files' notice, and the text of
# the GPLv3, under which the package is then distributed (framework_plan.md, Sections 110.6 and 110.9, D1)
if(ENGINE_WITH_ASIO)
    install(FILES engine/third_party/asiosdk/LICENSE.txt DESTINATION licenses RENAME ASIO-SDK-LICENSE.txt)
    install(FILES "${SCM_LICENSES}/ASIO-SDK-host-LICENSE.txt" "${SCM_LICENSES}/GPL-3.0.txt" DESTINATION licenses)
endif()

configure_file(packaging/VERSION.in "${CMAKE_CURRENT_BINARY_DIR}/VERSION" @ONLY)
install(FILES "${CMAKE_CURRENT_BINARY_DIR}/VERSION" DESTINATION .)
if(WIN32)
    install(FILES packaging/README-windows.txt DESTINATION . RENAME README.txt)
else()
    install(FILES packaging/README-linux.txt DESTINATION . RENAME README.txt)
endif()

# ---- the archive -----------------------------------------------------------------------------------------------------
set(CPACK_PACKAGE_NAME "soundcardlab")
set(CPACK_PACKAGE_VERSION "${PROJECT_VERSION}")
if(WIN32)
    set(scm_system "windows-x64")
    set(CPACK_GENERATOR "ZIP")
else()
    string(TOLOWER "${CMAKE_SYSTEM_NAME}-${CMAKE_SYSTEM_PROCESSOR}" scm_system)
    set(CPACK_GENERATOR "TGZ")
endif()
string(REPLACE "+" "-" scm_file_version "${SCM_VERSION}")
# A word after the system for a package built another way than the usual, so that both can lie side by side: "-clang"
# for the build with LLVM (the preset package-linux-clang; BUILDING.md, "A build with LLVM")
set(SCM_PACKAGE_SUFFIX "" CACHE STRING "A word appended to the archive's name, such as -clang")
set(CPACK_PACKAGE_FILE_NAME "soundcardlab-${scm_file_version}-${scm_system}${SCM_PACKAGE_SUFFIX}")
set(CPACK_INCLUDE_TOPLEVEL_DIRECTORY ON)  # the archive unpacks into one folder of that name
set(CPACK_STRIP_FILES ON)
include(CPack)
