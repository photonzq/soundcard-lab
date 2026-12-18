# oneMKL (Intel Simplified Software License) for the double-precision transforms of engine/src/fft.cpp, instead of
# FFTW (BUILDING.md, "oneMKL instead of FFTW"; notes/framework/framework_plan.md, Section 94): MKL's single dynamic
# library mkl_rt, linked dynamically, from MKL_ROOT, a folder holding conda's mkl-devel (Library\ on Windows) or an
# install of Intel's oneMKL. fft.cpp chooses the sequential layer before its first call. On Windows the DLLs that
# mkl_rt loads for a transform on any processor (mkl_core, mkl_sequential, and mkl_def, mkl_mc3, mkl_avx2 and
# mkl_avx512, one of which it picks for the processor) are copied beside the programs, so that they start from the
# build folder; on Linux the build's run path names MKL's folder, where mkl_rt finds the others.
set(MKL_ROOT "" CACHE PATH "oneMKL's folder: a conda prefix with mkl-devel, or an install of Intel's oneMKL")

function(scm_link_mkl target)
    find_path(SCM_MKL_INCLUDE_DIR mkl_dfti.h HINTS "${MKL_ROOT}" PATH_SUFFIXES Library/include include NO_DEFAULT_PATH)
    find_library(SCM_MKL_RT NAMES mkl_rt HINTS "${MKL_ROOT}" PATH_SUFFIXES Library/lib lib lib/intel64 NO_DEFAULT_PATH)
    if(NOT SCM_MKL_INCLUDE_DIR OR NOT SCM_MKL_RT)
        message(FATAL_ERROR "oneMKL not found in MKL_ROOT (${MKL_ROOT}): it needs mkl_dfti.h and mkl_rt's library. "
                            "BUILDING.md (\"oneMKL instead of FFTW\") says how to install it.")
    endif()
    file(STRINGS "${SCM_MKL_INCLUDE_DIR}/mkl_version.h" v REGEX "^#define INTEL_MKL_VERSION +[0-9]+")
    string(REGEX REPLACE ".* ([0-9]+)$" "\\1" v "${v}")
    set(SCM_MKL_VERSION "${v}" PARENT_SCOPE)
    target_compile_definitions(${target} PUBLIC SCM_MKL)
    target_include_directories(${target} SYSTEM PUBLIC "${SCM_MKL_INCLUDE_DIR}")
    target_link_libraries(${target} PUBLIC "${SCM_MKL_RT}")
    if(WIN32)
        find_path(SCM_MKL_BIN_DIR mkl_rt.2.dll HINTS "${MKL_ROOT}" PATH_SUFFIXES Library/bin bin bin/intel64 redist/intel64
                  NO_DEFAULT_PATH)
        set(dlls "")
        foreach(name mkl_rt mkl_core mkl_sequential mkl_def mkl_mc3 mkl_avx2 mkl_avx512)
            if(NOT EXISTS "${SCM_MKL_BIN_DIR}/${name}.2.dll")
                message(FATAL_ERROR "oneMKL's ${name}.2.dll not found in ${SCM_MKL_BIN_DIR} (MKL_ROOT ${MKL_ROOT})")
            endif()
            list(APPEND dlls "${SCM_MKL_BIN_DIR}/${name}.2.dll")
        endforeach()
        add_custom_target(${target}_mkl_dlls
                          COMMAND ${CMAKE_COMMAND} -E copy_if_different ${dlls} "${CMAKE_BINARY_DIR}"
                          COMMENT "oneMKL's DLLs beside the programs" VERBATIM)
        add_dependencies(${target} ${target}_mkl_dlls)
    endif()
    message(STATUS "${target} FFT: oneMKL ${v}, dynamic, from ${SCM_MKL_RT}")
endfunction()
