#!/bin/sh
# Builds crash_kinds with the repository's crash report as the Linux release is built (g++ -O3, no -g), strips a copy as
# the package does, runs every crash kind with crash_kinds_run.py, and names the stripped copy's program frames of the
# thread case from the unstripped build with addr2line (interfaces.md, Section 38.1). Run on the Linux machine in an
# empty folder. Arguments: the repository root.
set -e
ROOT="$1"
HERE="$(dirname "$0")"
g++ -std=c++20 -O3 -DNDEBUG -pthread -I"$ROOT/engine/src" "$HERE/crash_kinds.cpp" "$ROOT/engine/src/crash_report.cpp" -o crash_kinds
cp crash_kinds crash_kinds_stripped
strip crash_kinds_stripped
python3 "$HERE/crash_kinds_run.py" ./crash_kinds_stripped || true
offsets=$(./crash_kinds_stripped thread 2>&1 | grep -o "crash_kinds_stripped(+0x[0-9a-f]*" | sed "s/.*(+//" | tr "\n" " ") || true
echo "offsets: $offsets"
addr2line -f -C -e crash_kinds $offsets | paste - -
