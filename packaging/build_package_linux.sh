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
#
#   build_package_linux.sh [--compiler gcc|clang] [--fresh] [--debug-files] [--no-minify]
#
# --compiler clang builds it with LLVM's clang and lld (BUILDING.md, "A build with LLVM"): the libraries built with
# clang in $HOME/soundcard-deps/install-clang (build_deps_linux.sh --compiler clang), the preset package-linux-clang
# and its build folder $HOME/soundcard-package-build/linux-clang; the archive's name ends in -clang. gcc, the default,
# builds as above. --fresh configures the build folder afresh. --debug-files also writes the programs' debug
# information beside the package, in an archive named as the package's with -debug added (CMake's option
# SCM_DEBUG_FILES, off by default; BUILDING.md, "A package to redistribute"). The pages' scripts are minified in the
# package by esbuild (CMake's option SCM_MINIFY_JS, on by default), which packaging/minify_web.cmake downloads once into
# $HOME/soundcard-deps/esbuild and checks against its SHA-512 (a network connection is needed then); --no-minify packs
# them as they are.
set -eu
cd "$(dirname "$0")/.."
COMPILER=gcc
FRESH=""
DEBUG_FILES=OFF
MINIFY=ON
while [ $# -gt 0 ]; do
    case "$1" in
        --compiler)
            [ $# -ge 2 ] || { echo "build_package_linux.sh: --compiler needs gcc or clang" >&2; exit 1; }
            COMPILER=$2; shift 2 ;;
        --fresh) FRESH="--fresh"; shift ;;
        --debug-files) DEBUG_FILES=ON; shift ;;
        --no-minify) MINIFY=OFF; shift ;;
        *) echo "build_package_linux.sh: unknown option $1 ([--compiler gcc|clang] [--fresh] [--debug-files]" \
                "[--no-minify])" >&2
           exit 1 ;;
    esac
done
case "$COMPILER" in
    gcc) OUT="$HOME/soundcard-deps/install"; PRESET=package-linux; BUILD="$HOME/soundcard-package-build/linux" ;;
    clang)
        for tool in clang clang++ ld.lld; do
            if ! command -v "$tool" >/dev/null 2>&1; then
                echo "build_package_linux.sh: $tool was not found: install LLVM's compilers and linker (Ubuntu and" \
                     "Debian: sudo apt install --no-install-recommends clang lld libclang-rt-18-dev llvm-18;" \
                     "BUILDING.md, 'A build with LLVM')" >&2
                exit 1
            fi
        done
        OUT="$HOME/soundcard-deps/install-clang"; PRESET=package-linux-clang
        BUILD="$HOME/soundcard-package-build/linux-clang" ;;
    *) echo "build_package_linux.sh: --compiler takes gcc or clang, not $COMPILER" >&2; exit 1 ;;
esac
for lib in zlib/libz.a hdf5/libhdf5.a fftw/libfftw3.a zlib-ng/libz-ng.a; do
    dir="${lib%%/*}"
    file="${lib#*/}"
    if [ ! -f "$OUT/$dir/lib/$file" ] && [ ! -f "$OUT/$dir/lib64/$file" ]; then
        echo "$OUT/$dir: $file is missing: building the static libraries first"
        sh packaging/build_deps_linux.sh --compiler "$COMPILER"
        break
    fi
done
if [ -z "$FRESH" ] && [ -f "$BUILD/CMakeCache.txt" ]; then
    CACHED="$(sed -n 's/^CMAKE_HOME_DIRECTORY:INTERNAL=//p' "$BUILD/CMakeCache.txt")"
    HERE="$(pwd -P)"
    if [ "$CACHED" != "$HERE" ]; then
        echo "the build folder was set up from $CACHED: configuring it afresh from $HERE"
        FRESH="--fresh"
    fi
fi
cmake --preset "$PRESET" $FRESH -DSCM_DEBUG_FILES=$DEBUG_FILES -DSCM_MINIFY_JS=$MINIFY \
    "-DSCM_ESBUILD_CACHE=$HOME/soundcard-deps/esbuild"
cmake --build --preset "$PRESET"
cmake --build --preset "$PRESET" --target package
if [ "$DEBUG_FILES" = ON ]; then
    cmake --build --preset "$PRESET" --target debug_files
fi
