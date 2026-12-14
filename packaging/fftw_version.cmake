# Corrects the version in FFTW 3.3.10's CMakeLists.txt, which says 3.3.9 (set (FFTW_VERSION 3.3.9)): the library's
# version string, fftw_version, comes from it, and the programs report that string. Run before configuring FFTW:
#   cmake -DFILE=<fftw-3.3.10/CMakeLists.txt> -P fftw_version.cmake
if(NOT FILE)
    message(FATAL_ERROR "fftw_version.cmake: give -DFILE=<FFTW's CMakeLists.txt>")
endif()
file(READ "${FILE}" text)
string(FIND "${text}" "set (FFTW_VERSION 3.3.10)" done)
if(done EQUAL -1)
    string(FIND "${text}" "set (FFTW_VERSION 3.3.9)" at)
    if(at EQUAL -1)
        message(FATAL_ERROR "fftw_version.cmake: ${FILE} sets neither version 3.3.9 nor 3.3.10")
    endif()
    string(REPLACE "set (FFTW_VERSION 3.3.9)" "set (FFTW_VERSION 3.3.10)" text "${text}")
    file(WRITE "${FILE}" "${text}")
endif()
