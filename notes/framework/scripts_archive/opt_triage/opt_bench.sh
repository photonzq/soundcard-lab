#!/bin/bash
# Builds opt_bench_engine.cpp and opt_bench_gateway.cpp against the before tree (an export of main) and the after tree
# (the same plus the fixes): each tree's headers and the libraries its build folder made with nuc_build.sh. Then runs
# them alternately, before, after, before, after, so that a drift of the machine shows as a difference between rounds
# rather than between trees. The trees live in <base>, ~/scm-work/opt on the computer's SSD by default (or $SCM_OPT_BASE;
# the USB stick, given up as the development drive, made the builds stall), and the outputs go to <log dir> (default
# <base>/bench). Run on the Linux computer only, with no engine or gateway running. Usage: opt_bench.sh [log dir]
set -euo pipefail
base=${SCM_OPT_BASE:-$HOME/scm-work/opt}
deps=${SOUNDCARD_DEPS:-$HOME/soundcard-deps/install}
tools=$base/tools
log=${1:-$base/bench}
mkdir -p "$log"
for t in before after; do
    src=$base/$t/src
    b=$base/$t/build
    g++ -O3 -DNDEBUG -std=c++20 -DSCM_FFTW -I"$src/engine/src" -o "$log/bench_engine_$t" "$tools/opt_bench_engine.cpp" \
        "$b/engine/libengine_core.a" "$b/engine/libengine_yyjson.a" "$deps/fftw/lib/libfftw3.a" -lm -lpthread
    g++ -O3 -DNDEBUG -std=c++20 -DSCM_FFTW -DSCM_ZLIBNG -DZLIBNG_NATIVE_API -I"$src/gateway/src" -I"$src/engine/src" \
        -isystem "$src/gateway/third_party/yyjson" -isystem "$src/gateway/third_party/civetweb/include" \
        -o "$log/bench_gateway_$t" "$tools/opt_bench_gateway.cpp" "$b/gateway/libgateway_lib.a" "$b/gateway/libcivetweb.a" \
        "$b/gateway/libyyjson.a" "$deps/fftw/lib/libfftw3.a" "$deps/zlib-ng/lib/libz-ng.a" "$deps/hdf5/lib/libhdf5.a" \
        "$deps/zlib/lib/libz.a" -lm -ldl -lpthread
done
echo "built the benchmarks"
for round in 1 2; do
    for t in before after; do
        "$log/bench_engine_$t" > "$log/engine_${t}_$round.txt" 2>&1
        "$log/bench_gateway_$t" > "$log/gateway_${t}_$round.txt" 2>&1
        echo "round $round $t done"
    done
done
echo "benchmarks done"
