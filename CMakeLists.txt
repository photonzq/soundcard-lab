cmake_minimum_required(VERSION 3.25)
project(soundcardlab LANGUAGES C CXX)

# The whole program as one build, for a package to redistribute (notes/framework/framework_plan.md, Section 38): the
# engine, the gateway with its recorder, the launcher, the pages and the licences, installed into one folder that runs
# wherever it is unpacked and needs nothing installed beside it. The engine and the gateway keep their own builds
# (engine/, gateway/) for development; this one adds them as they are.
#
#   cmake --preset package-windows          (or package-linux)
#   cmake --build --preset package-windows
#   cmake --build --preset package-windows --target package    -> soundcardlab-<version>-<system>.zip (.tar.gz)

# ---- the version: the project's, with the commit it was built from ---------------------------------------------------
# The build number and the commit, "1919+04e9c2c7" (packaging/scm_version.cmake; framework_plan.md, Section 38.12):
# given as -DSCM_BUILD_NUMBER and -DSCM_COMMIT, or the environment variables of those names, where the sources are no
# repository, else from git. The engine, the gateway and the launcher take the same.
include(packaging/scm_version.cmake)
scm_version("${CMAKE_CURRENT_SOURCE_DIR}")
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
    # the same for the FFT library (SCM_FFT_SHARED), which keeps the runtime's names inside it (--exclude-libs,
    # engine/CMakeLists.txt)
    string(APPEND CMAKE_SHARED_LINKER_FLAGS " -static-libstdc++ -static-libgcc")
    # Every function and datum in a section of its own, and the linker dropping what nothing reaches, as MSVC's /Gy
    # and /OPT:REF do for the Windows build (framework_plan.md, Section 43.3, item 4); the libraries built before
    # (FFTW, HDF5, zlib-ng) lose their objects that nothing reaches.
    add_compile_options(-ffunction-sections -fdata-sections)
    add_link_options(LINKER:--gc-sections)
endif()

# No path of the build computer in the programs: the gateway finds the pages beside itself (gateway/src/main.cpp).
set(GATEWAY_SOURCE_WEB OFF)

# ---- the pages' scripts minified in the package, on by default (notes/framework/framework_plan.md, Section 43.6) -----
# With SCM_MINIFY_JS the package's web/*.js are minified by esbuild when the package is installed (CPack's package and
# cmake --install): packaging/minify_web.cmake takes SCM_ESBUILD where it names an esbuild program, else the release it
# pins, downloaded once into SCM_ESBUILD_CACHE and checked against its SHA-512. The repository's scripts stay as they
# are, for the checks, which test them before a package is made, and for a developer's build, which serves them. The
# package scripts take --no-minify.
option(SCM_MINIFY_JS "Minify the pages' scripts in the package with esbuild (packaging/minify_web.cmake)" ON)
set(SCM_ESBUILD "" CACHE FILEPATH "An esbuild program for SCM_MINIFY_JS; empty: the pinned release, downloaded")
set(SCM_ESBUILD_CACHE "${CMAKE_BINARY_DIR}/esbuild" CACHE PATH "Where SCM_MINIFY_JS keeps the esbuild it downloads")

# ---- debug files, off by default (notes/framework/framework_plan.md, Section 43.3, item 5) ---------------------------
# With SCM_DEBUG_FILES the programs are compiled with debug information, which the package itself never carries (CPack
# strips the Linux programs; on Windows it stays in the PDB files): the target debug_files writes it beside the package,
# <package>-debug.tar.gz (.zip on Windows), so that a crash report's module and offset can be read as a function, a file
# and a line. Neither -g nor /Zi changes the code compiled; only the build takes longer. Off while the program is still
# changing fast (the user's choice); the package scripts take --debug-files.
option(SCM_DEBUG_FILES "Write the programs' debug information to files beside the package (not into it)" OFF)
if(SCM_DEBUG_FILES)
    if(MSVC)
        set(CMAKE_MSVC_DEBUG_INFORMATION_FORMAT ProgramDatabase)  # /Zi (policy CMP0141)
        # /DEBUG writes the PDB and would turn off /OPT:REF and /OPT:ICF, which a release link has: both given again.
        # /PDBALTPATH writes the PDB's file name alone into the program, not the build computer's folder.
        add_link_options(/DEBUG /OPT:REF /OPT:ICF /PDBALTPATH:%_PDB%)
    else()
        # The source, build and home folders written as /src, /build and ~ in the debug information, so that it names
        # no folder of the build computer and addr2line prints /src/engine/...; -fdebug-prefix-map changes the debug
        # information alone, not __FILE__, and the last map that matches wins, so the home folder's comes first.
        if(DEFINED ENV{HOME} AND NOT "$ENV{HOME}" STREQUAL "")
            add_compile_options("-fdebug-prefix-map=$ENV{HOME}=~")
        endif()
        add_compile_options(-g "-fdebug-prefix-map=${CMAKE_BINARY_DIR}=/build"
                            "-fdebug-prefix-map=${CMAKE_SOURCE_DIR}=/src")
    endif()
endif()

add_subdirectory(engine)
add_subdirectory(gateway)
add_subdirectory(launcher)

# ---- the package's folder --------------------------------------------------------------------------------------------
#   soundcardlab            the launcher (soundcardlab.exe on Windows)
#   bin/                 engine, gateway, recorder, and with SCM_FFT_SHARED the FFT library (scmfft.dll,
#                        libscmfft.so) that the engine and the gateway load and the launcher measures with
#   web/                 the pages
#   examples/            Python programs that use the program: its REST routes, and the scripts its FRA page saves
#   licenses/            the program's licence and every component's
#   README.txt, VERSION
#   share/soundcardlab.svg, install-desktop-entry.sh   on Linux, the icon and the script that adds the program
#                        to the desktop's application menu (framework_plan.md, Section 177)
install(TARGETS launcher RUNTIME DESTINATION .)
install(TARGETS engine gateway recorder RUNTIME DESTINATION bin)
if(TARGET scmfft)  # the FFT layer's library beside the programs (framework_plan.md, Section 178.6)
    # The DLL (RUNTIME) or the .so (LIBRARY) in bin/; the Windows import library only for a build that asks for it.
    install(TARGETS scmfft RUNTIME DESTINATION bin LIBRARY DESTINATION bin ARCHIVE DESTINATION lib EXCLUDE_FROM_ALL)
    if(NOT WIN32)  # the programs find it beside themselves: their run path is their own folder
        set_target_properties(engine gateway recorder PROPERTIES INSTALL_RPATH "$ORIGIN")
    endif()
endif()
# The pages; Steinberg's ASIO Compatible logo only in a package whose engine offers ASIO drivers, since Steinberg's usage
# guidelines bind the logo to ASIO-compatible products (framework_plan.md, Section 110.19)
if(ENGINE_WITH_ASIO)
    install(DIRECTORY frontend/web/ DESTINATION web)
else()
    install(DIRECTORY frontend/web/ DESTINATION web PATTERN "asio-compatible-logo.png" EXCLUDE)
endif()
# The package's scripts minified (SCM_MINIFY_JS, above): esbuild writes them over the copies just installed, from the
# repository's own
if(SCM_MINIFY_JS)
    install(CODE "include(\"${CMAKE_CURRENT_SOURCE_DIR}/packaging/minify_web.cmake\")
set(SCM_ESBUILD \"${SCM_ESBUILD}\")
scm_esbuild(scm_esbuild_program \"${SCM_ESBUILD_CACHE}\")
scm_minify_web(\"${CMAKE_CURRENT_SOURCE_DIR}/frontend/web\" \"\$ENV{DESTDIR}\${CMAKE_INSTALL_PREFIX}/web\"
               \"\${scm_esbuild_program}\")")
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
# The same texts for the pages: copied unchanged into web/licenses/, ".md" named ".txt", with a minimal index.html that
# the Settings dialog links and the gateway serves at /static/licenses/ (packaging/web_licenses.cmake, written here at
# configure time; framework_plan.md, Section 166.8)
include(packaging/web_licenses.cmake)
set(SCM_WITH_HDF5 OFF)
if(GATEWAY_HDF5 AND GATEWAY_HDF5_STATIC)
    set(SCM_WITH_HDF5 ON)
endif()
set(SCM_WITH_FFTW OFF)
if(ENGINE_FFTW OR GATEWAY_FFTW)
    set(SCM_WITH_FFTW ON)
endif()
set(SCM_WITH_ZLIBNG OFF)
if(GATEWAY_ZLIBNG)
    set(SCM_WITH_ZLIBNG ON)
endif()
set(SCM_WITH_ASIO OFF)
if(ENGINE_WITH_ASIO)
    set(SCM_WITH_ASIO ON)
endif()
set(SCM_WITH_PFFFT OFF)
if(ENGINE_PFFFT OR GATEWAY_PFFFT)
    set(SCM_WITH_PFFFT ON)
endif()
scm_web_licences("${CMAKE_CURRENT_BINARY_DIR}/web_licenses" "${CMAKE_CURRENT_SOURCE_DIR}" ${SCM_WITH_HDF5}
                 ${SCM_WITH_FFTW} ${SCM_WITH_ZLIBNG} ${SCM_WITH_ASIO} ${SCM_WITH_PFFFT})
install(DIRECTORY "${CMAKE_CURRENT_BINARY_DIR}/web_licenses/" DESTINATION web/licenses)

configure_file(packaging/VERSION.in "${CMAKE_CURRENT_BINARY_DIR}/VERSION" @ONLY)
install(FILES "${CMAKE_CURRENT_BINARY_DIR}/VERSION" DESTINATION .)
if(WIN32)
    install(FILES packaging/README-windows.txt DESTINATION . RENAME README.txt)
else()
    install(FILES packaging/README-linux.txt DESTINATION . RENAME README.txt)
endif()
# A Linux package's menu entry (framework_plan.md, Section 177): the icon, which packaging/make_icons.py draws
# from the Android launcher icon, and the script that adds the entry for the user's desktop with this folder's
# path. A Windows package's programs carry their icons inside (packaging/app_icon.cmake).
if(NOT WIN32)
    install(FILES packaging/icons/soundcardlab.svg DESTINATION share)
    install(PROGRAMS packaging/install-desktop-entry.sh DESTINATION .)
endif()

# ---- the archive -----------------------------------------------------------------------------------------------------
set(CPACK_PACKAGE_NAME "soundcardlab")
set(CPACK_PACKAGE_VERSION "${SCM_BUILD_NUMBER}")  # the build number; the archive's name carries the whole version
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
# the package's name kept for the debug files: include(CPack) leaves the source package's in CPACK_PACKAGE_FILE_NAME
set(scm_package_name "${CPACK_PACKAGE_FILE_NAME}")
include(CPack)

# ---- the debug files beside the package (SCM_DEBUG_FILES) ------------------------------------------------------------
#   <package>-debug/          in the package's layout, each program's debug information:
#     soundcardlab.debug, bin/engine.debug, ...     on Linux, by objcopy --only-keep-debug, with the program's build ID
#     soundcardlab.pdb, bin/engine.pdb, ...         on Windows, the linker's PDB files
#     README.txt                                     how a crash report is read with them (packaging/README-debug.txt)
#   cmake --build --preset package-linux --target debug_files    -> <package>-debug.tar.gz (.zip on Windows)
if(SCM_DEBUG_FILES)
    set(scm_debug_name "${scm_package_name}-debug")
    set(scm_debug_programs launcher engine gateway recorder)
    if(TARGET scmfft)
        list(APPEND scm_debug_programs scmfft)
    endif()
    set(scm_debug_steps
        COMMAND "${CMAKE_COMMAND}" -E rm -rf "${scm_debug_name}"
        COMMAND "${CMAKE_COMMAND}" -E make_directory "${scm_debug_name}/bin"
        COMMAND "${CMAKE_COMMAND}" -E copy "${CMAKE_CURRENT_SOURCE_DIR}/packaging/README-debug.txt"
                "${scm_debug_name}/README.txt")
    foreach(program IN LISTS scm_debug_programs)
        if(program STREQUAL "launcher")
            set(folder "")
        else()
            set(folder "bin/")
        endif()
        if(MSVC)
            list(APPEND scm_debug_steps
                 COMMAND "${CMAKE_COMMAND}" -E copy "$<TARGET_PDB_FILE:${program}>" "${scm_debug_name}/${folder}")
        else()
            list(APPEND scm_debug_steps
                 COMMAND "${CMAKE_OBJCOPY}" --only-keep-debug --compress-debug-sections "$<TARGET_FILE:${program}>"
                         "${scm_debug_name}/${folder}$<TARGET_FILE_NAME:${program}>.debug")
        endif()
    endforeach()
    if(WIN32)
        list(APPEND scm_debug_steps
             COMMAND "${CMAKE_COMMAND}" -E tar cf "${scm_debug_name}.zip" --format=zip "${scm_debug_name}")
    else()
        list(APPEND scm_debug_steps
             COMMAND "${CMAKE_COMMAND}" -E tar czf "${scm_debug_name}.tar.gz" "${scm_debug_name}")
    endif()
    add_custom_target(debug_files ${scm_debug_steps} WORKING_DIRECTORY "${CMAKE_BINARY_DIR}"
                      COMMENT "Writing ${scm_debug_name} beside the package" VERBATIM)
    add_dependencies(debug_files ${scm_debug_programs})
endif()
