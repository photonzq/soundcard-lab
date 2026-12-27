#!/bin/sh
# The NDK smoke test of the Android port (plan Section 159.9), run on the development machine from this folder:
# compiles aaudio_smoke.cpp for arm64-v8a and API 28 once with the NDK's clang directly and once through CMake and
# Ninja with the NDK's toolchain file, lists the libraries the result needs, and prints the versions of the tools that
# build the APK (Section 159.10). Removes its build output at the end. Uses ANDROID_HOME and ANDROID_NDK_HOME, or the
# folders of the setup (~/Android/Sdk, NDK r30) when they are not set, as in a non-interactive shell.
set -eu
: "${ANDROID_HOME:=$HOME/Android/Sdk}"
: "${ANDROID_NDK_HOME:=$ANDROID_HOME/ndk/30.0.16248370}"
BIN="$ANDROID_NDK_HOME/toolchains/llvm/prebuilt/linux-x86_64/bin"
BT="$ANDROID_HOME/build-tools/36.0.0"
echo "== clang: $("$BIN/clang" --version | head -1)"
"$BIN/aarch64-linux-android28-clang++" -O2 -o aaudio_smoke_direct aaudio_smoke.cpp -laaudio
echo "== direct: $(file -b aaudio_smoke_direct | cut -c1-140)"
cmake -S . -B build -G Ninja -DCMAKE_TOOLCHAIN_FILE="$ANDROID_NDK_HOME/build/cmake/android.toolchain.cmake" \
      -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-28 -DCMAKE_BUILD_TYPE=Release > cmake.log 2>&1
cmake --build build >> cmake.log 2>&1
echo "== cmake and ninja: $(file -b build/aaudio_smoke | cut -c1-140)"
echo "== libraries needed: $("$BIN/llvm-readelf" -d build/aaudio_smoke | sed -n 's/.*Shared library: \[\(.*\)\]/\1/p' | tr '\n' ' ')"
echo "== javac: $(javac -version 2>&1)"
echo "== d8: $("$BT/d8" --version 2>&1 | head -1)"
echo "== aapt2: $("$BT/aapt2" version 2>&1 | head -1)"
echo "== apksigner: $("$BT/apksigner" --version 2>&1 | head -1)"
echo "== zipalign: $([ -x "$BT/zipalign" ] && echo present || echo missing)"
echo "== android.jar: $([ -f "$ANDROID_HOME/platforms/android-36/android.jar" ] && echo present || echo missing)"
rm -rf build aaudio_smoke_direct cmake.log
