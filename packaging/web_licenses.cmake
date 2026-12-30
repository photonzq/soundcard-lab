# The licences that the pages serve (framework_plan.md, Section 166, the user's choices in 166.8): the texts that a
# build's package carries, copied unchanged under the names the package's licenses/ folder gives them, with ".md"
# taken as ".txt" so that a browser shows every one as text, and a minimal index.html that links them. The gateway serves
# the folder at /static/licenses/ as it serves every file of the pages, and the Settings dialog links its index.
#
# Two uses, one list:
#   include()d by the top CMakeLists.txt: scm_web_licences(<folder> ...) writes the folder at configure time, which the
#   install puts into web/licenses/;
#   run as a script by a build that has no CMake project of its own, such as the Android app's (android/build_apk.sh):
#     cmake -DSRC=<repository root> -DDEST=<folder to write> [-DWITH_HDF5=ON] [-DWITH_ZLIB=OFF] [-DWITH_FFTW=ON]
#           [-DWITH_ZLIBNG=ON] [-DWITH_ASIO=ON] [-DWITH_PFFFT=ON] [-DFOR_ANDROID=ON] -P packaging/web_licenses.cmake
# The flags say which optional components the build links: HDF5 (GATEWAY_HDF5 with GATEWAY_HDF5_STATIC), with zlib
# unless WITH_ZLIB is OFF (the computers' static HDF5 carries its own zlib; the Android build links Android's libz.so,
# which it does not ship; framework_plan.md, Section 159.44), FFTW (ENGINE_FFTW or GATEWAY_FFTW), zlib-ng
# (GATEWAY_ZLIBNG), the ASIO SDK (ENGINE_WITH_ASIO) and PFFFT (ENGINE_PFFFT or GATEWAY_PFFFT). The folder is written
# afresh each time, so that a text the build no longer carries goes.

# The (source, name) pairs, the same as the package's licenses/ folder holds (top CMakeLists.txt), in its order. An
# eighth argument, optional, says whether zlib comes with HDF5 (by default as with_hdf5).
function(scm_licence_files out src with_hdf5 with_fftw with_zlibng with_asio with_pffft)
    set(with_zlib ${with_hdf5})
    if(ARGC GREATER 7)
        set(with_zlib ${ARGV7})
    endif()
    set(l "${src}/licenses")
    set(pairs
        "${src}/LICENSE|soundcardlab-LICENSE.txt"
        "${l}/README.txt|README.txt"
        "${l}/SciPy-LICENSE.txt|SciPy-LICENSE.txt"
        "${l}/NumPy-LICENSE.txt|NumPy-LICENSE.txt"
        "${l}/turbo-colormap-LICENSE.txt|turbo-colormap-LICENSE.txt"
        "${src}/gateway/third_party/civetweb/LICENSE.md|CivetWeb-LICENSE.md"
        "${src}/gateway/third_party/yyjson/LICENSE|yyjson-LICENSE.txt"
        "${src}/engine/third_party/pocketfft/LICENSE.md|pocketfft-LICENSE.md"
        "${src}/frontend/web/fonts/Selawik-LICENSE.txt|Selawik-LICENSE.txt"
        "${src}/frontend/web/fonts/scm-icons-LICENSE.txt|scm-icons-LICENSE.txt")
    if(with_hdf5)
        list(APPEND pairs "${l}/HDF5-COPYING.txt|HDF5-COPYING.txt" "${l}/HDF5-COPYING_LBNL.txt|HDF5-COPYING_LBNL.txt")
        if(with_zlib)
            list(APPEND pairs "${l}/zlib-LICENSE.txt|zlib-LICENSE.txt")
        endif()
    endif()
    if(with_fftw)
        list(APPEND pairs "${l}/FFTW-COPYING.txt|FFTW-COPYING.txt" "${l}/FFTW-COPYRIGHT.txt|FFTW-COPYRIGHT.txt")
    endif()
    if(with_zlibng)
        list(APPEND pairs "${l}/zlib-ng-LICENSE.md|zlib-ng-LICENSE.md")
    endif()
    if(with_asio)
        list(APPEND pairs "${src}/engine/third_party/asiosdk/LICENSE.txt|ASIO-SDK-LICENSE.txt"
                          "${l}/ASIO-SDK-host-LICENSE.txt|ASIO-SDK-host-LICENSE.txt" "${l}/GPL-3.0.txt|GPL-3.0.txt")
    endif()
    if(with_pffft)
        list(APPEND pairs "${src}/engine/third_party/pffft/LICENSE.txt|PFFFT-LICENSE.txt")
    endif()
    set(${out} "${pairs}" PARENT_SCOPE)
endfunction()

# The pages' copy of README.txt, written for the build (framework_plan.md, Section 159.47): README.txt describes every
# package, and the pages of a build carry only that build's texts. An entry of its lists (a line that begins with a file
# name, with the indented lines after it) stays only where the build carries the text it names; the paragraphs on the
# ASIO SDK go without ASIO; without FFTW the paragraph on the GNU General Public License says what applies instead, and
# pocketfft's entry what pocketfft does there; PFFFT's entry comes in where the build carries PFFFT's text and the
# README names none; and for the Android app the paragraph on the runtimes names the one it links. CMake splits lists at
# semicolons, so they are held as a placeholder while the text is taken apart.
function(scm_web_readme from to names with_fftw with_asio with_pffft for_android)
    file(READ "${from}" text)
    string(REPLACE "\r\n" "\n" text "${text}")
    string(REPLACE ";" "<scm-semicolon>" text "${text}")
    string(REGEX REPLACE "\n+$" "" text "${text}")
    string(REPLACE "\n\n" ";" blocks "${text}")
    set(entry_start "^([A-Za-z0-9_.+-]+\\.(txt|md))( |$)")
    set(indent "                        ")
    set(out "")
    foreach(block IN LISTS blocks)
        if(block MATCHES "^In the Windows package only:" OR block MATCHES "^The pages show Steinberg's ASIO Compatible")
            if(NOT with_asio)
                continue()
            endif()
        elseif(block MATCHES "^Because the engine and the gateway are linked with FFTW")
            if(NOT with_fftw AND NOT with_asio)
                set(block "No component under the GNU General Public License is linked into this build: the program's own licence\n(soundcardlab-LICENSE.txt) and the licences of the components above apply, each to its part.")
            elseif(NOT with_fftw)
                set(block "Because the engine is linked with the ASIO SDK under its GPLv3 option, the package as a whole is distributed under\nthe GNU General Public License, version 3 (GPL-3.0.txt): anyone who passes it on must do so under the GPL and\nmake the corresponding source code available, as the GPL describes.")
            endif()
        elseif(block MATCHES "^The Windows programs are linked with")
            if(for_android)
                set(block "The Android app carries LLVM's C++ runtime, libc++ with libc++abi, as libc++_shared.so, which its libraries\nshare. The app's build links it from the NDK's static libraries, unmodified, and keeps only the parts that the\nlibraries use. Its licence is the Apache License 2.0 with LLVM Exceptions (LLVM-runtimes-LICENSE.txt). The C library\nand the other system libraries the app uses (AAudio, zlib and the like) are the phone's own and do not come with the\napp.")
            endif()
        elseif(block MATCHES "^[A-Za-z0-9_.+-]+\\.(txt|md)( |\n|$)")
            string(REPLACE "\n" ";" lines "${block}")
            set(kept "")
            set(dropping FALSE)
            foreach(line IN LISTS lines)
                if(line MATCHES "${entry_start}")
                    list(FIND names "${CMAKE_MATCH_1}" at)
                    if(at LESS 0)
                        set(dropping TRUE)
                    else()
                        set(dropping FALSE)
                    endif()
                    if(NOT dropping AND NOT with_fftw AND line MATCHES "^pocketfft-LICENSE")
                        if(with_pffft)
                            set(line "pocketfft-LICENSE.md    pocketfft (3-clause BSD licence): the single-precision FFT of the engine, and the\n${indent}double-precision FFT of the engine and the gateway for the lengths PFFFT does not transform.")
                        else()
                            set(line "pocketfft-LICENSE.md    pocketfft (3-clause BSD licence): the engine's and the gateway's FFTs, in single and\n${indent}double precision.")
                        endif()
                    endif()
                endif()
                if(NOT dropping)
                    list(APPEND kept "${line}")
                    list(FIND names "PFFFT-LICENSE.txt" has_pffft)
                    if(line MATCHES "^pocketfft-LICENSE" AND has_pffft GREATER -1 AND NOT text MATCHES "PFFFT-LICENSE")
                        list(APPEND kept "PFFFT-LICENSE.txt       PFFFT 1.3.2, the marton78 fork (BSD-style licence, J. Pommier, H. Ayguen, D. Mambro and\n${indent}FFTPACK's UCAR notice): the double-precision FFT of the engine and the gateway for its lengths.")
                    endif()
                endif()
            endforeach()
            if(NOT kept)
                continue()
            endif()
            string(REPLACE ";" "\n" block "${kept}")
        endif()
        list(APPEND out "${block}")
    endforeach()
    string(REPLACE ";" "\n\n" text "${out}")
    string(REPLACE "<scm-semicolon>" ";" text "${text}")
    if(for_android)
        # The app has no launcher, and its recorder does not reach the HDF5 exports, which only the gateway links.
        string(REPLACE "the recorder, the launcher and the pages)" "the recorder, the app and the pages)" text "${text}")
        string(REPLACE "the HDF5 exports, linked into the gateway and the\nHDF5-COPYING_LBNL.txt   recorder; the second"
                       "the HDF5 exports, linked into the gateway; the\nHDF5-COPYING_LBNL.txt   second" text "${text}")
        # the QR Code generator and LLVM's runtime libraries, which the app alone carries, after the last entry of the
        # list of components (framework_plan.md, Section 178.10, for the second)
        set(llvm "LLVM-runtimes-LICENSE.txt\n\
${indent}LLVM's libc++ and libc++abi (Apache License 2.0 with LLVM Exceptions, their older parts also\n\
${indent}under the University of Illinois/NCSA or the MIT licence): libc++_shared.so, the C++ runtime\n\
${indent}that the app's libraries share. The same licences cover LLVM's libunwind and compiler-rt's\n\
${indent}builtins, which the NDK's compiler links into each of the app's libraries.\n")
        string(REPLACE "maps of the spectrogram and of the persistence pictures.\n"
                       "maps of the spectrogram and of the persistence pictures.\nQR-Code-generator-LICENSE.txt\n                        Project Nayuki's QR Code generator 1.8.0 (MIT licence): the QR code of the pages' address\n                        in the app.\n${llvm}"
                       text "${text}")
    endif()
    file(WRITE "${to}" "${text}\n")
endfunction()

# Writes <dest> afresh: each text copied unchanged (".md" named ".txt"), README.txt written for the build
# (scm_web_readme), and index.html linking them in the list's order. A ninth argument, optional, says whether the
# build is the Android app's (FOR_ANDROID in script mode).
function(scm_web_licences dest src with_hdf5 with_fftw with_zlibng with_asio with_pffft)
    set(with_zlib ${with_hdf5})
    if(ARGC GREATER 7)
        set(with_zlib ${ARGV7})
    endif()
    set(for_android FALSE)
    if(ARGC GREATER 8)
        set(for_android ${ARGV8})
    endif()
    set(copied "")
    set(readme_from "")
    scm_licence_files(pairs "${src}" ${with_hdf5} ${with_fftw} ${with_zlibng} ${with_asio} ${with_pffft} ${with_zlib})
    # The Android app's own: the QR Code generator, which its Java code carries (android/third_party/qrcodegen), and
    # LLVM's runtime libraries, libc++_shared.so among the app's libraries (framework_plan.md, Section 178.10)
    if(for_android)
        list(APPEND pairs "${src}/android/third_party/qrcodegen/LICENSE.txt|QR-Code-generator-LICENSE.txt"
                          "${src}/licenses/LLVM-runtimes-LICENSE.txt|LLVM-runtimes-LICENSE.txt")
    endif()
    file(REMOVE_RECURSE "${dest}")
    file(MAKE_DIRECTORY "${dest}")
    set(items "")
    foreach(pair IN LISTS pairs)
        string(FIND "${pair}" "|" bar REVERSE)
        string(SUBSTRING "${pair}" 0 ${bar} from)
        math(EXPR start "${bar} + 1")
        string(SUBSTRING "${pair}" ${start} -1 name)
        string(REGEX REPLACE "\\.md$" ".txt" name "${name}")
        if(NOT EXISTS "${from}" AND name STREQUAL "soundcardlab-LICENSE.txt")
            # as the package's own licenses/ folder: a warning, and the pages without the program's licence
            message(WARNING "web_licenses.cmake: there is no LICENSE file at the repository's root")
            continue()
        elseif(NOT EXISTS "${from}")
            message(FATAL_ERROR "web_licenses.cmake: ${from} is missing")
        endif()
        string(SUBSTRING "${pair}" ${start} -1 listed)  # the name as README.txt gives it, ".md" kept
        list(APPEND copied "${listed}")
        if(name STREQUAL "README.txt")
            set(readme_from "${from}")
        else()
            configure_file("${from}" "${dest}/${name}" COPYONLY)
        endif()
        string(APPEND items "<li><a href=\"${name}\">${name}</a></li>\n")
    endforeach()
    if(readme_from)
        scm_web_readme("${readme_from}" "${dest}/README.txt" "${copied}" ${with_fftw} ${with_asio} ${with_pffft}
                       ${for_android})
    endif()
    file(WRITE "${dest}/index.html"
         "<!DOCTYPE html>\n<html lang=\"en\">\n<head><meta charset=\"utf-8\"><title>Licences</title></head>\n<body>\n"
         "<h1>Licences</h1>\n<p>Below are the licences of this program and of the parts it includes. "
         "README.txt explains which licence covers which part.</p>\n<ul>\n${items}</ul>\n</body>\n</html>\n")
endfunction()

if(CMAKE_SCRIPT_MODE_FILE STREQUAL CMAKE_CURRENT_LIST_FILE)
    if(NOT SRC OR NOT DEST)
        message(FATAL_ERROR "web_licenses.cmake: give -DSRC=<repository root> and -DDEST=<folder to write>")
    endif()
    foreach(flag WITH_HDF5 WITH_FFTW WITH_ZLIBNG WITH_ASIO WITH_PFFFT)
        if(NOT DEFINED ${flag})
            set(${flag} OFF)
        endif()
    endforeach()
    if(NOT DEFINED WITH_ZLIB)
        set(WITH_ZLIB ${WITH_HDF5})
    endif()
    if(NOT DEFINED FOR_ANDROID)
        set(FOR_ANDROID OFF)
    endif()
    scm_web_licences("${DEST}" "${SRC}" ${WITH_HDF5} ${WITH_FFTW} ${WITH_ZLIBNG} ${WITH_ASIO} ${WITH_PFFFT}
                     ${WITH_ZLIB} ${FOR_ANDROID})
    message(STATUS "web_licenses.cmake: the licences written into ${DEST}")
endif()
