#!/bin/bash
# Before-and-after timing of the cost fixes of framework_plan.md, Section 137, and the full checks, on the Linux test
# computer. The before tree (main before the fixes) and the after tree (the branch with them) are each built with
# ../opt_triage/nuc_build.sh; cost_bench_engine.cpp and cost_bench_gateway.cpp are compiled against each tree's
# libraries as ../opt_triage/opt_bench.sh does and run alternately, before, after, before, after, so that a drift of
# the machine shows between rounds rather than between trees; then build.sh --run-checks runs on the after tree with a
# scratch HOME. The trees are <base>/before and <base>/after (exported with core.eol=lf), the tools (the two
# benchmarks and nuc_build.sh) in <base>/tools; the outputs go to <base>/bench, and <base>/status says where it
# stands. Run with no engine or gateway running. Argument: <base>.
set -uo pipefail
base=$1
deps=${SOUNDCARD_DEPS:-$HOME/soundcard-deps/install}
tools=$base/tools
log=$base/bench
mkdir -p "$log" "$base/home"
echo "start $(date -Is)" > "$base/status"
for t in before after; do
    nice -n 10 bash "$tools/nuc_build.sh" "$base/$t" "$base/build-$t" > "$log/build-$t.log" 2>&1
    echo "built $t exit $? $(date -Is)" >> "$base/status"
done
for t in before after; do
    src=$base/$t
    b=$base/build-$t
    g++ -O3 -DNDEBUG -std=c++20 -DSCM_FFTW -I"$src/engine/src" -o "$log/bench_engine_$t" \
        "$tools/cost_bench_engine.cpp" "$b/engine/libengine_core.a" "$b/engine/libengine_yyjson.a" \
        "$deps/fftw/lib/libfftw3.a" -lm -lpthread >> "$log/compile.log" 2>&1
    e=$?
    g++ -O3 -DNDEBUG -std=c++20 -DSCM_FFTW -DSCM_ZLIBNG -DZLIBNG_NATIVE_API -I"$src/gateway/src" -I"$src/engine/src" \
        -isystem "$src/gateway/third_party/yyjson" -isystem "$src/gateway/third_party/civetweb/include" \
        -o "$log/bench_gateway_$t" "$tools/cost_bench_gateway.cpp" "$b/gateway/libgateway_lib.a" \
        "$b/gateway/libcivetweb.a" "$b/gateway/libyyjson.a" "$deps/fftw/lib/libfftw3.a" \
        "$deps/zlib-ng/lib/libz-ng.a" "$deps/hdf5/lib/libhdf5.a" "$deps/zlib/lib/libz.a" -lm -ldl -lpthread \
        >> "$log/compile.log" 2>&1
    echo "compiled $t exit $e $? $(date -Is)" >> "$base/status"
done
for round in 1 2; do
    for t in before after; do
        "$log/bench_engine_$t" > "$log/engine_${t}_$round.txt" 2>&1
        "$log/bench_gateway_$t" > "$log/gateway_${t}_$round.txt" 2>&1
        echo "round $round $t $(date -Is)" >> "$base/status"
    done
done
cd "$base/after" || exit 1
HOME="$base/home" SOUNDCARD_DEPS="$deps" nice -n 10 ./build.sh --run-checks > "$log/checks.log" 2>&1
echo "build.sh exit $? $(date -Is)" >> "$base/status"
