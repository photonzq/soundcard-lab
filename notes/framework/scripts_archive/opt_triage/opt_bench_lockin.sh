#!/bin/bash
# Builds opt_bench_lockin.cpp against the before tree (an export of main) and the after tree (the same with the lock-in's
# statistics in blocks, C18), each tree's engine library as nuc_build.sh made it, and runs the two alternately, before,
# after, before, after. The trees live in <base>, ~/scm-work/opt/c18 on the Linux computer's SSD by default (or
# $SCM_OPT_BASE); the outputs go to <log dir> (default /tmp/scm-c18-bench). Run on the Linux computer only, with no
# engine, gateway or build running. Usage: opt_bench_lockin.sh [log dir]
set -euo pipefail
base=${SCM_OPT_BASE:-$HOME/scm-work/opt/c18}
deps=${SOUNDCARD_DEPS:-$HOME/soundcard-deps/install}
log=${1:-/tmp/scm-c18-bench}
mkdir -p "$log"
for t in before after; do
    g++ -O3 -DNDEBUG -std=c++20 -DSCM_FFTW -I"$base/$t/src/engine/src" -o "$log/bench_lockin_$t" \
        "$base/tools/opt_bench_lockin.cpp" "$base/$t/build/engine/libengine_core.a" \
        "$base/$t/build/engine/libengine_yyjson.a" "$deps/fftw/lib/libfftw3.a" -lm -lpthread
done
echo "built the benchmark"
for round in 1 2; do
    for t in before after; do
        "$log/bench_lockin_$t" > "$log/lockin_${t}_$round.txt" 2>&1
        echo "round $round $t done"
    done
done
echo "benchmark done"
