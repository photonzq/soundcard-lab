#!/bin/sh
# Builds engine_simd_bench.cpp with the engine's release flags and with the flags that let the compiler vectorise
# more, runs each build, and reports which of persistence.cpp's loops the compiler vectorised with each.
#   sh engine_simd_bench.sh ENGINE_SOURCE_FOLDER OUT_FOLDER [WIDTH HEIGHT]
set -u
eng=$1; out=$2; shift 2
here=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$out"
cxx=${CXX:-g++}
for v in "release:-O3" "noerrno:-O3 -fno-math-errno" "v3:-O3 -fno-math-errno -march=x86-64-v3"; do
    name=${v%%:*}; flags=${v#*:}
    $cxx -std=c++17 $flags -o "$out/bench-$name" "$here/engine_simd_bench.cpp" || exit 1
    echo "== $name ($flags)"
    "$out/bench-$name" "$@"
    $cxx -std=c++17 $flags -I"$eng/src" -c "$eng/src/persistence.cpp" -o /dev/null -fopt-info-vec-optimized 2>&1 \
        | grep -E "persistence.cpp:(22[0-9]|23[0-3])" | sed 's/^/   vectorised: /'
done
