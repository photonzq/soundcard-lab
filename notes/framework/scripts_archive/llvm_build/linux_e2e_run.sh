#!/bin/sh
# The LLVM build's first end-to-end run on the Linux test computer, and the GCC path beside it, from an exported tree
# in <work>/src (main with the changes of this work laid over it):
#   1. packaging/build_llvm_linux.sh with the real home folder, as it is meant to be used: the static libraries with
#      clang (built, as none were there), build.sh --compiler clang --run-checks, the clang package and its check;
#   2. the GCC path the change must leave as it was: build.sh --run-checks with HOME pointed at a scratch folder (its
#      own build folders, the libraries from the real ~/soundcard-deps/install), then build_package_linux.sh with the
#      real home folder and package_check_linux.py on its archive.
# Each step's output goes to <logs>; <logs>/status says how far it got.
#
#   linux_e2e_run.sh <work folder> <logs folder>      absolute paths
set -u
W=$1; L=$2
mkdir -p "$L/gcc"
cd "$W/src" || exit 1
echo "clang e2e started $(date +%T)" > "$L/status"
if sh packaging/build_llvm_linux.sh --logs "$L/clang" > "$L/clang.log" 2>&1; then
    echo "clang e2e ok $(date +%T)" >> "$L/status"
else
    echo "clang e2e FAILED $(date +%T)" >> "$L/status"
fi
REAL_HOME=$HOME
mkdir -p "$W/home"
if HOME="$W/home" nice -n 10 ./build.sh --run-checks --deps "$REAL_HOME/soundcard-deps/install" \
        > "$L/gcc/build.log" 2>&1; then
    echo "gcc build and checks ok $(date +%T)" >> "$L/status"
else
    echo "gcc build and checks FAILED $(date +%T)" >> "$L/status"
fi
if nice -n 10 sh packaging/build_package_linux.sh > "$L/gcc/package.log" 2>&1; then
    A=$(ls -t "$HOME"/soundcard-package-build/linux/soundcardlab-*-linux-x86_64.tar.gz | head -n 1)
    echo "gcc package ok: $A $(date +%T)" >> "$L/status"
    if python3 packaging/package_check_linux.py "$A" > "$L/gcc/package_check.log" 2>&1; then
        echo "gcc package check ok $(date +%T)" >> "$L/status"
    else
        echo "gcc package check FAILED $(date +%T)" >> "$L/status"
    fi
else
    echo "gcc package FAILED $(date +%T)" >> "$L/status"
fi
echo "done $(date +%T)" >> "$L/status"
