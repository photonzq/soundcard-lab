"""One-off edit, kept in the archive (plan Section 159.47): the pages' copy of licenses/README.txt written for the build,
in packaging/web_licenses.cmake, as the user asked ("fit it"). A new function, scm_web_readme, keeps each entry of the
README's lists only where the build carries the text it names (an entry is a line that begins with a file name, with
the indented lines after it), drops the paragraphs on the ASIO SDK without ASIO, replaces the paragraph on the GPL
without FFTW, describes pocketfft's part without FFTW, adds PFFFT's entry where the build carries PFFFT's text and the
README names none, and replaces the paragraph on the runtimes for the Android app (FOR_ANDROID in script mode, a ninth
argument of scm_web_licences). It takes the place of 159.46's removal of the zlib line, which its rule for entries
covers. Writes nothing unless every anchor occurs once. Run from the repository root."""
import sys
from pathlib import Path

FUNCTION = r'''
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
                set(block "Because the engine is linked with the ASIO SDK under its GPLv3 option, the package as a whole is distributed under\nthe GNU General Public License, version 3 (GPL-3.0.txt): anyone who passes it on must do so under the GPL and\nmake the corresponding source code available, as the GPL describes. The program's own code keeps its licence\n(soundcardlab-LICENSE.txt), which permits this combination.")
            endif()
        elseif(block MATCHES "^The Windows programs are linked with")
            if(for_android)
                set(block "The Android libraries are linked with LLVM's libc++, statically, under the Apache License 2.0 with LLVM\nExceptions, whose exception asks for no notice for the parts that a program's object code embeds.")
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
                            set(line "pocketfft-LICENSE.md    pocketfft (3-clause BSD licence): the single-precision FFT of the engine, and the\n${indent}double-precision FFT of the engine and the gateway for the lengths that PFFFT does not transform.")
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
    file(WRITE "${to}" "${text}\n")
endfunction()
'''

EDITS = [
("""# Writes <dest> afresh: each text copied unchanged (".md" named ".txt") and index.html linking them in the list's order.
function(scm_web_licences dest src with_hdf5 with_fftw with_zlibng with_asio with_pffft)
    set(with_zlib ${with_hdf5})
    if(ARGC GREATER 7)
        set(with_zlib ${ARGV7})
    endif()""",
FUNCTION.lstrip("\n") + """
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
    set(readme_from "")"""),
("""        configure_file("${from}" "${dest}/${name}" COPYONLY)
        string(APPEND items "<li><a href=\\"${name}\\">${name}</a></li>\\n")
    endforeach()
    # README.txt, which names each text, loses its line for zlib's text where that text stays out, so that it names no
    # file that the folder lacks (the Android app, which links Android's own zlib; framework_plan.md, Section 159.46).
    if(NOT with_zlib AND EXISTS "${dest}/README.txt")
        file(READ "${dest}/README.txt" readme)
        string(REGEX REPLACE "zlib-LICENSE\\\\.txt[^\\r\\n]*\\r?\\n" "" readme "${readme}")
        file(WRITE "${dest}/README.txt" "${readme}")
    endif()""",
"""        string(SUBSTRING "${pair}" ${start} -1 listed)  # the name as README.txt gives it, ".md" kept
        list(APPEND copied "${listed}")
        if(name STREQUAL "README.txt")
            set(readme_from "${from}")
        else()
            configure_file("${from}" "${dest}/${name}" COPYONLY)
        endif()
        string(APPEND items "<li><a href=\\"${name}\\">${name}</a></li>\\n")
    endforeach()
    if(readme_from)
        scm_web_readme("${readme_from}" "${dest}/README.txt" "${copied}" ${with_fftw} ${with_asio} ${with_pffft}
                       ${for_android})
    endif()"""),
("""    if(NOT DEFINED WITH_ZLIB)
        set(WITH_ZLIB ${WITH_HDF5})
    endif()
    scm_web_licences("${DEST}" "${SRC}" ${WITH_HDF5} ${WITH_FFTW} ${WITH_ZLIBNG} ${WITH_ASIO} ${WITH_PFFFT}
                     ${WITH_ZLIB})""",
"""    if(NOT DEFINED WITH_ZLIB)
        set(WITH_ZLIB ${WITH_HDF5})
    endif()
    if(NOT DEFINED FOR_ANDROID)
        set(FOR_ANDROID OFF)
    endif()
    scm_web_licences("${DEST}" "${SRC}" ${WITH_HDF5} ${WITH_FFTW} ${WITH_ZLIBNG} ${WITH_ASIO} ${WITH_PFFFT}
                     ${WITH_ZLIB} ${FOR_ANDROID})"""),
("""#     cmake -DSRC=<repository root> -DDEST=<folder to write> [-DWITH_HDF5=ON] [-DWITH_ZLIB=OFF] [-DWITH_FFTW=ON]
#           [-DWITH_ZLIBNG=ON] [-DWITH_ASIO=ON] [-DWITH_PFFFT=ON] -P packaging/web_licenses.cmake""",
"""#     cmake -DSRC=<repository root> -DDEST=<folder to write> [-DWITH_HDF5=ON] [-DWITH_ZLIB=OFF] [-DWITH_FFTW=ON]
#           [-DWITH_ZLIBNG=ON] [-DWITH_ASIO=ON] [-DWITH_PFFFT=ON] [-DFOR_ANDROID=ON] -P packaging/web_licenses.cmake"""),
]

p = Path("packaging/web_licenses.cmake")
t = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in t else "\n"
s = t.replace("\r\n", "\n")
for old, new in EDITS:
    if s.count(old) != 1:
        sys.exit("anchor not found once: " + old[:80])
for old, new in EDITS:
    s = s.replace(old, new)
p.write_bytes(s.replace("\n", nl).encode("utf-8"))
print("web_licenses.cmake edited")
