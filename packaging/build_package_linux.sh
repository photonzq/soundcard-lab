#!/bin/sh
# Builds the Linux package (notes/framework/framework_plan.md, Section 38) with this one script: the engine, the
# gateway, the recorder and the launcher with the static C++ runtime and static HDF5, FFTW and zlib-ng, then
# soundcardlab-<version>-linux-<processor>.tar.gz in the build folder $HOME/soundcard-package-build/linux. Unpacked
# anywhere, the archive runs with ./soundcardlab.
# When any of the static libraries is missing from $HOME/soundcard-deps/install, it builds them first with
# packaging/build_deps_linux.sh, which downloads their source releases and checks their SHA-256 (a network connection is
# needed then). When the build folder was set up from another copy of the sources, which CMake refuses, it is
# configured afresh (cmake --fresh). Needs a C and C++ compiler, CMake 3.25 or newer, Ninja, pkg-config, ALSA's headers
# (libasound2-dev or alsa-lib-devel) and wget or curl. The package runs on distributions whose glibc is at least as new
# as the build machine's.
set -eu
cd "$(dirname "$0")/.."
OUT="$HOME/soundcard-deps/install"
for lib in zlib/libz.a hdf5/libhdf5.a fftw/libfftw3.a zlib-ng/libz-ng.a; do
    dir="${lib%%/*}"
    file="${lib#*/}"
    if [ ! -f "$OUT/$dir/lib/$file" ] && [ ! -f "$OUT/$dir/lib64/$file" ]; then
        echo "$OUT/$dir: $file is missing: building the static libraries first"
        sh packaging/build_deps_linux.sh
        break
    fi
done
BUILD="$HOME/soundcard-package-build/linux"
FRESH=""
if [ -f "$BUILD/CMakeCache.txt" ]; then
    CACHED="$(sed -n 's/^CMAKE_HOME_DIRECTORY:INTERNAL=//p' "$BUILD/CMakeCache.txt")"
    HERE="$(pwd -P)"
    if [ "$CACHED" != "$HERE" ]; then
        echo "the build folder was set up from $CACHED: configuring it afresh from $HERE"
        FRESH="--fresh"
    fi
fi
cmake --preset package-linux $FRESH
cmake --build --preset package-linux
cmake --build --preset package-linux --target package
