#!/bin/sh
# The cross-spectrum accumulation's checks on the Linux test computer (framework_plan.md, Section 182). An export of the
# engine (with gateway/third_party, whose yyjson the engine builds, and packaging, whose scm_version.cmake its
# CMakeLists.txt includes) at a commit of the bare repository; the changed
# files are laid over it apart (send_overlay.py, LF); then built with GCC (preset linux-release) and with the NDK for
# Android (preset android-arm64-release) in build folders of their own under the work folder, at low priority.
#   prepare <work> <commit>   the work folder made afresh, the export unpacked in <work>/src
#   linux <work>              simd_checks, dsp_checks and command_checks built with GCC and run, simd_checks also with
#                             --time; the build's warnings counted
#   android <work>            simd_checks built for arm64-v8a (ANDROID_NDK_HOME as below, the NDK the Android builds
#                             use); its warnings counted, and the instructions of xspec_neon counted from a disassembly
# Logs go into the work folder. Nothing outside it is written.
set -eu
mode=$1
work=$2
case $mode in
prepare)
    commit=$3
    rm -rf "$work"
    mkdir -p "$work/src"
    git --git-dir="$HOME/scm-linux.git" -c core.autocrlf=false -c core.eol=lf archive "$commit" engine \
        gateway/third_party packaging | tar -x -C "$work/src"
    echo "exported $commit into $work/src"
    ;;
linux)
    cd "$work/src/engine"
    nice -n 15 cmake --preset linux-release -B "$work/build-linux" > "$work/linux-configure.log" 2>&1
    nice -n 15 cmake --build "$work/build-linux" --target simd_checks dsp_checks command_checks \
        > "$work/linux-build.log" 2>&1
    echo "GCC: $(gcc --version | head -1); warnings in the build: $(grep -c 'warning:' "$work/linux-build.log" || true)"
    cd "$work/build-linux"
    ./simd_checks > "$work/linux-simd.log" 2>&1
    grep -E "cross-spectrum accumulation:|SIMD checks passed" "$work/linux-simd.log"
    ./simd_checks --time > "$work/linux-simd-time.log" 2>&1
    grep "cross-spectrum accumulation, N" "$work/linux-simd-time.log"
    ./dsp_checks > "$work/linux-dsp.log" 2>&1
    tail -n 2 "$work/linux-dsp.log"
    ./command_checks > "$work/linux-command.log" 2>&1
    tail -n 2 "$work/linux-command.log"
    ;;
android)
    export ANDROID_NDK_HOME="$HOME/Android/Sdk/ndk/30.0.16248370"
    cd "$work/src/engine"
    nice -n 15 cmake --preset android-arm64-release -B "$work/build-android" > "$work/android-configure.log" 2>&1
    nice -n 15 cmake --build "$work/build-android" --target simd_checks > "$work/android-build.log" 2>&1
    echo "NDK clang: $("$ANDROID_NDK_HOME/toolchains/llvm/prebuilt/linux-x86_64/bin/clang" --version | head -1)"
    echo "warnings in the build: $(grep -c 'warning:' "$work/android-build.log" || true)"
    bin="$work/build-android/simd_checks"
    ls -l "$bin"
    # xspec_neon's instructions, by mnemonic: ld2/st2 (the split loads and stores), fmul/fadd/fsub, and fmla/fmls,
    # which must be absent (separate multiplies and adds, vector_kernels.h)
    "$ANDROID_NDK_HOME/toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-objdump" -d --no-show-raw-insn -C "$bin" \
        > "$work/android-simd.dis"
    awk '/^[0-9a-f]+ <.*xspec_neon.*>:$/ {f = 1; next} /^[0-9a-f]+ <.*>:$/ {f = 0} f && NF >= 2 {c[$2]++}
         END {for (k in c) if (k ~ /^(ld2|st2|fmul|fadd|fsub|fmla|fmls|fmadd|fmsub|fnmsub)$/) print "  " k, c[k]}' \
        "$work/android-simd.dis" | sort
    ;;
*)
    echo "usage: linux_checks_run.sh prepare|linux|android <work> [<commit>]" >&2
    exit 2
    ;;
esac
