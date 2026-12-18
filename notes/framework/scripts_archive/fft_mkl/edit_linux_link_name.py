"""engine/cmake/scm_mkl.cmake, Linux: the copied libmkl_rt.so.2 also given its link name, libmkl_rt.so, a symbolic
link beside it, which the programs link. Linked by its versioned name, CMake passed it to the linker as -lmkl_rt,
which looks for libmkl_rt.so and stopped the engine's link ("cannot find -lmkl_rt"). The programs still record
libmkl_rt.so.2, the library's own name (its SONAME). Run from the repository's root."""
import pathlib

PAIRS = [
    ("""        add_custom_command(OUTPUT ${copies}
                           COMMAND ${CMAKE_COMMAND} -E copy_if_different ${libs} "${CMAKE_BINARY_DIR}"
                           DEPENDS ${libs} COMMENT "oneMKL's libraries beside the programs" VERBATIM)
        add_custom_target(${target}_mkl_libs DEPENDS ${copies})
        add_dependencies(${target} ${target}_mkl_libs)
        target_link_libraries(${target} PUBLIC "${CMAKE_BINARY_DIR}/libmkl_rt.so.2")
""",
     """        # the link name libmkl_rt.so beside them: linked by the versioned name, CMake would pass -lmkl_rt, which
        # looks for libmkl_rt.so; the programs record libmkl_rt.so.2, the library's own name (SONAME)
        add_custom_command(OUTPUT ${copies} "${CMAKE_BINARY_DIR}/libmkl_rt.so"
                           COMMAND ${CMAKE_COMMAND} -E copy_if_different ${libs} "${CMAKE_BINARY_DIR}"
                           COMMAND ${CMAKE_COMMAND} -E create_symlink libmkl_rt.so.2 "${CMAKE_BINARY_DIR}/libmkl_rt.so"
                           DEPENDS ${libs} COMMENT "oneMKL's libraries beside the programs" VERBATIM)
        add_custom_target(${target}_mkl_libs DEPENDS ${copies} "${CMAKE_BINARY_DIR}/libmkl_rt.so")
        add_dependencies(${target} ${target}_mkl_libs)
        target_link_libraries(${target} PUBLIC "${CMAKE_BINARY_DIR}/libmkl_rt.so")
"""),
    ("""# DLLs on Windows, the lib*.so.2 on Linux, where the programs link the copy of libmkl_rt.so.2 and so find it in the
# build folder.""",
     """# DLLs on Windows, the lib*.so.2 on Linux, where the programs link the copy (through its link name libmkl_rt.so) and
# so find it in the build folder."""),
]

p = pathlib.Path("engine/cmake/scm_mkl.cmake")
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
for old, new in PAIRS:
    if s.count(old) != 1:
        raise SystemExit(f"found {s.count(old)} times:\n{old}")
    s = s.replace(old, new)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("scm_mkl.cmake:", len(PAIRS), "edits")
