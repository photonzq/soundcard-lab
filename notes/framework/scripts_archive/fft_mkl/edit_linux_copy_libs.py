"""engine/cmake/scm_mkl.cmake and build.sh: on Linux too, oneMKL's seven libraries copied beside the programs, which
link the copy of libmkl_rt.so.2 and find it through the build folder. Linked from conda's folder, the programs' run
path named that folder, which holds the libstdc++.so.6 and libgcc_s.so.1 that conda installs with mkl-devel, and ldd
showed the engine taking those instead of the system's (framework_plan.md, Section 94.3). libmkl_rt.so.2 finds the
others in its own folder (its RPATH is $ORIGIN/.). Run from the repository's root."""
import pathlib


def edit(path, pairs):
    p = pathlib.Path(path)
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        if s.count(old) != 1:
            raise SystemExit(f"{path}: found {s.count(old)} times:\n{old}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(path, len(pairs), "edits")


edit("engine/cmake/scm_mkl.cmake", [
    ("""# install of Intel's oneMKL. fft.cpp chooses the sequential layer before its first call. On Windows the DLLs that
# mkl_rt loads for a transform on any processor (mkl_core, mkl_sequential, and mkl_def, mkl_mc3, mkl_avx2 and
# mkl_avx512, one of which it picks for the processor) are copied beside the programs, so that they start from the
# build folder; on Linux the build's run path names MKL's folder, where mkl_rt finds the others.
""",
     """# install of Intel's oneMKL. fft.cpp chooses the sequential layer before its first call. mkl_rt and the libraries it
# loads for a transform on any processor (mkl_core, mkl_sequential, and mkl_def, mkl_mc3, mkl_avx2 and mkl_avx512, one
# of which it picks for the processor) are copied beside the programs, so that they start from the build folder: the
# DLLs on Windows, the lib*.so.2 on Linux, where the programs link the copy of libmkl_rt.so.2 and so find it in the
# build folder. Linked from conda's folder instead, their run path would name that folder, whose libstdc++ and
# libgcc_s (conda installs them with mkl-devel) would then come before the system's.
"""),
    ("""    target_compile_definitions(${target} PUBLIC SCM_MKL)
    target_include_directories(${target} SYSTEM PUBLIC "${SCM_MKL_INCLUDE_DIR}")
    target_link_libraries(${target} PUBLIC "${SCM_MKL_RT}")
    if(WIN32)
""",
     """    target_compile_definitions(${target} PUBLIC SCM_MKL)
    target_include_directories(${target} SYSTEM PUBLIC "${SCM_MKL_INCLUDE_DIR}")
    if(WIN32)
        target_link_libraries(${target} PUBLIC "${SCM_MKL_RT}")
"""),
    ("""        add_dependencies(${target} ${target}_mkl_dlls)
    endif()
""",
     """        add_dependencies(${target} ${target}_mkl_dlls)
    else()
        get_filename_component(lib_dir "${SCM_MKL_RT}" DIRECTORY)
        set(libs "")
        set(copies "")
        foreach(name mkl_rt mkl_core mkl_sequential mkl_def mkl_mc3 mkl_avx2 mkl_avx512)
            if(NOT EXISTS "${lib_dir}/lib${name}.so.2")
                message(FATAL_ERROR "oneMKL's lib${name}.so.2 not found in ${lib_dir} (MKL_ROOT ${MKL_ROOT})")
            endif()
            list(APPEND libs "${lib_dir}/lib${name}.so.2")
            list(APPEND copies "${CMAKE_BINARY_DIR}/lib${name}.so.2")
        endforeach()
        add_custom_command(OUTPUT ${copies}
                           COMMAND ${CMAKE_COMMAND} -E copy_if_different ${libs} "${CMAKE_BINARY_DIR}"
                           DEPENDS ${libs} COMMENT "oneMKL's libraries beside the programs" VERBATIM)
        add_custom_target(${target}_mkl_libs DEPENDS ${copies})
        add_dependencies(${target} ${target}_mkl_libs)
        target_link_libraries(${target} PUBLIC "${CMAKE_BINARY_DIR}/libmkl_rt.so.2")
        # the build folder in the programs' run path, whatever CMake makes of a library named .so.2
        target_link_options(${target} PUBLIC "LINKER:-rpath,${CMAKE_BINARY_DIR}")
    endif()
"""),
])

edit("build.sh", [
    ("""# from --mkl-dir (default mkl/ in --deps, where conda's mkl-devel is installed); the programs find it through the build's
# run path. FFTW is then left out. off (the default) leaves oneMKL out.
""",
     """# from --mkl-dir (default mkl/ in --deps, where conda's mkl-devel is installed) and copies the libraries it loads beside
# the programs, where they find them. FFTW is then left out. off (the default) leaves oneMKL out.
"""),
    ("""        elif [ "$mkl" = on ]; then echo "fft: oneMKL, dynamic (mkl_rt through the run path)$( [ -n "$mv" ] && printf ', version %s' "$mv")"
""",
     """        elif [ "$mkl" = on ]; then echo "fft: oneMKL, dynamic (mkl_rt, its libraries beside the programs)$( [ -n "$mv" ] && printf ', version %s' "$mv")"
"""),
])
