# oneMKL (Intel Simplified Software License) for the double-precision transforms of engine/src/fft.cpp, instead of
# FFTW (BUILDING.md, "oneMKL instead of FFTW"; notes/framework/framework_plan.md, Section 94): MKL's single dynamic
# library mkl_rt, linked dynamically, from MKL_ROOT, a folder holding conda's mkl-devel (Library\ on Windows) or an
# install of Intel's oneMKL. fft.cpp chooses the sequential layer before its first call. mkl_rt and the libraries it
# loads for a transform on any processor (mkl_core, mkl_sequential, and mkl_def, mkl_mc3, mkl_avx2 and mkl_avx512, one
# of which it picks for the processor) are copied beside the programs, so that they start from the build folder: the
# DLLs on Windows, the lib*.so.2 on Linux, with mkl_intel_lp64 (the LP64 interface, a library of its own there),
# where the programs link the copy (through its link name libmkl_rt.so) and so find it in the build folder. Linked from conda's folder instead, their run path would name that folder, whose libstdc++ and
# libgcc_s (conda installs them with mkl-devel) would then come before the system's.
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
    if(WIN32)
        target_link_libraries(${target} PUBLIC "${SCM_MKL_RT}")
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
    else()
        get_filename_component(lib_dir "${SCM_MKL_RT}" DIRECTORY)
        set(libs "")
        set(copies "")
        # on Linux mkl_rt also loads the LP64 interface as a library of its own (on Windows it is inside mkl_rt)
        foreach(name mkl_rt mkl_intel_lp64 mkl_core mkl_sequential mkl_def mkl_mc3 mkl_avx2 mkl_avx512)
            if(NOT EXISTS "${lib_dir}/lib${name}.so.2")
                message(FATAL_ERROR "oneMKL's lib${name}.so.2 not found in ${lib_dir} (MKL_ROOT ${MKL_ROOT})")
            endif()
            list(APPEND libs "${lib_dir}/lib${name}.so.2")
            list(APPEND copies "${CMAKE_BINARY_DIR}/lib${name}.so.2")
        endforeach()
        # the link name libmkl_rt.so beside them: linked by the versioned name, CMake would pass -lmkl_rt, which
        # looks for libmkl_rt.so; the programs record libmkl_rt.so.2, the library's own name (SONAME)
        add_custom_command(OUTPUT ${copies} "${CMAKE_BINARY_DIR}/libmkl_rt.so"
                           COMMAND ${CMAKE_COMMAND} -E copy_if_different ${libs} "${CMAKE_BINARY_DIR}"
                           COMMAND ${CMAKE_COMMAND} -E create_symlink libmkl_rt.so.2 "${CMAKE_BINARY_DIR}/libmkl_rt.so"
                           DEPENDS ${libs} COMMENT "oneMKL's libraries beside the programs" VERBATIM)
        add_custom_target(${target}_mkl_libs DEPENDS ${copies} "${CMAKE_BINARY_DIR}/libmkl_rt.so")
        add_dependencies(${target} ${target}_mkl_libs)
        target_link_libraries(${target} PUBLIC "${CMAKE_BINARY_DIR}/libmkl_rt.so")
        # the build folder in the programs' run path, whatever CMake makes of a library named .so.2
        target_link_options(${target} PUBLIC "LINKER:-rpath,${CMAKE_BINARY_DIR}")
    endif()
    message(STATUS "${target} FFT: oneMKL ${v}, dynamic, from ${SCM_MKL_RT}")
endfunction()
