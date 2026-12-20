#!/bin/sh
# Builds crash_abort_probe.cpp with the repository's crash_report.cpp (g++, release options) in a folder given as the
# second argument, runs it once per way of ending, and prints for each whether the crash report's "crash: " line
# appeared and how the program ended. Run on Linux:
#   sh crash_abort_probe.sh <repository root> <out folder>
set -u
R=$1
O=$2
mkdir -p "$O"
g++ -O2 -std=c++17 -I "$R/engine/src" "$(dirname "$0")/crash_abort_probe.cpp" "$R/engine/src/crash_report.cpp" \
    -pthread -o "$O/crash_abort_probe" > "$O/build.txt" 2>&1 || { cat "$O/build.txt"; exit 1; }
ulimit -c 0  # no core files from the runs
for how in segv abort noexcept thread purecall invalid; do
    "$O/crash_abort_probe" "$how" 2> "$O/$how.err.txt"
    code=$?
    if grep -q "^crash: " "$O/$how.err.txt"; then r="reported"; else r="NOT reported"; fi
    printf '%-9s %-13s exit %3d  %s\n' "$how" "$r" "$code" "$(grep -m1 '^crash: ' "$O/$how.err.txt")"
done
