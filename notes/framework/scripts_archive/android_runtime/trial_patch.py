"""The trial of plan Section 178.9 applied to an export of the sources (not a repository): on Android the FFT layer as
the shared library libscmfft.so (case B of 178.7) and a C++ runtime of the app's own, trimmed (case D): the Android
presets with ANDROID_STL c++_shared and the engine's with SCM_FFT_SHARED; engine/CMakeLists.txt without its refusal of
SCM_FFT_SHARED on Android; gateway/CMakeLists.txt importing the engine's libscmfft.so (SCM_FFT_LIBRARY), since
Android builds the engine and the gateway as two CMake projects; build_android.sh giving the gateway that path;
build_apk.sh linking the bridge to the shared runtime, packing libscmfft.so and running trim_cxx_runtime.sh, which the
caller copies into android/. Each replacement must match exactly once.

In the mode hidden-static the runtime stays linked into each library (c++_static) and is hidden there instead
(--exclude-libs of libc++_static.a, libc++abi.a and libunwind.a, given to the CMake builds through LDFLAGS by the
caller and to the bridge here), so that the linker may drop what nothing calls; no runtime of the app's own is made.

In the mode hidden-only the runtime is hidden in the same way and nothing else changes: no libscmfft.so.

    python3 trial_patch.py <the export's root> [hidden-static | hidden-only]
"""
import json
import pathlib
import sys

ROOT = pathlib.Path(sys.argv[1])
MODE = sys.argv[2] if len(sys.argv) > 2 else ""
HIDDEN = MODE in ("hidden-static", "hidden-only")
EXCLUDE = "-Wl,--exclude-libs,libc++_static.a -Wl,--exclude-libs,libc++abi.a -Wl,--exclude-libs,libunwind.a"


def edit(rel, reps):
    p = ROOT / rel
    s = p.read_text(encoding="utf-8")
    for a, b in reps:
        if s.count(a) != 1:
            raise SystemExit(f"{rel}: {s.count(a)} matches for {a[:70]!r}")
        s = s.replace(a, b)
    p.write_text(s, encoding="utf-8")


def preset(rel, extra):
    p = ROOT / rel
    d = json.loads(p.read_text(encoding="utf-8"))
    hit = [c for c in d["configurePresets"] if c["name"] == "android-arm64-release"]
    if len(hit) != 1:
        raise SystemExit(f"{rel}: no single android-arm64-release preset")
    hit[0]["cacheVariables"].update(extra)
    p.write_text(json.dumps(d, indent=2) + "\n", encoding="utf-8")


if MODE == "hidden-only":
    pass  # nothing of case B
elif HIDDEN:
    preset("engine/CMakePresets.json", {"SCM_FFT_SHARED": "ON"})
else:
    preset("engine/CMakePresets.json", {"ANDROID_STL": "c++_shared", "SCM_FFT_SHARED": "ON"})
    preset("gateway/CMakePresets.json", {"ANDROID_STL": "c++_shared"})

if MODE != "hidden-only":
    edit("engine/CMakeLists.txt", [
        ("    if(ANDROID)  # the Android build keeps the layer linked in (Section 178.4)\n"
         "        message(FATAL_ERROR \"SCM_FFT_SHARED: the Android build links the FFT layer into its programs; configure \"\n"
         "                            \"without it\")\n"
         "    endif()\n", ""),
    ])

if MODE != "hidden-only":
    edit("gateway/CMakeLists.txt", [
        ("if(SCM_FFT_SHARED AND NOT TARGET scmfft)\n",
         "# the trial of plan 178.9: the engine's libscmfft.so imported from the engine's own build folder\n"
         "if(SCM_FFT_LIBRARY AND NOT TARGET scmfft)\n"
         "    add_library(scmfft SHARED IMPORTED)\n"
         "    set_target_properties(scmfft PROPERTIES IMPORTED_LOCATION \"${SCM_FFT_LIBRARY}\"\n"
         "                          INTERFACE_INCLUDE_DIRECTORIES \"${ENGINE_SRC}\" INTERFACE_COMPILE_DEFINITIONS SCM_FFT_SHARED)\n"
         "    set(scm_fft_imported ON)\n"
         "endif()\n"
         "if(SCM_FFT_SHARED AND NOT TARGET scmfft)\n"),
        ("    if(NOT scm_ENGINE_fft STREQUAL scm_GATEWAY_fft)\n",
         "    if(NOT scm_fft_imported AND NOT scm_ENGINE_fft STREQUAL scm_GATEWAY_fft)\n"),
    ])

if MODE != "hidden-only":
    edit("build_android.sh", [
        ("    (cd \"$root/$project\" && cmake --preset \"$preset\" -B \"$dir\" $fresh_arg) ||",
         "    extra=\"\"  # the trial of plan 178.9: the gateway imports the engine's libscmfft.so\n"
         "    [ \"$project\" = gateway ] && extra=\"-DSCM_FFT_LIBRARY=$(build_dir engine)/libscmfft.so\"\n"
         "    (cd \"$root/$project\" && cmake --preset \"$preset\" -B \"$dir\" $fresh_arg $extra) ||"),
    ])

if MODE == "hidden-only":
    edit("android/build_apk.sh", [
        ("\"$clang\" -std=c++17 -O2 -fPIC -shared -Wall -Wextra -static-libstdc++ -Wl,--no-undefined \\\n",
         "\"$clang\" -std=c++17 -O2 -fPIC -shared -Wall -Wextra -static-libstdc++ " + EXCLUDE + " -Wl,--no-undefined \\\n"),
    ])
elif HIDDEN:
    edit("android/build_apk.sh", [
        ("\"$clang\" -std=c++17 -O2 -fPIC -shared -Wall -Wextra -static-libstdc++ -Wl,--no-undefined \\\n",
         "\"$clang\" -std=c++17 -O2 -fPIC -shared -Wall -Wextra -static-libstdc++ " + EXCLUDE + " -Wl,--no-undefined \\\n"),
        ("cp \"$engine_build/libengine.so\" \"$gateway_build/libgateway.so\" \"$gateway_build/librecorder.so\" \\\n",
         "cp \"$engine_build/libengine.so\" \"$engine_build/libscmfft.so\" \"$gateway_build/libgateway.so\" \"$gateway_build/librecorder.so\" \\\n"),
    ])
else:
    edit("android/build_apk.sh", [
        ("\"$clang\" -std=c++17 -O2 -fPIC -shared -Wall -Wextra -static-libstdc++ -Wl,--no-undefined \\\n",
         "\"$clang\" -std=c++17 -O2 -fPIC -shared -Wall -Wextra -Wl,--no-undefined \\\n"),
        ("cp \"$engine_build/libengine.so\" \"$gateway_build/libgateway.so\" \"$gateway_build/librecorder.so\" \\\n"
         "    \"$work/stage/lib/arm64-v8a/\"\n",
         "cp \"$engine_build/libengine.so\" \"$engine_build/libscmfft.so\" \"$gateway_build/libgateway.so\" \\\n"
         "    \"$gateway_build/librecorder.so\" \"$work/stage/lib/arm64-v8a/\"\n"
         "echo \"== the app's own C++ runtime, trimmed (the trial of plan 178.9)\"\n"
         "sh \"$here/trim_cxx_runtime.sh\" \"$clang\" \"$ndk\" \"$work/stage/lib/arm64-v8a\" \"$min_sdk\" ||\n"
         "    fail \"the trimmed C++ runtime could not be made or leaves a symbol undefined\"\n"),
    ])
if HIDDEN:
    # the runtime's names hidden in every library and program the two CMake builds link (Android only)
    HIDE = ("if(ANDROID)  # the third case of plan 178.9: the static C++ runtime hidden, so that unused parts go\n"
            "    add_link_options(LINKER:--exclude-libs,libc++_static.a LINKER:--exclude-libs,libc++abi.a\n"
            "                     LINKER:--exclude-libs,libunwind.a)\n"
            "endif()\n")
    edit("engine/CMakeLists.txt", [("find_package(Threads REQUIRED)\n", HIDE + "find_package(Threads REQUIRED)\n")])
    edit("gateway/CMakeLists.txt", [("set(ENGINE_SRC ", HIDE + "set(ENGINE_SRC ")])
print("patched")
