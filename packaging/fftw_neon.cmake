# Gives FFTW 3.3.10's CMake build its NEON code for doubles on AArch64 and the ARMv8 cycle counter, which its configure
# build has as --enable-neon and --enable-armv8-cntvct-el0 but its CMake build lacks (framework_plan.md, Sections 158.7
# to 158.9; FFTW's pull request #275, which vcpkg applies as ports/fftw3/neon.patch, has waited since 2022). It edits
# FFTW's source tree before FFTW is configured:
#   - CMakeLists.txt: an option ENABLE_NEON, off by default, which defines HAVE_NEON and compiles the codelets of
#     dft/simd/neon and rdft/simd/neon (refused for long double and quad precision, and for double precision on a
#     processor other than AArch64, where FFTW's NEON code is single precision only); and an option
#     ENABLE_ARMV8_CNTVCT, off by default, which defines HAVE_ARMV8_CNTVCT_EL0, so that kernel/cycle.h reads the ARMv8
#     virtual counter and FFTW measures its plans instead of estimating them (FFTW 3.3.11's configure does so by
#     default on Linux);
#   - cmake.config.h.in: both as #cmakedefine lines (it holds HAVE_NEON as a fixed "#undef" comment);
#   - kernel/ifftw.h: NEON among the extensions that define HAVE_SIMD, which turns on FFTW's tracking of array
#     alignment, as FFTW 3.3.11 has it (commit 806fb415, "Missing HAVE_NEON => HAVE_SIMD").
# With both options off the generated config.h defines the same macros as the unpatched tree's (it gains one comment
# line, "#undef HAVE_ARMV8_CNTVCT_EL0"), and the same files are compiled, so an x86-64 build is unchanged. Each edit
# replaces an exact string: a string that is neither there nor already replaced stops the script before it writes
# anything, and a second run changes nothing. LF and CRLF line ends both work; CMake writes a file with the line ends
# of its platform (LF on Linux, where this runs; CRLF on Windows), which changes nothing for the compiler. Run before
# configuring FFTW:
#   cmake -DDIR=<fftw-3.3.10> -P fftw_neon.cmake
if(NOT DIR)
    message(FATAL_ERROR "fftw_neon.cmake: give -DDIR=<FFTW's source folder, fftw-3.3.10>")
endif()

# One edit of the text in the variable named by text_var: `new` already there, nothing; else `old` there exactly once,
# replaced by `new`; else stop, naming the file and the text.
function(fftw_edit text_var file old new)
    set(text "${${text_var}}")
    string(FIND "${text}" "${new}" done)
    if(NOT done EQUAL -1)
        return()
    endif()
    string(FIND "${text}" "${old}" at)
    if(at EQUAL -1)
        message(FATAL_ERROR
            "fftw_neon.cmake: ${file}: the text to change is not there (another FFTW version?):\n${old}")
    endif()
    string(LENGTH "${old}" n)
    math(EXPR after "${at} + ${n}")
    string(SUBSTRING "${text}" ${after} -1 rest)
    string(FIND "${rest}" "${old}" again)
    if(NOT again EQUAL -1)
        message(FATAL_ERROR "fftw_neon.cmake: ${file}: the text to change is there more than once:\n${old}")
    endif()
    string(REPLACE "${old}" "${new}" text "${text}")
    set(${text_var} "${text}" PARENT_SCOPE)
endfunction()

# Reads a file with its line ends made LF; remembers whether they were CRLF.
function(fftw_read file text_var crlf_var)
    if(NOT EXISTS "${DIR}/${file}")
        message(FATAL_ERROR "fftw_neon.cmake: ${DIR}/${file} is missing")
    endif()
    file(READ "${DIR}/${file}" text)
    string(FIND "${text}" "\r\n" cr)
    if(cr EQUAL -1)
        set(${crlf_var} FALSE PARENT_SCOPE)
    else()
        set(${crlf_var} TRUE PARENT_SCOPE)
        string(REPLACE "\r\n" "\n" text "${text}")
    endif()
    set(${text_var} "${text}" PARENT_SCOPE)
endfunction()

# Writes a file back with its own line ends, only when its text changed.
function(fftw_write file text crlf before)
    if(text STREQUAL before)
        return()
    endif()
    if(crlf)
        string(REPLACE "\n" "\r\n" text "${text}")
    endif()
    file(WRITE "${DIR}/${file}" "${text}")
    message(STATUS "fftw_neon.cmake: ${file} edited")
endfunction()

# ---- CMakeLists.txt --------------------------------------------------------------------------------------------------
fftw_read(CMakeLists.txt cm cm_crlf)
set(cm_before "${cm}")
fftw_edit(cm CMakeLists.txt [=[option (ENABLE_AVX2 "Compile with AVX2 instruction set support" OFF)
]=] [=[option (ENABLE_AVX2 "Compile with AVX2 instruction set support" OFF)
option (ENABLE_NEON "Compile with NEON instruction set support (single precision, or double on AArch64)" OFF)
option (ENABLE_ARMV8_CNTVCT "Read the ARMv8 virtual counter CNTVCT_EL0 as the cycle counter" OFF)
]=])
fftw_edit(cm CMakeLists.txt [=[if (HAVE_SSE2 OR HAVE_AVX)
  set (HAVE_SIMD TRUE)
endif ()
]=] [=[if (ENABLE_NEON)
  if (ENABLE_LONG_DOUBLE OR ENABLE_QUAD_PRECISION)
    message (FATAL_ERROR "NEON works in single or double precision only")
  endif ()
  if (NOT ENABLE_FLOAT AND NOT CMAKE_SYSTEM_PROCESSOR MATCHES "^(aarch64|arm64|ARM64)$")
    message (FATAL_ERROR "NEON in double precision needs AArch64, not ${CMAKE_SYSTEM_PROCESSOR}")
  endif ()
  set (HAVE_NEON TRUE)
endif ()

if (ENABLE_ARMV8_CNTVCT)
  set (HAVE_ARMV8_CNTVCT_EL0 TRUE)
endif ()

if (HAVE_SSE2 OR HAVE_AVX)
  set (HAVE_SIMD TRUE)
endif ()
]=])
fftw_edit(cm CMakeLists.txt [=[file(GLOB           fftw_dft_simd_avx2_SOURCE       dft/simd/avx2/*.c   dft/simd/avx2/*.h dft/simd/avx2-128/*.c   dft/simd/avx2-128/*.h)
]=] [=[file(GLOB           fftw_dft_simd_avx2_SOURCE       dft/simd/avx2/*.c   dft/simd/avx2/*.h dft/simd/avx2-128/*.c   dft/simd/avx2-128/*.h)
file(GLOB           fftw_dft_simd_neon_SOURCE       dft/simd/neon/*.c   dft/simd/neon/*.h)
]=])
fftw_edit(cm CMakeLists.txt [=[file(GLOB           fftw_rdft_simd_avx2_SOURCE      rdft/simd/avx2/*.c  rdft/simd/avx2/*.h rdft/simd/avx2-128/*.c  rdft/simd/avx2-128/*.h)
]=] [=[file(GLOB           fftw_rdft_simd_avx2_SOURCE      rdft/simd/avx2/*.c  rdft/simd/avx2/*.h rdft/simd/avx2-128/*.c  rdft/simd/avx2-128/*.h)
file(GLOB           fftw_rdft_simd_neon_SOURCE      rdft/simd/neon/*.c  rdft/simd/neon/*.h)
]=])
fftw_edit(cm CMakeLists.txt [=[if (HAVE_AVX2)
  list (APPEND SOURCEFILES ${fftw_dft_simd_avx2_SOURCE} ${fftw_rdft_simd_avx2_SOURCE})
endif ()
]=] [=[if (HAVE_AVX2)
  list (APPEND SOURCEFILES ${fftw_dft_simd_avx2_SOURCE} ${fftw_rdft_simd_avx2_SOURCE})
endif ()

if (HAVE_NEON)
  list (APPEND SOURCEFILES ${fftw_dft_simd_neon_SOURCE} ${fftw_rdft_simd_neon_SOURCE})
endif ()
]=])

# ---- cmake.config.h.in -----------------------------------------------------------------------------------------------
fftw_read(cmake.config.h.in ch ch_crlf)
set(ch_before "${ch}")
fftw_edit(ch cmake.config.h.in [=[/* #undef HAVE_NEON */]=] [=[#cmakedefine HAVE_NEON 1]=])
fftw_edit(ch cmake.config.h.in [=[/* #undef HAVE_ARMV8CC */
]=] [=[/* #undef HAVE_ARMV8CC */

/* Define if you have enabled the CNTVCT_EL0 cycle counter on ARMv8 */
#cmakedefine HAVE_ARMV8_CNTVCT_EL0 1
]=])

# ---- kernel/ifftw.h --------------------------------------------------------------------------------------------------
fftw_read(kernel/ifftw.h ih ih_crlf)
set(ih_before "${ih}")
fftw_edit(ih kernel/ifftw.h [=[      defined(HAVE_MIPS_PS) || \
]=] [=[      defined(HAVE_MIPS_PS) || defined(HAVE_NEON) || \
]=])

# Every edit has been checked before any file is written.
fftw_write(CMakeLists.txt "${cm}" ${cm_crlf} "${cm_before}")
fftw_write(cmake.config.h.in "${ch}" ${ch_crlf} "${ch_before}")
fftw_write(kernel/ifftw.h "${ih}" ${ih_crlf} "${ih_before}")
