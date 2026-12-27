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
#           [-DWITH_ZLIBNG=ON] [-DWITH_ASIO=ON] [-DWITH_PFFFT=ON] -P packaging/web_licenses.cmake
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

# Writes <dest> afresh: each text copied unchanged (".md" named ".txt") and index.html linking them in the list's order.
function(scm_web_licences dest src with_hdf5 with_fftw with_zlibng with_asio with_pffft)
    set(with_zlib ${with_hdf5})
    if(ARGC GREATER 7)
        set(with_zlib ${ARGV7})
    endif()
    scm_licence_files(pairs "${src}" ${with_hdf5} ${with_fftw} ${with_zlibng} ${with_asio} ${with_pffft} ${with_zlib})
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
        configure_file("${from}" "${dest}/${name}" COPYONLY)
        string(APPEND items "<li><a href=\"${name}\">${name}</a></li>\n")
    endforeach()
    # README.txt, which names each text, loses its line for zlib's text where that text stays out, so that it names no
    # file that the folder lacks (the Android app, which links Android's own zlib; framework_plan.md, Section 159.46).
    if(NOT with_zlib AND EXISTS "${dest}/README.txt")
        file(READ "${dest}/README.txt" readme)
        string(REGEX REPLACE "zlib-LICENSE\\.txt[^\r\n]*\r?\n" "" readme "${readme}")
        file(WRITE "${dest}/README.txt" "${readme}")
    endif()
    file(WRITE "${dest}/index.html"
         "<!DOCTYPE html>\n<html lang=\"en\">\n<head><meta charset=\"utf-8\"><title>Licences</title></head>\n<body>\n"
         "<h1>Licences</h1>\n<p>The program and the components it contains, each under its own licence; "
         "README.txt says which is which.</p>\n<ul>\n${items}</ul>\n</body>\n</html>\n")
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
    scm_web_licences("${DEST}" "${SRC}" ${WITH_HDF5} ${WITH_FFTW} ${WITH_ZLIBNG} ${WITH_ASIO} ${WITH_PFFFT}
                     ${WITH_ZLIB})
    message(STATUS "web_licenses.cmake: the licences written into ${DEST}")
endif()
