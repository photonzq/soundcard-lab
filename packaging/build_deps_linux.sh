#!/bin/sh
# Builds the static libraries that the packaged programs link (notes/framework/framework_plan.md, Sections 38.3 and
# 73), position-independent so that they link into the distribution's PIE programs, into $HOME/soundcard-deps/install:
# zlib and HDF5's C library for the gateway's HDF5 files, FFTW for the engine's and the gateway's transforms, and
# zlib-ng for the gateway's persistence pictures. Needs a C compiler, CMake, Ninja and wget or curl; the sources are
# downloaded into $HOME/soundcard-deps/src and their SHA-256 checked. Only HDF5's C library is built (no high-level,
# C++, Fortran, tools, tests or examples), with zlib's deflate filter; FFTW in double precision only, without threads,
# with its SSE2 and AVX2 code (chosen at run time) on x86-64 and its NEON code with the ARMv8 cycle counter on AArch64
# (packaging/fftw_neon.cmake); zlib-ng with its own interface (zng_ functions), so that it stays apart from zlib.
# SOUNDCARD_DEPS_BUILD sets where the build folders go (default $HOME/soundcard-deps/build).
# packaging/build_package_linux.sh calls this script when a library is missing.
#
#   build_deps_linux.sh [--compiler gcc|clang]
#
# --compiler clang builds the same libraries with LLVM's clang (BUILDING.md, "A build with LLVM") into
# $HOME/soundcard-deps/install-clang, in build folders of their own (default $HOME/soundcard-deps/build-clang), from the
# same downloaded sources; gcc, the default, takes the system's compiler, as before.
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
DEPS="$HOME/soundcard-deps"
SRC="$DEPS/src"
COMPILER=gcc
while [ $# -gt 0 ]; do
    case "$1" in
        --compiler)
            [ $# -ge 2 ] || { echo "build_deps_linux.sh: --compiler needs gcc or clang" >&2; exit 1; }
            COMPILER=$2; shift 2 ;;
        *) echo "build_deps_linux.sh: unknown option $1 (build_deps_linux.sh [--compiler gcc|clang])" >&2; exit 1 ;;
    esac
done
case "$COMPILER" in
    gcc)
        OUT="$DEPS/install"
        BUILD="${SOUNDCARD_DEPS_BUILD:-$DEPS/build}" ;;
    clang)
        if ! command -v clang >/dev/null 2>&1 || ! command -v clang++ >/dev/null 2>&1; then
            echo "build_deps_linux.sh: clang was not found: install LLVM's compilers (Ubuntu and Debian:" \
                 "sudo apt install --no-install-recommends clang lld libclang-rt-18-dev llvm-18;" \
                 "BUILDING.md, 'A build with LLVM')" >&2
            exit 1
        fi
        # CMake takes the compilers from CC and CXX when it configures a build folder for the first time, and each
        # build folder below is made afresh
        export CC=clang CXX=clang++
        OUT="$DEPS/install-clang"
        BUILD="${SOUNDCARD_DEPS_BUILD:-$DEPS/build-clang}" ;;
    *) echo "build_deps_linux.sh: --compiler takes gcc or clang, not $COMPILER" >&2; exit 1 ;;
esac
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
fetch https://www.fftw.org/fftw-3.3.10.tar.gz fftw-3.3.10.tar.gz \
    56c932549852cddcfafdab3820b0200c7742675be92179e59e6215b340e26467
fetch https://github.com/zlib-ng/zlib-ng/archive/refs/tags/2.2.4.tar.gz zlib-ng-2.2.4.tar.gz \
    a73343c3093e5cdc50d9377997c3815b878fd110bf6511c2c7759f2afb90f5a3
[ -d zlib-1.3.1 ] || tar -xzf zlib-1.3.1.tar.gz
[ -d hdf5-1.14.6 ] || tar -xzf hdf5-1.14.6.tar.gz
[ -d fftw-3.3.10 ] || tar -xzf fftw-3.3.10.tar.gz
[ -d zlib-ng-2.2.4 ] || tar -xzf zlib-ng-2.2.4.tar.gz

COMMON="-G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_POSITION_INDEPENDENT_CODE=ON"
# No path of this computer in the libraries, which end up inside the gateway: HDF5's error messages name their source
# files (__FILE__), mapped here to paths relative to the sources and the build folders; its embedded build information
# (install and build folders, flags) is left out below (HDF5_ENABLE_EMBEDDED_LIBINFO=OFF).
export CFLAGS="-ffile-prefix-map=$SRC/= -ffile-prefix-map=$BUILD/="
rm -rf "$BUILD/zlib" "$BUILD/hdf5" "$BUILD/fftw" "$BUILD/zlib-ng"  # fresh build folders, so that the flags apply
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

# FFTW's CMakeLists.txt calls 3.3.10 3.3.9, the version its fftw_version string and its wisdom carry: corrected first
cmake -DFILE="$SRC/fftw-3.3.10/CMakeLists.txt" -P "$HERE/fftw_version.cmake"
# SSE2 and AVX2 on x86-64 (FFTW picks them at run time). On AArch64 FFTW's NEON code for doubles and the ARMv8 virtual
# counter, by which FFTW measures its plans: its configure build has both, its CMake build neither until
# fftw_neon.cmake adds the options (framework_plan.md, Sections 158.7 to 158.10); it is applied here only, and its
# options are off unless passed. No SIMD code for doubles on other processors.
case "$(uname -m)" in
    x86_64|amd64) FFTW_SIMD="-DENABLE_SSE2=ON -DENABLE_AVX2=ON" ;;
    aarch64|arm64)
        cmake -DDIR="$SRC/fftw-3.3.10" -P "$HERE/fftw_neon.cmake"
        FFTW_SIMD="-DENABLE_NEON=ON -DENABLE_ARMV8_CNTVCT=ON" ;;
    *) FFTW_SIMD="" ;;
esac
# It also asks for CMake 3.0, which CMake 4 refuses unless told the policies of 3.5 will do (CMAKE_POLICY_VERSION_MINIMUM;
# older CMake ignores it).
cmake -S fftw-3.3.10 -B "$BUILD/fftw" $COMMON -DCMAKE_INSTALL_PREFIX="$OUT/fftw" -DCMAKE_POLICY_VERSION_MINIMUM=3.5 \
    -DBUILD_SHARED_LIBS=OFF -DBUILD_TESTS=OFF -DENABLE_FLOAT=OFF -DENABLE_THREADS=OFF -DENABLE_OPENMP=OFF $FFTW_SIMD
cmake --build "$BUILD/fftw" --target install

cmake -S zlib-ng-2.2.4 -B "$BUILD/zlib-ng" $COMMON -DCMAKE_INSTALL_PREFIX="$OUT/zlib-ng" \
    -DBUILD_SHARED_LIBS=OFF -DZLIB_COMPAT=OFF -DZLIB_ENABLE_TESTS=OFF -DZLIBNG_ENABLE_TESTS=OFF -DWITH_GTEST=OFF
cmake --build "$BUILD/zlib-ng" --target install
echo "static zlib, HDF5, FFTW and zlib-ng installed in $OUT"
