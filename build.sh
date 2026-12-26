#!/bin/sh
# Builds the engine, the gateway and the recorder on Linux, in the preset build folders that start.sh starts from; the
# Linux counterpart of build.ps1 (BUILDING.md, "A development build" and "Notes for a build server"). By default only
# the programs themselves are built, with the release preset; the checks, a development aid, are built and run only on
# request (--checks, --run-checks).
#
#   ./build.sh [--compiler gcc|clang] [--preset linux-release] [--hdf5 auto|static|shared|off] [--fftw auto|on|off]
#              [--zlib-ng auto|on|off] [--mkl off|on] [--mkl-dir DIR] [--deps DIR] [--checks] [--run-checks] [--fresh]
#
# It configures and builds engine/ and gateway/ with their CMake presets, into ~/soundcard-engine-build/<preset> and
# ~/soundcard-gateway-build/<preset>, checks that the programs start, and writes build-info.txt into each build folder:
# the commit, the tools' versions, the options, the libraries' versions and the programs' SHA-256.
#
# HDF5 exports (gateway/README.md, "HDF5 exports"):
#   auto    static HDF5 and zlib from --deps when they are there (packaging/build_deps_linux.sh builds them), else the
#           HDF5 CMake finds (the distribution's libhdf5-dev), else none
#   static  static HDF5 and zlib from --deps
#   shared  the HDF5 CMake finds
#   off     no HDF5 exports (raw, WAV, RF64 and CSV remain)
# A build folder configured with another HDF5 linkage is configured afresh, as the README asks.
#
# FFTW, for the double-precision transforms of the engine and the gateway (engine/src/fft.h), and zlib-ng, for the
# persistence pictures (interfaces.md, Section 24.5): auto (the default) links the static library of --deps when it is
# there (packaging/build_deps_linux.sh builds both), on requires it, off leaves it out (pocketfft; the zero-run coding
# alone).
#
# oneMKL instead of FFTW (BUILDING.md, "oneMKL instead of FFTW"): --mkl on links oneMKL's single dynamic library mkl_rt
# from --mkl-dir (default mkl/ in --deps, where conda's mkl-devel is installed) and copies the libraries it loads beside
# the programs, where they find them. FFTW is then left out. off (the default) leaves oneMKL out.
#
# --deps defaults to $SOUNDCARD_DEPS, else ~/soundcard-deps/install. --run-checks runs the checks that need no sound
# card (BUILDING.md): the engine's diagnostics, every gateway check program and, where Node.js is found, the page
# checks; the script exits with 1 if any failed.
#
# --compiler clang builds with LLVM's clang and lld (BUILDING.md, "A build with LLVM"): the preset then defaults to
# linux-clang-release, whose build folders lie beside those of linux-release, and --deps to $SOUNDCARD_DEPS_CLANG, else
# ~/soundcard-deps/install-clang (packaging/build_deps_linux.sh --compiler clang builds it); gcc, the default, keeps
# the system's compiler and the folders above.

set -u

toolchain=gcc
preset=""
hdf5=auto
fftw=auto
zng=auto
mkl=off
mkl_dir=""
deps=""
checks=0
run_checks=0
fresh=0
root=$(cd "$(dirname "$0")" && pwd)

fail() { printf 'build.sh: %s\n' "$1" >&2; exit 1; }
step() { printf '== %s\n' "$1"; }

while [ $# -gt 0 ]; do
    case "$1" in
        --compiler) [ $# -ge 2 ] || fail "--compiler needs gcc or clang"; toolchain=$2; shift 2 ;;
        --preset) [ $# -ge 2 ] || fail "--preset needs a name"; preset=$2; shift 2 ;;
        --hdf5) [ $# -ge 2 ] || fail "--hdf5 needs auto, static, shared or off"; hdf5=$2; shift 2 ;;
        --fftw) [ $# -ge 2 ] || fail "--fftw needs auto, on or off"; fftw=$2; shift 2 ;;
        --zlib-ng) [ $# -ge 2 ] || fail "--zlib-ng needs auto, on or off"; zng=$2; shift 2 ;;
        --mkl) [ $# -ge 2 ] || fail "--mkl needs off or on"; mkl=$2; shift 2 ;;
        --mkl-dir) [ $# -ge 2 ] || fail "--mkl-dir needs a folder"; mkl_dir=$2; shift 2 ;;
        --deps) [ $# -ge 2 ] || fail "--deps needs a folder"; deps=$2; shift 2 ;;
        --checks) checks=1; shift ;;
        --run-checks) checks=1; run_checks=1; shift ;;
        --fresh) fresh=1; shift ;;
        -h|--help) sed -n '2,38p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) fail "unknown option $1 (--help lists them)" ;;
    esac
done
case "$toolchain" in
    gcc)
        [ -n "$preset" ] || preset=linux-release
        [ -n "$deps" ] || deps=${SOUNDCARD_DEPS:-$HOME/soundcard-deps/install} ;;
    clang)
        [ -n "$preset" ] || preset=linux-clang-release
        [ -n "$deps" ] || deps=${SOUNDCARD_DEPS_CLANG:-$HOME/soundcard-deps/install-clang}
        for tool in clang clang++ ld.lld; do
            command -v "$tool" >/dev/null 2>&1 || fail "$tool was not found: install LLVM's compilers and linker (Ubuntu and Debian: sudo apt install --no-install-recommends clang lld libclang-rt-18-dev llvm-18; BUILDING.md, 'A build with LLVM')."
        done ;;
    *) fail "--compiler takes gcc or clang, not $toolchain" ;;
esac
case "$hdf5" in auto|static|shared|off) ;; *) fail "--hdf5 takes auto, static, shared or off, not $hdf5" ;; esac
case "$fftw" in auto|on|off) ;; *) fail "--fftw takes auto, on or off, not $fftw" ;; esac
case "$zng" in auto|on|off) ;; *) fail "--zlib-ng takes auto, on or off, not $zng" ;; esac
case "$mkl" in off|on) ;; *) fail "--mkl takes off or on, not $mkl" ;; esac

for tool in cmake ninja git; do
    command -v "$tool" >/dev/null 2>&1 || fail "$tool was not found: install it (Ubuntu and Debian: sudo apt install -y build-essential cmake ninja-build git; BUILDING.md, 'A fresh Linux machine')."
done
[ "$toolchain" = clang ] || command -v c++ >/dev/null 2>&1 || command -v g++ >/dev/null 2>&1 || fail "no C++ compiler was found: install build-essential (or gcc-c++)."
command -v pkg-config >/dev/null 2>&1 || fail "pkg-config was not found: install it (Ubuntu and Debian: sudo apt install -y pkg-config)."
pkg-config --exists alsa || fail "the ALSA development files were not found (pkg-config alsa): install libasound2-dev (Fedora alsa-lib-devel, Arch alsa-lib, openSUSE alsa-devel); BUILDING.md, 'What an Ubuntu machine needs'."

# ---- HDF5 -----------------------------------------------------------------------------------------------------------
have_deps=0
[ -d "$deps/hdf5" ] && [ -d "$deps/zlib" ] && have_deps=1
mode=$hdf5
if [ "$mode" = auto ]; then
    if [ $have_deps = 1 ]; then mode=static; else mode=default; fi
fi
[ "$mode" = static ] && [ $have_deps = 0 ] && fail "--hdf5 static needs static HDF5 and zlib in $deps (hdf5/ and zlib/): run packaging/build_deps_linux.sh once, or give --deps."
case "$mode" in
    static) gw_opts="-DGATEWAY_HDF5=ON -DGATEWAY_HDF5_STATIC=ON -DGATEWAY_ZLIB_STATIC=ON -DHDF5_ROOT=$deps/hdf5 -DZLIB_ROOT=$deps/zlib" ;;
    shared|default) gw_opts="-DGATEWAY_HDF5=ON -DGATEWAY_HDF5_STATIC=OFF" ;;
    off) gw_opts="-DGATEWAY_HDF5=OFF" ;;
esac

# ---- FFTW and zlib-ng -----------------------------------------------------------------------------------------------
[ -n "$mkl_dir" ] || mkl_dir=$deps/mkl
if [ "$mkl" = on ]; then
    [ "$fftw" = on ] && fail "--mkl on and --fftw on: the double-precision transform is one or the other; --mkl on leaves FFTW out."
    fftw=off
    [ -f "$mkl_dir/include/mkl_dfti.h" ] || fail "--mkl on needs oneMKL's development files in $mkl_dir: install conda's mkl-devel there (BUILDING.md, 'oneMKL instead of FFTW'), or give --mkl-dir."
fi
if [ "$fftw" = auto ]; then if [ -d "$deps/fftw" ]; then fftw=on; else fftw=off; fi; fi
[ "$fftw" = on ] && [ ! -d "$deps/fftw" ] && fail "--fftw on needs the static FFTW in $deps/fftw: run packaging/build_deps_linux.sh once, or give --deps."
if [ "$zng" = auto ]; then if [ -d "$deps/zlib-ng" ]; then zng=on; else zng=off; fi; fi
[ "$zng" = on ] && [ ! -d "$deps/zlib-ng" ] && fail "--zlib-ng on needs the static zlib-ng in $deps/zlib-ng: run packaging/build_deps_linux.sh once, or give --deps."
if [ "$fftw" = on ]; then
    eng_opts="-DENGINE_FFTW=ON -DFFTW3_ROOT=$deps/fftw"
    gw_opts="$gw_opts -DGATEWAY_FFTW=ON -DFFTW3_ROOT=$deps/fftw"
else
    eng_opts="-DENGINE_FFTW=OFF"
    gw_opts="$gw_opts -DGATEWAY_FFTW=OFF"
fi
if [ "$zng" = on ]; then gw_opts="$gw_opts -DGATEWAY_ZLIBNG=ON -Dzlib-ng_ROOT=$deps/zlib-ng"; else gw_opts="$gw_opts -DGATEWAY_ZLIBNG=OFF"; fi
if [ "$mkl" = on ]; then
    eng_opts="$eng_opts -DENGINE_MKL=ON -DMKL_ROOT=$mkl_dir"
    gw_opts="$gw_opts -DGATEWAY_MKL=ON -DMKL_ROOT=$mkl_dir"
else
    eng_opts="$eng_opts -DENGINE_MKL=OFF"
    gw_opts="$gw_opts -DGATEWAY_MKL=OFF"
fi

build_dir() { printf '%s/soundcard-%s-build/%s' "$HOME" "$1" "$preset"; }
cache_value() {  # the value of a cache entry, or nothing
    [ -f "$1/CMakeCache.txt" ] || return 0
    grep -E "^$2(:[A-Z]+)?=" "$1/CMakeCache.txt" | head -n 1 | cut -d= -f2-
}

# ---- configure and build --------------------------------------------------------------------------------------------
build() {  # project, options, targets...
    project=$1; opts=$2; shift 2
    dir=$(build_dir "$project")
    fresh_now=$fresh
    if [ "$project" = gateway ] && [ -f "$dir/CMakeCache.txt" ]; then
        # another HDF5 linkage than the folder's: CMake must search for HDF5 and zlib again (gateway/README.md)
        was_static=0; [ "$(cache_value "$dir" GATEWAY_HDF5_STATIC)" = ON ] && was_static=1
        was_on=1; [ "$(cache_value "$dir" GATEWAY_HDF5)" = OFF ] && was_on=0
        want_static=0; [ "$mode" = static ] && want_static=1
        want_on=1; [ "$mode" = off ] && want_on=0
        if [ $was_static != $want_static ] || [ $was_on != $want_on ]; then
            echo "   HDF5 linkage changes: configuring afresh"; fresh_now=1
        fi
    fi
    step "$project ($preset): configure"
    fresh_arg=""; [ "$fresh_now" = 1 ] && fresh_arg=--fresh
    # shellcheck disable=SC2086  # the options are words on purpose
    (cd "$root/$project" && cmake --preset "$preset" $opts $fresh_arg) || fail "configuring $project failed; the lines above say why."
    for t in "$@"; do
        step "$project ($preset): build $t"
        target_arg=""; [ "$t" = all ] || target_arg="--target $t"
        # the output passes through as it comes and is kept, so that the compiler's warnings can be counted
        # ("file:12:3: warning:"); the exit code travels in a file, since a pipe keeps only the last command's
        # shellcheck disable=SC2086  # target_arg is two words or none on purpose
        { (cd "$root/$project" && cmake --build --preset "$preset" $target_arg); echo $? > "$rc_file"; } 2>&1 | tee "$log_file"
        n=$(grep -cE ': warning( C[0-9]+)?:' "$log_file"); warnings=$((warnings + n))
        [ "$(cat "$rc_file")" = 0 ] || fail "building $project ($t) failed; the lines above say why."
    done
}

warnings=0
log_file=$(mktemp) || fail "mktemp failed: no temporary folder to write the build's output to"
rc_file=$(mktemp) || fail "mktemp failed"
trap 'rm -f "$log_file" "$rc_file"' EXIT

if [ $checks = 1 ]; then
    build engine "$eng_opts" all diagnostics
    build gateway "$gw_opts" all gateway_checks
else
    build engine "$eng_opts" all
    build gateway "$gw_opts" all
fi

# ---- the programs start ---------------------------------------------------------------------------------------------
engine_exe=$(build_dir engine)/engine
gateway_exe=$(build_dir gateway)/gateway
recorder_exe=$(build_dir gateway)/recorder
step "the programs start"
# fft_wisdom, built with FFTW only, measures FFTW's plans for the engine and the gateway (plan Section 98)
wisdom_exe=""
[ "$fftw" = on ] && wisdom_exe=$(build_dir engine)/fft_wisdom
for exe in "$engine_exe" "$gateway_exe" $wisdom_exe; do
    [ -x "$exe" ] || fail "$exe was not built."
    "$exe" --help >/dev/null 2>&1
    code=$?
    [ $code -ge 126 ] && fail "$exe cannot start (exit $code): ldd $exe names a library the system lacks."
    echo "   $(basename "$exe"): starts"
done

# ---- build-info.txt: what was built, from what, with what -------------------------------------------------------------
commit=$(git -C "$root" rev-parse HEAD 2>/dev/null || echo unknown)
dirty=""; [ -n "$(git -C "$root" status --porcelain --untracked-files=no 2>/dev/null)" ] && dirty=" (with uncommitted changes)"
compiler=$(cache_value "$(build_dir engine)" CMAKE_CXX_COMPILER)
for project in engine gateway; do
    dir=$(build_dir "$project")
    {
        echo "built_utc: $(date -u +%Y-%m-%dT%H:%M:%SZ)"
        echo "commit: $commit$dirty"
        echo "preset: $preset"
        echo "cmake: $(cmake --version | head -n 1)"
        echo "ninja: $(ninja --version)"
        echo "compiler: $("$compiler" --version 2>/dev/null | head -n 1)"
        echo "c++ flags (release): $(cache_value "$dir" CMAKE_CXX_FLAGS_RELEASE)"
        echo "compiler warnings in this run: $warnings$( [ "$fresh" = 1 ] || printf ' (in what this run compiled; --fresh compiles and counts everything)')"
        # FFTW's version as its package records it (FFTW3ConfigVersion.cmake)
        fv=""; fd=$(cache_value "$dir" FFTW3_DIR)
        [ "$fftw" = on ] && [ -n "$fd" ] && [ -f "$fd/FFTW3ConfigVersion.cmake" ] && \
            fv=$(sed -n 's/^set *(PACKAGE_VERSION "\([^"]*\)").*/\1/p' "$fd/FFTW3ConfigVersion.cmake" | head -n 1)
        # oneMKL's version as its header records it (mkl_version.h)
        mv=""; mh="$mkl_dir/include/mkl_version.h"
        [ "$mkl" = on ] && [ -f "$mh" ] && mv=$(for k in __INTEL_MKL__ __INTEL_MKL_MINOR__ __INTEL_MKL_UPDATE__; do
            sed -n "s/^#define $k  *\([0-9]*\).*/\1/p" "$mh" | head -n 1; done | paste -sd. -)
        if [ "$fftw" = on ]; then echo "fft: FFTW, static$( [ -n "$fv" ] && printf ', version %s' "$fv")"
        elif [ "$mkl" = on ]; then echo "fft: oneMKL, dynamic (mkl_rt, its libraries beside the programs)$( [ -n "$mv" ] && printf ', version %s' "$mv")"
        else echo "fft: pocketfft"; fi
        if [ "$project" = gateway ]; then
            # the versions as the libraries record them: HDF5 in hdf5-config-version.cmake, zlib in zlib.h
            hv=""; hd=$(cache_value "$dir" HDF5_DIR)
            [ "$mode" != off ] && [ -n "$hd" ] && [ -f "$hd/hdf5-config-version.cmake" ] && \
                hv=$(sed -n 's/^set(PACKAGE_VERSION "\([^"]*\)").*/\1/p' "$hd/hdf5-config-version.cmake" | head -n 1)
            echo "hdf5: $mode$( [ -n "$hv" ] && printf ', version %s' "$hv")"
            zv=""; zi=$(cache_value "$dir" ZLIB_INCLUDE_DIR)
            [ -n "$zi" ] && [ -f "$zi/zlib.h" ] && zv=$(sed -n 's/^#define ZLIB_VERSION "\([^"]*\)".*/\1/p' "$zi/zlib.h" | head -n 1)
            [ "$mode" = static ] && echo "zlib: static$( [ -n "$zv" ] && printf ', version %s' "$zv")"
            nv=""; [ "$zng" = on ] && [ -f "$deps/zlib-ng/include/zlib-ng.h" ] && \
                nv=$(sed -n 's/^#define ZLIBNG_VERSION "\([^"]*\)".*/\1/p' "$deps/zlib-ng/include/zlib-ng.h" | head -n 1)
            if [ "$zng" = on ]; then echo "zlib-ng: static$( [ -n "$nv" ] && printf ', version %s' "$nv")"; else echo "zlib-ng: off"; fi
            for p in "$gateway_exe" "$recorder_exe"; do echo "sha256 $(basename "$p"): $(sha256sum "$p" | cut -d' ' -f1)"; done
        else
            echo "sha256 engine: $(sha256sum "$engine_exe" | cut -d' ' -f1)"
        fi
    } > "$dir/build-info.txt"
done
echo "   build-info.txt written into both build folders"

# ---- the checks that need no sound card -----------------------------------------------------------------------------
if [ $run_checks = 1 ]; then
    failed=""
    run_check() {  # program, name
        out=$("$1" 2>&1); code=$?
        summary=$(printf '%s\n' "$out" | grep -E 'checks|passed|failed' | tail -n 1)
        if [ $code = 0 ]; then printf '   %-28s ok  %s\n' "$2" "$summary"; else printf '   %-28s FAIL %s\n' "$2" "$summary"; failed="$failed $2"; fi
    }
    step "engine diagnostics"
    for n in core_checks command_checks dsp_checks fft_checks meters_checks pass_checks zoom_checks mod_checks asio_core_checks platform_checks input_controls_checks; do
        exe=$(build_dir engine)/$n
        if [ -x "$exe" ]; then run_check "$exe" "$n"; else echo "   $n was not built"; failed="$failed $n"; fi
    done
    step "gateway check programs"
    GATEWAY_SOURCE_DIR=$root/gateway; export GATEWAY_SOURCE_DIR
    for exe in "$(build_dir gateway)"/*_check; do
        [ -x "$exe" ] && run_check "$exe" "$(basename "$exe")"
    done
    if command -v node >/dev/null 2>&1; then
        step "page checks"
        for js in "$root"/frontend/checks/*_check.js; do
            name=$(basename "$js" .js)
            out=$(node "$js" 2>&1); code=$?
            if [ $code != 0 ] || printf '%s\n' "$out" | grep -qE '^[[:space:]]*FAIL'; then
                printf '   %-28s FAIL\n' "$name"; failed="$failed $name"
            else
                printf '   %-28s ok\n' "$name"
            fi
        done
    else
        echo "   page checks skipped: Node.js (node) was not found on the PATH"
    fi
    [ -n "$failed" ] && fail "check programs failed:$failed"
    echo "all checks passed"
fi
printf 'compiler warnings in this run: %s%s\n' "$warnings" "$( [ "$fresh" = 1 ] || printf ' (in what this run compiled; --fresh compiles and counts everything)')"
echo "done: $engine_exe, $gateway_exe"
