#!/bin/sh
# Builds the static zlib and HDF5 C libraries that the packaged gateway links (notes/framework/framework_plan.md,
# Section 38.3), position-independent so that they link into the distribution's PIE programs, into
# $HOME/soundcard-deps/install. Needs a C compiler, CMake, Ninja and wget or curl; the sources are downloaded into
# $HOME/soundcard-deps/src and their SHA-256 checked. Only HDF5's C library is built (no high-level, C++, Fortran,
# tools, tests or examples), with zlib's deflate filter. SOUNDCARD_DEPS_BUILD sets where the build folders go
# (default $HOME/soundcard-deps/build).
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
DEPS="$HOME/soundcard-deps"
SRC="$DEPS/src"
OUT="$DEPS/install"
BUILD="${SOUNDCARD_DEPS_BUILD:-$DEPS/build}"
mkdir -p "$SRC" "$OUT" "$BUILD"
cd "$SRC"

fetch() {  # url file sha256
    if [ ! -f "$2" ]; then
        if command -v wget >/dev/null 2>&1; then wget -q -O "$2" "$1"; else curl -sSL -o "$2" "$1"; fi
    fi
    echo "$3  $2" | sha256sum -c -
}
fetch https://github.com/madler/zlib/releases/download/v1.3.1/zlib-1.3.1.tar.gz zlib-1.3.1.tar.gz \
    9a93b2b7dfdac77ceba5a558a580e74667dd6fede4585b91eefb60f03b72df23
fetch https://github.com/HDFGroup/hdf5/releases/download/hdf5_1.14.6/hdf5-1.14.6.tar.gz hdf5-1.14.6.tar.gz \
    e4defbac30f50d64e1556374aa49e574417c9e72c6b1de7a4ff88c4b1bea6e9b
[ -d zlib-1.3.1 ] || tar -xzf zlib-1.3.1.tar.gz
[ -d hdf5-1.14.6 ] || tar -xzf hdf5-1.14.6.tar.gz

COMMON="-G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_POSITION_INDEPENDENT_CODE=ON"
# No path of this computer in the libraries, which end up inside the gateway: HDF5's error messages name their source
# files (__FILE__), mapped here to paths relative to the sources and the build folders; its embedded build information
# (install and build folders, flags) is left out below (HDF5_ENABLE_EMBEDDED_LIBINFO=OFF).
export CFLAGS="-ffile-prefix-map=$SRC/= -ffile-prefix-map=$BUILD/="
rm -rf "$BUILD/zlib" "$BUILD/hdf5"  # fresh build folders, so that the flags apply to every file
cmake -S zlib-1.3.1 -B "$BUILD/zlib" $COMMON -DCMAKE_INSTALL_PREFIX="$OUT/zlib"
cmake --build "$BUILD/zlib" --target install
# zlib installs a shared and a static library; HDF5 and the gateway take the static one
rm -f "$OUT"/zlib/lib/libz.so*

cmake -S hdf5-1.14.6 -B "$BUILD/hdf5" $COMMON -DCMAKE_INSTALL_PREFIX="$OUT/hdf5" \
    -DBUILD_SHARED_LIBS=OFF -DBUILD_STATIC_LIBS=ON -DBUILD_TESTING=OFF -DHDF5_ENABLE_EMBEDDED_LIBINFO=OFF \
    -DHDF5_BUILD_TOOLS=OFF -DHDF5_BUILD_EXAMPLES=OFF -DHDF5_BUILD_HL_LIB=OFF -DHDF5_BUILD_CPP_LIB=OFF \
    -DHDF5_BUILD_FORTRAN=OFF -DHDF5_BUILD_JAVA=OFF -DHDF5_ENABLE_SZIP_SUPPORT=OFF \
    -DHDF5_ENABLE_Z_LIB_SUPPORT=ON -DZLIB_USE_EXTERNAL=OFF -DZLIB_ROOT="$OUT/zlib" \
    -DZLIB_LIBRARY="$OUT/zlib/lib/libz.a" -DZLIB_INCLUDE_DIR="$OUT/zlib/include"
# HDF5 compiles its build settings (folders, flags, host) into the library: those of this computer are removed
cmake -DFILE="$BUILD/hdf5/src/H5build_settings.c" "-DPREFIXES=$DEPS;$BUILD" \
    -P "$HERE/scrub_build_settings.cmake"
cmake --build "$BUILD/hdf5" --target install
echo "static zlib and HDF5 installed in $OUT"
