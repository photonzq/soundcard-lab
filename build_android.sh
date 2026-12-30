#!/bin/sh
# Builds the engine, the gateway and the recorder for Android phones (arm64-v8a, Android 9 and later) with the NDK: the
# first step of the Android port (notes/framework/framework_plan.md, Sections 159.9 and 159.10). Each program comes out
# twice: as a program for runs from adb's shell, and as a shared library (libengine.so, libgateway.so, librecorder.so)
# that the app's services load. The FFT layer is a shared library of its own, libscmfft.so, which the engine's build
# makes and the gateway's imports, and the C++ runtime is the shared one, libc++_shared.so (Section 178.10), so that a
# program run from adb's shell needs libscmfft.so and the NDK's own libc++_shared.so beside it (LD_LIBRARY_PATH).
# android/build_apk.sh packs the libraries into the app's APK, with the runtime trimmed to what they use, and its
# --build runs this script first, so that one command builds both (Section 159.45).
#
#   ./build_android.sh [--checks] [--fresh] [--build-root DIR]
#
# It configures and builds engine/ and gateway/ with their preset android-arm64-release, into
# DIR/soundcard-engine-build/android-arm64-release and DIR/soundcard-gateway-build/android-arm64-release (DIR is $HOME
# unless --build-root names another folder, so that two builds on one computer need not share their folders), lists
# the libraries each program and library needs from the phone, which should all be the system's own, and writes the
# source stamp of the tree it built (packaging/android_source_stamp.sh) beside them, which build_apk.sh checks.
# --checks also builds the engine's diagnostics and the gateway's check programs that build for Android, to be run on
# a phone over adb. --fresh configures both folders afresh; a folder is also configured afresh by itself when its
# project's CMakePresets.json is newer than its cache, so that an option taken out of a preset does not linger.
#
# The NDK is the one in ANDROID_NDK_HOME, else the newest under $ANDROID_HOME/ndk (ANDROID_HOME defaults to
# ~/Android/Sdk). A shell started by ssh for one command does not read ~/.bashrc, so the script looks there itself.
# FFTW and zlib-ng stay out (PFFFT for its lengths and pocketfft for the others, framework_plan.md, Section 159.34).
# HDF5 is in, the static HDF5 that packaging/build_deps_android.sh builds into ~/soundcard-deps/install-android with
# Android's own zlib (Sections 159.41 and 159.43); run that script once first. The mDNS announcement goes through the
# app, which registers the gateway's request with Android's responder (Section 159.37).

set -u

checks=0
fresh=0
build_root=$HOME
root=$(cd "$(dirname "$0")" && pwd)
preset=android-arm64-release

fail() { printf 'build_android.sh: %s\n' "$1" >&2; exit 1; }
step() { printf '== %s\n' "$1"; }

while [ $# -gt 0 ]; do
    case "$1" in
        --checks) checks=1; shift ;;
        --fresh) fresh=1; shift ;;
        --build-root)
            [ $# -ge 2 ] && [ -n "$2" ] || fail "--build-root needs a folder"
            build_root=$2; shift 2 ;;
        -h|--help) sed -n '2,/^$/p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) fail "unknown option $1 (--help lists them)" ;;
    esac
done
mkdir -p "$build_root" || fail "the build root $build_root cannot be made"
build_root=$(cd "$build_root" && pwd)

for tool in cmake ninja sha256sum; do
    command -v "$tool" >/dev/null 2>&1 || fail "$tool was not found: install it (Ubuntu and Debian: sudo apt install -y cmake ninja-build coreutils)."
done

# ---- the NDK --------------------------------------------------------------------------------------------------------
sdk=${ANDROID_HOME:-$HOME/Android/Sdk}
ndk=${ANDROID_NDK_HOME:-}
if [ -z "$ndk" ] && [ -d "$sdk/ndk" ]; then
    newest=$(ls -1 "$sdk/ndk" 2>/dev/null | sort -V | tail -n 1)
    [ -n "$newest" ] && ndk=$sdk/ndk/$newest
fi
[ -n "$ndk" ] || fail "no NDK found: set ANDROID_NDK_HOME to the NDK's folder, or install one under $sdk/ndk (sdkmanager \"ndk;30.0.16248370\")."
[ -f "$ndk/build/cmake/android.toolchain.cmake" ] || fail "$ndk holds no build/cmake/android.toolchain.cmake: ANDROID_NDK_HOME should name the NDK's own folder (for example $sdk/ndk/30.0.16248370)."
ANDROID_NDK_HOME=$ndk; export ANDROID_NDK_HOME  # the presets' toolchain file is found through it
readelf=$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-readelf
ndk_version=$(sed -n 's/^Pkg.Revision *= *//p' "$ndk/source.properties" 2>/dev/null | head -n 1)
echo "   NDK ${ndk_version:-of unknown version} in $ndk"

# ---- configure and build --------------------------------------------------------------------------------------------
build_dir() { printf '%s/soundcard-%s-build/%s' "$build_root" "$1" "$preset"; }
warnings=0
log_file=$(mktemp) || fail "mktemp failed: no temporary folder to write the build's output to"
rc_file=$(mktemp) || fail "mktemp failed"
trap 'rm -f "$log_file" "$rc_file"' EXIT

build() {  # project, targets...
    project=$1; shift
    dir=$(build_dir "$project")
    step "$project ($preset): configure in $dir"
    fresh_arg=""
    [ "$fresh" = 1 ] && fresh_arg=--fresh
    # A preset newer than the folder's cache may have dropped an option, whose old value the cache would keep.
    if [ -z "$fresh_arg" ] && [ -f "$dir/CMakeCache.txt" ] && [ "$root/$project/CMakePresets.json" -nt "$dir/CMakeCache.txt" ]; then
        echo "   $project/CMakePresets.json is newer than the folder's cache: configured afresh"
        fresh_arg=--fresh
    fi
    extra=""  # the gateway imports the engine's FFT library, built first (gateway/CMakeLists.txt, SCM_FFT_LIBRARY)
    [ "$project" = gateway ] && extra="-DSCM_FFT_LIBRARY=$(build_dir engine)/libscmfft.so"
    # shellcheck disable=SC2086  # fresh_arg and extra are one word or none on purpose
    (cd "$root/$project" && cmake --preset "$preset" -B "$dir" $fresh_arg $extra) || fail "configuring $project failed; the lines above say why."
    for t in "$@"; do
        step "$project ($preset): build $t"
        target_arg=""; [ "$t" = all ] || target_arg="--target $t"
        # shellcheck disable=SC2086  # target_arg is two words or none on purpose
        { cmake --build "$dir" $target_arg; echo $? > "$rc_file"; } 2>&1 | tee "$log_file"
        n=$(grep -cE ': warning:' "$log_file"); warnings=$((warnings + n))
        [ "$(cat "$rc_file")" = 0 ] || fail "building $project ($t) failed; the lines above say why."
    done
}

# HDF5 for Android (packaging/build_deps_android.sh), which the gateway's preset finds through HDF5_DIR
hdf5_package=$HOME/soundcard-deps/install-android/hdf5/cmake/hdf5-config.cmake
[ -f "$hdf5_package" ] || fail "HDF5 for Android is not built ($hdf5_package is missing): run packaging/build_deps_android.sh once, then this script again."
stamp=$(sh "$root/packaging/android_source_stamp.sh" "$root") || fail "the source stamp could not be made"
for project in engine gateway; do rm -f "$(build_dir "$project")/source-stamp.txt"; done  # none while a build is half done
if [ $checks = 1 ]; then
    build engine all diagnostics
    build gateway all gateway_checks
else
    build engine all
    build gateway all
fi
for project in engine gateway; do printf '%s\n' "$stamp" > "$(build_dir "$project")/source-stamp.txt"; done

# ---- what each output needs from the phone ----------------------------------------------------------------------------
# Every library named should be one of the NDK's stable system libraries (libc, libm, libdl, liblog, libandroid,
# libaaudio, libz and the like), which every phone from Android 9 on has, or one of the two that the APK carries:
# libscmfft.so, the FFT layer, and libc++_shared.so, the C++ runtime (Section 178.10).
step "the libraries each output needs"
for f in "$(build_dir engine)/engine" "$(build_dir engine)/libengine.so" "$(build_dir engine)/libscmfft.so" \
         "$(build_dir gateway)/gateway" "$(build_dir gateway)/libgateway.so" "$(build_dir gateway)/recorder" \
         "$(build_dir gateway)/librecorder.so"; do
    [ -f "$f" ] || fail "$f was not built."
    needed=$("$readelf" -d "$f" 2>/dev/null | sed -n 's/.*(NEEDED).*\[\(.*\)\]/\1/p' | paste -sd' ' -)
    printf '   %-16s %9s bytes  needs %s\n' "$(basename "$f")" "$(wc -c < "$f" | tr -d ' ')" "$needed"
done
printf 'compiler warnings in this run: %s%s\n' "$warnings" "$( [ "$fresh" = 1 ] || printf ' (in what this run compiled; --fresh compiles and counts everything)')"
echo "source stamp $stamp"
echo "done: $(build_dir engine), $(build_dir gateway)"
