# The pages' scripts minified for a package by esbuild (notes/framework/framework_plan.md, Section 43.6; BUILDING.md, "A
# package to redistribute"). The repository's scripts stay as they are: the checks and a developer's build use them.
#
# Included by the top CMakeLists.txt, whose installation minifies the package's web/*.js with SCM_MINIFY_JS (on by
# default), and run as a script by android/build_apk.sh for the app's pages:
#
#   cmake -DSRC=<pages' folder> -DDST=<folder for the minified scripts> [-DESBUILD_CACHE=<folder>]
#         [-DSCM_ESBUILD=<program>] -P packaging/minify_web.cmake
#
# esbuild comes from SCM_ESBUILD when it names a program; otherwise the release pinned below is downloaded once from the
# npm registry, the archive of esbuild's package for this computer, checked against its SHA-512 and unpacked into
# <cache>/esbuild-<version>-<platform>/, where later builds find it. esbuild is a single program without dependencies
# (MIT licence); it only runs during the build and the package does not carry it.
include_guard(GLOBAL)

set(SCM_ESBUILD_VERSION "0.28.2")
# The SHA-512 of each platform's archive as the registry's metadata gives it
# (https://registry.npmjs.org/@esbuild/<platform>/0.28.2, dist.integrity, written in hex)
string(CONCAT scm_esbuild_sha512_win32-x64
       "e5e6e9c6bde758cceb2ffae7508ef9e4992e79ed1b1cbfc6ab459317d96f729b"
       "fbdf0029e5ebbc31f0548162bd6e15af6638fbc97f1eb5fffcb48f0d7b2ebde6")
string(CONCAT scm_esbuild_sha512_linux-x64
       "e314d9af5154992a105b85c85a68addedcd0ad44d933e3773f45d5f3144e2981"
       "79d177c8ef178ef74fb56d9bcdc3122e7d0f610d0551247e588603d517c03f1d")
string(CONCAT scm_esbuild_sha512_linux-arm64
       "a56e000b43f78adf1cedda3d315338a79d45cc7cdd33f4d9adeaeeae045c1c9d"
       "964dad55435088ab5f319dc7e9049c38a23922659aca5b6c8805604ff768fa52")
# The browsers that the pages need already, for the popover attribute (Chrome and Edge 114, Firefox 125, Safari 17):
# esbuild then writes no syntax that those browsers lack, and lowers none that they have.
set(SCM_ESBUILD_TARGET "chrome114,edge114,firefox125,safari17")

# How a build can go on without esbuild, for the messages below
string(CONCAT scm_minify_off "build the package with its scripts as they are: build_package_windows.cmd --no-minify, "
       "build_package_linux.sh --no-minify, android/build_apk.sh --no-minify, or CMake's -DSCM_MINIFY_JS=OFF; or name "
       "an esbuild program with -DSCM_ESBUILD=<path>")

# This computer's platform as esbuild's packages name it (win32-x64, linux-x64, linux-arm64), or "" for another
function(scm_esbuild_platform out)
    cmake_host_system_information(RESULT cpu QUERY OS_PLATFORM)
    string(TOLOWER "${cpu}" cpu)
    set(platform "")
    if(CMAKE_HOST_WIN32 AND cpu MATCHES "^(amd64|x86_64)$")
        set(platform "win32-x64")
    elseif(CMAKE_HOST_SYSTEM_NAME STREQUAL "Linux" AND cpu MATCHES "^(x86_64|amd64)$")
        set(platform "linux-x64")
    elseif(CMAKE_HOST_SYSTEM_NAME STREQUAL "Linux" AND cpu MATCHES "^(aarch64|arm64)$")
        set(platform "linux-arm64")
    endif()
    set(${out} "${platform}" PARENT_SCOPE)
endfunction()

# The esbuild program in <out>: SCM_ESBUILD where it is set, else the pinned release in <cache>, downloaded the first
# time
function(scm_esbuild out cache)
    if(SCM_ESBUILD)
        if(NOT EXISTS "${SCM_ESBUILD}")
            message(FATAL_ERROR "esbuild: SCM_ESBUILD names ${SCM_ESBUILD}, which does not exist. Name an esbuild "
                                "program, or leave SCM_ESBUILD empty to have esbuild ${SCM_ESBUILD_VERSION} "
                                "downloaded; or ${scm_minify_off}.")
        endif()
        set(${out} "${SCM_ESBUILD}" PARENT_SCOPE)
        return()
    endif()
    scm_esbuild_platform(platform)
    if(NOT platform)
        cmake_host_system_information(RESULT cpu QUERY OS_PLATFORM)
        message(FATAL_ERROR "esbuild: no release of esbuild is pinned for this computer (${CMAKE_HOST_SYSTEM_NAME}, "
                            "${cpu}); the pinned ones are for Windows x64, Linux x64 and Linux arm64 "
                            "(packaging/minify_web.cmake). Name an esbuild program with -DSCM_ESBUILD=<path>, or "
                            "${scm_minify_off}.")
    endif()
    set(dir "${cache}/esbuild-${SCM_ESBUILD_VERSION}-${platform}")
    if(platform STREQUAL "win32-x64")
        set(exe "${dir}/esbuild.exe")
        set(inside "package/esbuild.exe")
    else()
        set(exe "${dir}/esbuild")
        set(inside "package/bin/esbuild")
    endif()
    if(NOT EXISTS "${exe}")
        set(url "https://registry.npmjs.org/@esbuild/${platform}/-/${platform}-${SCM_ESBUILD_VERSION}.tgz")
        set(archive "${dir}/${platform}-${SCM_ESBUILD_VERSION}.tgz")
        message(STATUS "esbuild: downloading esbuild ${SCM_ESBUILD_VERSION} for ${platform} from ${url}")
        file(MAKE_DIRECTORY "${dir}")
        file(DOWNLOAD "${url}" "${archive}" STATUS status TLS_VERIFY ON TIMEOUT 300
             EXPECTED_HASH "SHA512=${scm_esbuild_sha512_${platform}}")
        list(GET status 0 code)
        if(NOT code EQUAL 0)
            list(GET status 1 why)
            file(REMOVE "${archive}")
            message(FATAL_ERROR "esbuild: the download of ${url} failed (${why}). With a network connection the next "
                                "build downloads it again; or put that archive's esbuild program somewhere and name it "
                                "with -DSCM_ESBUILD=<path>; or ${scm_minify_off}.")
        endif()
        file(ARCHIVE_EXTRACT INPUT "${archive}" DESTINATION "${dir}/unpacked" PATTERNS "${inside}")
        if(NOT EXISTS "${dir}/unpacked/${inside}")
            message(FATAL_ERROR "esbuild: ${archive} holds no ${inside}; ${scm_minify_off}.")
        endif()
        file(COPY_FILE "${dir}/unpacked/${inside}" "${exe}")
        file(CHMOD "${exe}" PERMISSIONS OWNER_READ OWNER_WRITE OWNER_EXECUTE GROUP_READ GROUP_EXECUTE WORLD_READ
                                        WORLD_EXECUTE)
        file(REMOVE_RECURSE "${dir}/unpacked")
        file(REMOVE "${archive}")
    endif()
    execute_process(COMMAND "${exe}" --version OUTPUT_VARIABLE version RESULT_VARIABLE rc
                    OUTPUT_STRIP_TRAILING_WHITESPACE ERROR_QUIET)
    if(NOT rc EQUAL 0 OR NOT version STREQUAL SCM_ESBUILD_VERSION)
        message(FATAL_ERROR "esbuild: ${exe} does not run as esbuild ${SCM_ESBUILD_VERSION} (exit ${rc}, version "
                            "'${version}'). Delete ${dir} to have it downloaded again, or ${scm_minify_off}.")
    endif()
    set(${out} "${exe}" PARENT_SCOPE)
endfunction()

# Every *.js directly in <src> minified into <dst> under its own name, by one run of esbuild. Without bundling esbuild
# keeps the top-level names, which the pages' scripts share with one another and with the pages' HTML, and renames only
# the local ones; it keeps licence comments (/*!, @license) and the scripts' "use strict".
function(scm_minify_web src dst esbuild)
    file(GLOB scripts LIST_DIRECTORIES false "${src}/*.js")
    list(LENGTH scripts n)
    if(n EQUAL 0)
        message(FATAL_ERROR "esbuild: ${src} holds no scripts to minify")
    endif()
    file(MAKE_DIRECTORY "${dst}")
    execute_process(COMMAND "${esbuild}" ${scripts} --minify "--target=${SCM_ESBUILD_TARGET}" --charset=utf8
                            --log-level=warning "--outdir=${dst}"
                    RESULT_VARIABLE rc OUTPUT_VARIABLE log ERROR_VARIABLE log)
    if(NOT rc EQUAL 0)
        message(FATAL_ERROR "esbuild could not minify the pages' scripts (exit ${rc}):\n${log}\nMend the script it "
                            "names, or ${scm_minify_off}.")
    endif()
    if(log)
        message(WARNING "esbuild, minifying the pages' scripts:\n${log}")
    endif()
    set(before 0)
    set(after 0)
    foreach(script IN LISTS scripts)
        get_filename_component(name "${script}" NAME)
        if(NOT EXISTS "${dst}/${name}")
            message(FATAL_ERROR "esbuild wrote no ${dst}/${name}; ${scm_minify_off}.")
        endif()
        file(SIZE "${script}" a)
        file(SIZE "${dst}/${name}" b)
        math(EXPR before "${before} + ${a}")
        math(EXPR after "${after} + ${b}")
    endforeach()
    math(EXPR before_kib "${before} / 1024")
    math(EXPR after_kib "${after} / 1024")
    message(STATUS "esbuild ${SCM_ESBUILD_VERSION}: ${n} scripts minified, ${before_kib} KiB to ${after_kib} KiB")
endfunction()

# Run as a script (cmake -P): SRC, DST, and ESBUILD_CACHE (by default ~/soundcard-deps/esbuild) given with -D; not
# named CACHE, which set() would read as its own keyword
if(CMAKE_SCRIPT_MODE_FILE STREQUAL CMAKE_CURRENT_LIST_FILE)
    if(NOT DEFINED SRC OR NOT DEFINED DST)
        message(FATAL_ERROR "usage: cmake -DSRC=<pages' folder> -DDST=<folder> [-DESBUILD_CACHE=<folder>] "
                            "[-DSCM_ESBUILD=<program>] -P packaging/minify_web.cmake")
    endif()
    if(NOT DEFINED ESBUILD_CACHE)
        if(CMAKE_HOST_WIN32)
            file(TO_CMAKE_PATH "$ENV{USERPROFILE}" home)
        else()
            set(home "$ENV{HOME}")
        endif()
        set(ESBUILD_CACHE "${home}/soundcard-deps/esbuild")
    endif()
    scm_esbuild(scm_esbuild_program "${ESBUILD_CACHE}")
    scm_minify_web("${SRC}" "${DST}" "${scm_esbuild_program}")
endif()
