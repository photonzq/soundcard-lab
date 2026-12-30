import sys, os
root = sys.argv[1]


def edit(rel, reps):
    p = os.path.join(root, rel)
    s = open(p, encoding="utf-8", newline="").read()
    crlf = "\r\n" in s
    s = s.replace("\r\n", "\n")
    assert "\r" not in s
    for a, b in reps:
        assert s.count(a) == 1, (rel, a[:70])
        s = s.replace(a, b)
    open(p, "w", encoding="utf-8", newline="").write(s.replace("\n", "\r\n") if crlf else s)
    for i, line in enumerate(s.split("\n"), 1):
        if len(line) > 120:
            print(rel, "long", i, len(line))


# ---- engine/CMakeLists.txt ---------------------------------------------------------------------------------------
edit("engine/CMakeLists.txt", [
    ("# The portable core: ring, block records, events, shared-memory layout, packet ingest, FFT, spectrum,\n"
     "# generator, output ring, demodulator and delay estimator.",
     "# The portable core: ring, block records, events, shared-memory layout, packet ingest, FFT (src/fft.cpp, below),\n"
     "# spectrum, generator, output ring, demodulator and delay estimator."),
    ("    src/asio_core.cpp\n    src/fft.cpp\n    src/spectrum.cpp\n",
     "    src/asio_core.cpp\n    src/spectrum.cpp\n"),
    ("# pocketfft (BSD-3), vendored at a fixed upstream commit; see third_party/pocketfft/README.md.\n"
     "target_include_directories(engine_core SYSTEM PUBLIC third_party/pocketfft)\n",
     "# pocketfft (BSD-3), vendored at a fixed upstream commit; see third_party/pocketfft/README.md.\n"
     "target_include_directories(engine_core SYSTEM PUBLIC third_party/pocketfft)\n"
     "# The FFT layer (src/fft.h, src/fft.cpp) with its double-precision library (below). With SCM_FFT_SHARED, the packages'\n"
     "# build (CMakePresets.json), it is a shared library of its own, scmfft (scmfft.dll, libscmfft.so), which the engine,\n"
     "# the gateway and the check programs link and the launcher loads to measure FFTW's plans; it exports the functions of\n"
     "# fft.h alone, so that FFTW's names and those of its runtime stay inside it, and a library of another FFT built behind\n"
     "# the same functions can take its place (framework_plan.md, Sections 178.4 to 178.6). Without it, the default and the\n"
     "# checks' build, the layer is part of engine_core, and the gateway compiles it into its own library.\n"
     "option(SCM_FFT_SHARED \"Build the FFT layer with its FFT library as one shared library, scmfft, beside the programs\" OFF)\n"
     "if(SCM_FFT_SHARED)\n"
     "    if(ANDROID)  # the Android build keeps the layer linked in (Section 178.4)\n"
     "        message(FATAL_ERROR \"SCM_FFT_SHARED: the Android build links the FFT layer into its programs; configure without it\")\n"
     "    endif()\n"
     "    add_library(scmfft SHARED src/fft.cpp)\n"
     "    target_include_directories(scmfft PUBLIC src)\n"
     "    target_include_directories(scmfft SYSTEM PRIVATE third_party/pocketfft)\n"
     "    # SCM_FFT_BUILDING_LIBRARY marks fft.h's functions for export; SCM_FFT_SHARED, for the programs that link the\n"
     "    # library, for import (fft.h, SCM_FFT_API)\n"
     "    target_compile_definitions(scmfft PRIVATE SCM_FFT_BUILDING_LIBRARY INTERFACE SCM_FFT_SHARED)\n"
     "    # Linux: nothing visible but what fft.h marks (MSVC exports only what is marked); the static FFTW and the static\n"
     "    # C++ runtime linked into the library (the root CMakeLists.txt) keep their names inside it (--exclude-libs)\n"
     "    set_target_properties(scmfft PROPERTIES C_VISIBILITY_PRESET hidden CXX_VISIBILITY_PRESET hidden\n"
     "                                            VISIBILITY_INLINES_HIDDEN ON)\n"
     "    if(NOT WIN32)\n"
     "        target_link_options(scmfft PRIVATE \"LINKER:--exclude-libs,ALL\")\n"
     "    endif()\n"
     "    target_link_libraries(scmfft PRIVATE Threads::Threads)\n"
     "    scm_version_resource(scmfft \"soundcardlab FFT library\")\n"
     "    target_link_libraries(engine_core PUBLIC scmfft)\n"
     "    # Windows finds a program's DLLs in its own folder first: in the build folder the library is copied to the check\n"
     "    # programs' folder (diagnostics/CMakeLists.txt) and, in the package's build, to the gateway's; the engine is built\n"
     "    # beside it. The package holds one copy, in bin/ beside the programs. On Linux the build's run path finds it.\n"
     "    if(WIN32)\n"
     "        set(scm_fft_copies \"\")\n"
     "        if(NOT CMAKE_BINARY_DIR STREQUAL CMAKE_CURRENT_BINARY_DIR)\n"
     "            list(APPEND scm_fft_copies \"${CMAKE_BINARY_DIR}\" \"${CMAKE_BINARY_DIR}/gateway\")\n"
     "        endif()\n"
     "        foreach(dir IN LISTS scm_fft_copies)\n"
     "            add_custom_command(TARGET scmfft POST_BUILD\n"
     "                               COMMAND \"${CMAKE_COMMAND}\" -E make_directory \"${dir}\"\n"
     "                               COMMAND \"${CMAKE_COMMAND}\" -E copy_if_different \"$<TARGET_FILE:scmfft>\" \"${dir}\" VERBATIM)\n"
     "        endforeach()\n"
     "    endif()\n"
     "    set(scm_fft_target scmfft)\n"
     "    set(scm_fft_scope PRIVATE)  # the programs see fft.h alone, whichever FFT library the file holds\n"
     "else()\n"
     "    target_sources(engine_core PRIVATE src/fft.cpp)\n"
     "    set(scm_fft_target engine_core)\n"
     "    set(scm_fft_scope PUBLIC)\n"
     "endif()\n"),
    ("if(ENGINE_FFTW)\n"
     "    find_package(FFTW3 CONFIG REQUIRED)\n"
     "    target_compile_definitions(engine_core PUBLIC SCM_FFTW)\n"
     "    target_link_libraries(engine_core PUBLIC FFTW3::fftw3)\n",
     "if(ENGINE_FFTW)\n"
     "    find_package(FFTW3 CONFIG REQUIRED)\n"
     "    target_compile_definitions(${scm_fft_target} ${scm_fft_scope} SCM_FFTW)\n"
     "    target_link_libraries(${scm_fft_target} ${scm_fft_scope} FFTW3::fftw3)\n"),
    ("    include(cmake/scm_mkl.cmake)\n    scm_link_mkl(engine_core)\n",
     "    include(cmake/scm_mkl.cmake)\n    scm_link_mkl(${scm_fft_target})\n"),
    ("    target_compile_definitions(engine_core PUBLIC SCM_PFFFT)\n"
     "    target_link_libraries(engine_core PUBLIC engine_pffft)\n",
     "    target_compile_definitions(${scm_fft_target} ${scm_fft_scope} SCM_PFFFT)\n"
     "    target_link_libraries(${scm_fft_target} ${scm_fft_scope} engine_pffft)\n"),
    ("# fft_wisdom, with FFTW only: measures FFTW's plans into the wisdom file that the engine and the gateway read\n"
     "# (apps/fft_wisdom.cpp; framework_plan.md, Section 98). oneMKL and pocketfft measure nothing.\n"
     "if(ENGINE_FFTW)\n"
     "    add_executable(fft_wisdom apps/fft_wisdom.cpp)\n"
     "    target_link_libraries(fft_wisdom PRIVATE engine_core)\n"
     "endif()\n"
     "\n", ""),
])

# ---- gateway/CMakeLists.txt --------------------------------------------------------------------------------------
edit("gateway/CMakeLists.txt", [
    ("    list(APPEND ENGINE_SHARED \"${ENGINE_SRC}/shm_posix.cpp\")  # objects in /dev/shm (interfaces.md, Section 27.1)\n"
     "endif()\n",
     "    list(APPEND ENGINE_SHARED \"${ENGINE_SRC}/shm_posix.cpp\")  # objects in /dev/shm (interfaces.md, Section 27.1)\n"
     "endif()\n"
     "# The package's build with the shared FFT library (SCM_FFT_SHARED, engine/CMakeLists.txt): the gateway links the\n"
     "# engine's library, scmfft, instead of compiling fft.cpp, and so takes the engine's FFT library with it\n"
     "# (framework_plan.md, Section 178.6). The library is the engine's target, so the gateway's own build cannot have it.\n"
     "if(SCM_FFT_SHARED AND NOT TARGET scmfft)\n"
     "    message(FATAL_ERROR \"SCM_FFT_SHARED: the gateway links the engine's shared FFT library, which the root \"\n"
     "                        \"CMakeLists.txt builds; configure the root folder, or the gateway without SCM_FFT_SHARED.\")\n"
     "endif()\n"
     "if(TARGET scmfft)\n"
     "    list(REMOVE_ITEM ENGINE_SHARED \"${ENGINE_SRC}/fft.cpp\")\n"
     "endif()\n"),
    ("if((GATEWAY_FFTW AND GATEWAY_MKL) OR (GATEWAY_PFFFT AND (GATEWAY_FFTW OR GATEWAY_MKL)))\n"
     "    message(FATAL_ERROR \"GATEWAY_FFTW, GATEWAY_MKL and GATEWAY_PFFFT: the double-precision transform is one of them\")\n"
     "endif()\n"
     "if(GATEWAY_FFTW)\n",
     "if((GATEWAY_FFTW AND GATEWAY_MKL) OR (GATEWAY_PFFFT AND (GATEWAY_FFTW OR GATEWAY_MKL)))\n"
     "    message(FATAL_ERROR \"GATEWAY_FFTW, GATEWAY_MKL and GATEWAY_PFFFT: the double-precision transform is one of them\")\n"
     "endif()\n"
     "if(TARGET scmfft)\n"
     "    # one FFT library for both programs: the gateway's options must name the engine's\n"
     "    foreach(side ENGINE GATEWAY)\n"
     "        set(scm_${side}_fft pocketfft)\n"
     "        foreach(lib FFTW MKL PFFFT)\n"
     "            if(${side}_${lib})\n"
     "                set(scm_${side}_fft ${lib})\n"
     "            endif()\n"
     "        endforeach()\n"
     "    endforeach()\n"
     "    if(NOT scm_ENGINE_fft STREQUAL scm_GATEWAY_fft)\n"
     "        message(FATAL_ERROR \"SCM_FFT_SHARED: the gateway takes the engine's FFT library (${scm_ENGINE_fft}), but its \"\n"
     "                            \"options name ${scm_GATEWAY_fft}: set GATEWAY_FFTW, GATEWAY_MKL and GATEWAY_PFFFT as the \"\n"
     "                            \"engine's.\")\n"
     "    endif()\n"
     "    target_link_libraries(gateway_lib PUBLIC scmfft)\n"
     "    message(STATUS \"Gateway FFT: the engine's shared library scmfft (${scm_ENGINE_fft})\")\n"
     "elseif(GATEWAY_FFTW)\n"),
])

# ---- the root CMakeLists.txt -------------------------------------------------------------------------------------
edit("CMakeLists.txt", [
    ("    string(APPEND CMAKE_EXE_LINKER_FLAGS \" -static-libstdc++ -static-libgcc\")\n",
     "    string(APPEND CMAKE_EXE_LINKER_FLAGS \" -static-libstdc++ -static-libgcc\")\n"
     "    # the same for the FFT library (SCM_FFT_SHARED), which keeps the runtime's names inside it (--exclude-libs,\n"
     "    # engine/CMakeLists.txt)\n"
     "    string(APPEND CMAKE_SHARED_LINKER_FLAGS \" -static-libstdc++ -static-libgcc\")\n"),
    ("#   bin/                 engine, gateway, recorder\n",
     "#   bin/                 engine, gateway, recorder, and with SCM_FFT_SHARED the FFT library (scmfft.dll,\n"
     "#                        libscmfft.so) that the engine and the gateway load and the launcher measures with\n"),
    ("install(TARGETS engine gateway recorder RUNTIME DESTINATION bin)\n"
     "if(ENGINE_FFTW)  # the program that measures FFTW's plans, which the launcher runs first (Section 98)\n"
     "    install(TARGETS fft_wisdom RUNTIME DESTINATION bin)\n"
     "endif()\n",
     "install(TARGETS engine gateway recorder RUNTIME DESTINATION bin)\n"
     "if(TARGET scmfft)  # the FFT layer's library beside the programs (framework_plan.md, Section 178.6)\n"
     "    # The DLL (RUNTIME) or the .so (LIBRARY) in bin/; the Windows import library only for a build that asks for it.\n"
     "    install(TARGETS scmfft RUNTIME DESTINATION bin LIBRARY DESTINATION bin ARCHIVE DESTINATION lib EXCLUDE_FROM_ALL)\n"
     "    if(NOT WIN32)  # the programs find it beside themselves: their run path is their own folder\n"
     "        set_target_properties(engine gateway recorder PROPERTIES INSTALL_RPATH \"$ORIGIN\")\n"
     "    endif()\n"
     "endif()\n"),
    ("    set(scm_debug_programs launcher engine gateway recorder)\n"
     "    if(ENGINE_FFTW)\n"
     "        list(APPEND scm_debug_programs fft_wisdom)\n"
     "    endif()\n",
     "    set(scm_debug_programs launcher engine gateway recorder)\n"
     "    if(TARGET scmfft)\n"
     "        list(APPEND scm_debug_programs scmfft)\n"
     "    endif()\n"),
])

# ---- CMakePresets.json: the packages' builds take the shared FFT library ---------------------------------------
edit("CMakePresets.json", [
    ("        \"ENGINE_FFTW\": \"ON\",\n"
     "        \"GATEWAY_FFTW\": \"ON\",\n"
     "        \"FFTW3_ROOT\": \"$env{USERPROFILE}/soundcard-deps/install/fftw\",\n",
     "        \"ENGINE_FFTW\": \"ON\",\n"
     "        \"GATEWAY_FFTW\": \"ON\",\n"
     "        \"SCM_FFT_SHARED\": \"ON\",\n"
     "        \"FFTW3_ROOT\": \"$env{USERPROFILE}/soundcard-deps/install/fftw\",\n"),
    ("        \"ENGINE_FFTW\": \"ON\",\n"
     "        \"GATEWAY_FFTW\": \"ON\",\n"
     "        \"FFTW3_ROOT\": \"$env{HOME}/soundcard-deps/install/fftw\",\n",
     "        \"ENGINE_FFTW\": \"ON\",\n"
     "        \"GATEWAY_FFTW\": \"ON\",\n"
     "        \"SCM_FFT_SHARED\": \"ON\",\n"
     "        \"FFTW3_ROOT\": \"$env{HOME}/soundcard-deps/install/fftw\",\n"),
])

# ---- the version resource of a DLL --------------------------------------------------------------------------------
edit("packaging/scm_version.cmake", [
    ("    set(SCM_RC_FILENAME \"${name}.exe\")\n",
     "    get_target_property(type ${target} TYPE)\n"
     "    if(type STREQUAL \"SHARED_LIBRARY\")  # the FFT library (engine/CMakeLists.txt, scmfft)\n"
     "        set(SCM_RC_FILENAME \"${name}.dll\")\n"
     "        set(SCM_RC_FILETYPE VFT_DLL)\n"
     "    else()\n"
     "        set(SCM_RC_FILENAME \"${name}.exe\")\n"
     "        set(SCM_RC_FILETYPE VFT_APP)\n"
     "    endif()\n"),
])
edit("packaging/version.rc.in", [("FILETYPE VFT_APP\n", "FILETYPE @SCM_RC_FILETYPE@\n")])
print("ok")
