#!/bin/sh
# Builds the native libraries that the Android build links (notes/framework/framework_plan.md, Sections 159.41 and
# 159.43): HDF5's C library for the gateway's HDF5 files, static, cross-compiled for arm64-v8a and Android 9 (API 28)
# with the NDK's toolchain file, into $HOME/soundcard-deps/install-android. It is the HDF5 1.14.6 that
# build_deps_linux.sh builds, from the same archive with the same checksum and the same options (the C library alone,
# no high-level, C++, Fortran, Java, tools, tests or examples; the deflate filter; no embedded build information; the
# build computer's folders, host and user scrubbed from H5build_settings.c), with one difference that the user chose:
# its deflate filter uses Android's own zlib, the libz.so that every phone has and the NDK lists among the libraries an
# app may link, so that no zlib is built or shipped. HDF5 1.14.6 cross-compiles: it no longer runs a program at build
# time to learn the target's types (H5detect), and its configuration skips its two tests that run code when CMake
# cross-compiles, taking their defaults (Section 159.41). Needs CMake, Ninja, wget or curl, and the NDK in
# ANDROID_NDK_HOME, else the newest under $ANDROID_HOME/ndk (ANDROID_HOME defaults to ~/Android/Sdk). Run once before
# build_android.sh, whose gateway preset finds HDF5 here (HDF5_DIR), and again only to rebuild it.
#
#   packaging/build_deps_android.sh
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
DEPS="$HOME/soundcard-deps"
SRC="$DEPS/src"
OUT="$DEPS/install-android"
BUILD="${SOUNDCARD_DEPS_BUILD_ANDROID:-$DEPS/build-android}"

fail() { printf 'build_deps_android.sh: %s\n' "$1" >&2; exit 1; }
[ $# -eq 0 ] || fail "takes no option (it builds HDF5 for arm64-v8a, Android 9 and later)"
for tool in cmake ninja; do
    command -v "$tool" >/dev/null 2>&1 || fail "$tool was not found: install it (Ubuntu and Debian: sudo apt install -y cmake ninja-build)."
done
sdk=${ANDROID_HOME:-$HOME/Android/Sdk}
ndk=${ANDROID_NDK_HOME:-}
if [ -z "$ndk" ] && [ -d "$sdk/ndk" ]; then
    newest=$(ls -1 "$sdk/ndk" 2>/dev/null | sort -V | tail -n 1)
    [ -n "$newest" ] && ndk=$sdk/ndk/$newest
fi
[ -n "$ndk" ] || fail "no NDK found: set ANDROID_NDK_HOME to the NDK's folder, or install one under $sdk/ndk (sdkmanager \"ndk;30.0.16248370\")."
[ -f "$ndk/build/cmake/android.toolchain.cmake" ] || fail "$ndk holds no build/cmake/android.toolchain.cmake: ANDROID_NDK_HOME should name the NDK's own folder."

mkdir -p "$SRC" "$OUT" "$BUILD"
cd "$SRC"
fetch() {  # url file sha256
    if [ ! -f "$2" ]; then
        if command -v wget >/dev/null 2>&1; then wget -q -O "$2" "$1"; else curl -sSL -o "$2" "$1"; fi
    fi
    echo "$3  $2" | sha256sum -c - || fail "$2 does not have the expected checksum; delete it and run again."
}
fetch https://github.com/HDFGroup/hdf5/releases/download/hdf5_1.14.6/hdf5-1.14.6.tar.gz hdf5-1.14.6.tar.gz \
    e4defbac30f50d64e1556374aa49e574417c9e72c6b1de7a4ff88c4b1bea6e9b
[ -d hdf5-1.14.6 ] || tar -xzf hdf5-1.14.6.tar.gz

# As in build_deps_linux.sh: HDF5's error messages name their source files (__FILE__), mapped to relative paths.
export CFLAGS="-ffile-prefix-map=$SRC/= -ffile-prefix-map=$BUILD/="
rm -rf "$BUILD/hdf5"  # a fresh build folder, so that the flags apply
cmake -S hdf5-1.14.6 -B "$BUILD/hdf5" -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_POSITION_INDEPENDENT_CODE=ON \
    -DCMAKE_TOOLCHAIN_FILE="$ndk/build/cmake/android.toolchain.cmake" -DANDROID_ABI=arm64-v8a \
    -DANDROID_PLATFORM=android-28 -DCMAKE_INSTALL_PREFIX="$OUT/hdf5" \
    -DBUILD_SHARED_LIBS=OFF -DBUILD_STATIC_LIBS=ON -DBUILD_TESTING=OFF -DHDF5_ENABLE_EMBEDDED_LIBINFO=OFF \
    -DHDF5_BUILD_TOOLS=OFF -DHDF5_BUILD_EXAMPLES=OFF -DHDF5_BUILD_HL_LIB=OFF -DHDF5_BUILD_CPP_LIB=OFF \
    -DHDF5_BUILD_FORTRAN=OFF -DHDF5_BUILD_JAVA=OFF -DHDF5_ENABLE_SZIP_SUPPORT=OFF \
    -DHDF5_ENABLE_Z_LIB_SUPPORT=ON -DZLIB_USE_EXTERNAL=OFF
cmake -DFILE="$BUILD/hdf5/src/H5build_settings.c" "-DPREFIXES=$DEPS;$BUILD;$ndk" \
    -P "$HERE/scrub_build_settings.cmake"
cmake --build "$BUILD/hdf5" --target install
echo "static HDF5 for Android (arm64-v8a, API 28, Android's zlib) installed in $OUT/hdf5"
