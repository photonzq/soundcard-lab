#!/bin/sh
# The whole build with LLVM on Linux, from the libraries to a checked package (BUILDING.md, "A build with LLVM"):
#   1. the static libraries (zlib, HDF5, FFTW, zlib-ng) built with clang, when any is missing
#      (build_deps_linux.sh --compiler clang, into ~/soundcard-deps/install-clang);
#   2. the engine and the gateway with clang and lld, and every check that needs no sound card
#      (build.sh --compiler clang --run-checks, into the linux-clang-release build folders);
#   3. the package (build_package_linux.sh --compiler clang, soundcardlab-...-clang.tar.gz in
#      ~/soundcard-package-build/linux-clang);
#   4. the package's check (package_check_linux.py), which starts the program on the shared audio device.
# What was built before is reused: the libraries, the build folders and the downloaded sources stay until removed by
# hand. Each step writes a log; the script stops at the first step that fails, names it and its log, and otherwise ends
# with a summary. Needs clang, clang++ and ld.lld (Ubuntu and Debian: sudo apt install --no-install-recommends clang lld
# libclang-rt-18-dev llvm-18), with what build.sh and build_package_linux.sh need, and python3.
#
#   packaging/build_llvm_linux.sh [--fresh] [--no-package-check] [--logs DIR]
#
# --fresh configures the build folders of steps 2 and 3 afresh (the libraries stay); --no-package-check leaves step 4
# out, for a computer without an audio device or with the program running; --logs sets the logs' folder (default
# ~/soundcard-llvm-logs/<date and time>).
set -u
cd "$(dirname "$0")/.." || exit 1
ROOT=$(pwd -P)
FRESH=""
PKGCHECK=1
LOGS=""
fail() { printf 'build_llvm_linux.sh: %s\n' "$1" >&2; exit 1; }
say() { printf '== %s\n' "$1"; }
while [ $# -gt 0 ]; do
    case "$1" in
        --fresh) FRESH="--fresh"; shift ;;
        --no-package-check) PKGCHECK=0; shift ;;
        --logs) [ $# -ge 2 ] || fail "--logs needs a folder"; LOGS=$2; shift 2 ;;
        -h|--help) sed -n '2,19p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) fail "unknown option $1 (--help lists them)" ;;
    esac
done
[ -n "$LOGS" ] || LOGS="$HOME/soundcard-llvm-logs/$(date +%Y%m%d-%H%M%S)"
mkdir -p "$LOGS" || fail "cannot make the logs' folder $LOGS"

# run NAME LOG COMMAND...: the command's output into LOG, its last lines shown; the script ends on a failure
run() {
    name=$1; log=$2; shift 2
    say "$name (log $log)"
    if "$@" > "$log" 2>&1; then
        tail -n 3 "$log" | sed 's/^/   /'
    else
        tail -n 40 "$log"
        fail "$name failed; the whole output is in $log"
    fi
}

for tool in clang clang++ ld.lld cmake ninja pkg-config python3; do
    command -v "$tool" >/dev/null 2>&1 || fail "$tool was not found: LLVM's tools come with sudo apt install --no-install-recommends clang lld libclang-rt-18-dev llvm-18, the others are in BUILDING.md, 'What an Ubuntu machine needs'."
done
say "LLVM: $(clang --version | head -n 1); linker $(ld.lld --version | head -n 1)"

# ---- 1. the static libraries built with clang ------------------------------------------------------------------------
DEPS="$HOME/soundcard-deps/install-clang"
missing=""
for lib in zlib/libz.a hdf5/libhdf5.a fftw/libfftw3.a zlib-ng/libz-ng.a; do
    dir="${lib%%/*}"; file="${lib#*/}"
    [ -f "$DEPS/$dir/lib/$file" ] || [ -f "$DEPS/$dir/lib64/$file" ] || missing="$missing $dir"
done
if [ -n "$missing" ]; then
    run "1. the static libraries with clang (missing:$missing)" "$LOGS/1-deps.log" \
        sh packaging/build_deps_linux.sh --compiler clang
else
    say "1. the static libraries with clang: all four in $DEPS, reused"
fi

# ---- 2. the engine and the gateway, and the checks that need no sound card -------------------------------------------
run "2. the engine and the gateway with clang, and the checks without a sound card" "$LOGS/2-build.log" \
    sh ./build.sh --compiler clang --run-checks $FRESH
WARNINGS=$(sed -n 's/^compiler warnings in this run: \([0-9]*\).*/\1/p' "$LOGS/2-build.log" | tail -n 1)

# ---- 3. the package --------------------------------------------------------------------------------------------------
run "3. the package with clang" "$LOGS/3-package.log" sh packaging/build_package_linux.sh --compiler clang $FRESH
PKGDIR="$HOME/soundcard-package-build/linux-clang"
ARCHIVE=$(ls -t "$PKGDIR"/soundcardlab-*-clang.tar.gz 2>/dev/null | head -n 1)
[ -n "$ARCHIVE" ] || fail "the package step left no soundcardlab-...-clang.tar.gz in $PKGDIR"
PKG_WARNINGS=$(grep -cE ': warning:' "$LOGS/3-package.log")

# ---- 4. the package's check ------------------------------------------------------------------------------------------
if [ $PKGCHECK = 1 ]; then
    if pgrep -x engine >/dev/null 2>&1; then
        fail "an engine runs on this computer, and the package check needs none running: stop the program, or give --no-package-check"
    fi
    run "4. the package's check" "$LOGS/4-package-check.log" python3 packaging/package_check_linux.py "$ARCHIVE"
    CHECK="passed (log $LOGS/4-package-check.log)"
else
    CHECK="left out (--no-package-check)"
fi

# ---- summary ---------------------------------------------------------------------------------------------------------
if git -C "$ROOT" rev-parse HEAD >/dev/null 2>&1; then
    SOURCE="commit $(git -C "$ROOT" describe --always --dirty --abbrev=8)"
else
    SOURCE="a copy of the sources without git"
fi
say "done"
echo "   sources:   $SOURCE"
echo "   compiler:  $(clang --version | head -n 1), linker ld.lld"
echo "   programs:  $HOME/soundcard-engine-build/linux-clang-release, $HOME/soundcard-gateway-build/linux-clang-release"
echo "   warnings:  ${WARNINGS:-?} in build.sh's build, $PKG_WARNINGS in the package's"
echo "   package:   $ARCHIVE"
echo "              sha256 $(sha256sum "$ARCHIVE" | cut -d' ' -f1)"
echo "   check:     $CHECK"
echo "   logs:      $LOGS"
