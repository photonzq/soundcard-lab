#!/bin/sh
# Builds the engine, the gateway and the recorder for Android phones (arm64-v8a, Android 9 and later) with the NDK: the
# first step of the Android port (notes/framework/framework_plan.md, Sections 159.9 and 159.10). Each program comes out
# twice: as a program for runs from adb's shell, and as a shared library (libengine.so, libgateway.so, librecorder.so)
# that the app's services load. The app and its APK come with the port's fourth step.
#
#   ./build_android.sh [--checks] [--fresh]
#
# It configures and builds engine/ and gateway/ with their preset android-arm64-release, into
# ~/soundcard-engine-build/android-arm64-release and ~/soundcard-gateway-build/android-arm64-release, and lists the
# libraries each program and library needs from the phone, which should all be the system's own. --checks also builds
# the engine's diagnostics and the gateway's check programs that build for Android, to be run on a phone over adb.
# --fresh configures both folders afresh.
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
root=$(cd "$(dirname "$0")" && pwd)
preset=android-arm64-release

fail() { printf 'build_android.sh: %s\n' "$1" >&2; exit 1; }
step() { printf '== %s\n' "$1"; }

while [ $# -gt 0 ]; do
    case "$1" in
        --checks) checks=1; shift ;;
        --fresh) fresh=1; shift ;;
        -h|--help) sed -n '2,17p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) fail "unknown option $1 (--help lists them)" ;;
    esac
done

for tool in cmake ninja; do
    command -v "$tool" >/dev/null 2>&1 || fail "$tool was not found: install it (Ubuntu and Debian: sudo apt install -y cmake ninja-build)."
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
build_dir() { printf '%s/soundcard-%s-build/%s' "$HOME" "$1" "$preset"; }
warnings=0
log_file=$(mktemp) || fail "mktemp failed: no temporary folder to write the build's output to"
rc_file=$(mktemp) || fail "mktemp failed"
trap 'rm -f "$log_file" "$rc_file"' EXIT

build() {  # project, targets...
    project=$1; shift
    step "$project ($preset): configure"
    fresh_arg=""; [ "$fresh" = 1 ] && fresh_arg=--fresh
    # shellcheck disable=SC2086  # fresh_arg is one word or none on purpose
    (cd "$root/$project" && cmake --preset "$preset" $fresh_arg) || fail "configuring $project failed; the lines above say why."
    for t in "$@"; do
        step "$project ($preset): build $t"
        target_arg=""; [ "$t" = all ] || target_arg="--target $t"
        # shellcheck disable=SC2086  # target_arg is two words or none on purpose
        { (cd "$root/$project" && cmake --build --preset "$preset" $target_arg); echo $? > "$rc_file"; } 2>&1 | tee "$log_file"
        n=$(grep -cE ': warning:' "$log_file"); warnings=$((warnings + n))
        [ "$(cat "$rc_file")" = 0 ] || fail "building $project ($t) failed; the lines above say why."
    done
}

# HDF5 for Android (packaging/build_deps_android.sh), which the gateway's preset finds through HDF5_DIR
hdf5_package=$HOME/soundcard-deps/install-android/hdf5/cmake/hdf5-config.cmake
[ -f "$hdf5_package" ] || fail "HDF5 for Android is not built ($hdf5_package is missing): run packaging/build_deps_android.sh once, then this script again."
if [ $checks = 1 ]; then
    build engine all diagnostics
    build gateway all gateway_checks
else
    build engine all
    build gateway all
fi

# ---- what each output needs from the phone ----------------------------------------------------------------------------
# Every library named should be one of the NDK's stable system libraries (libc, libm, libdl, liblog, libandroid,
# libaaudio and the like), which every phone from Android 9 on has; the C++ library is linked in (c++_static).
step "the libraries each output needs"
for f in "$(build_dir engine)/engine" "$(build_dir engine)/libengine.so" "$(build_dir gateway)/gateway" \
         "$(build_dir gateway)/libgateway.so" "$(build_dir gateway)/recorder" "$(build_dir gateway)/librecorder.so"; do
    [ -f "$f" ] || fail "$f was not built."
    needed=$("$readelf" -d "$f" 2>/dev/null | sed -n 's/.*(NEEDED).*\[\(.*\)\]/\1/p' | paste -sd' ' -)
    printf '   %-16s %9s bytes  needs %s\n' "$(basename "$f")" "$(wc -c < "$f" | tr -d ' ')" "$needed"
done
printf 'compiler warnings in this run: %s%s\n' "$warnings" "$( [ "$fresh" = 1 ] || printf ' (in what this run compiled; --fresh compiles and counts everything)')"
echo "done: $(build_dir engine), $(build_dir gateway)"
