#!/bin/bash
# Plan Section 104 on the Linux computer's SSD: builds the before tree (an export of main) and the after tree (with
# C1/C2, C4 and C7/C8), runs every engine diagnostic program and every gateway check program but engine_link_check and
# recorder_check (which make the engine's shared directory, so they could meet another session's engine) on the after
# tree, then the before-and-after benchmarks, alternately before, after, before, after. A status file in <base> says
# where it stands. With "bench" as the second argument only the benchmarks are built again and run, on the trees built
# before (for a run on a quiet machine).
# Usage: c104_nuc_run.sh [base] [bench]   (default ~/scm-work/opt/c104: before/src, after/src, tools/)
B=${1:-$HOME/scm-work/opt/c104}
mode=${2:-all}
T=$B/tools
deps=${SOUNDCARD_DEPS:-$HOME/soundcard-deps/install}
L=/tmp/scm-c104-bench
if [ "$mode" != bench ]; then
    echo "start $(date -Is)" > "$B/status"
    "$T/nuc_build.sh" "$B/before/src" "$B/before/build" >> "$B/status" 2>&1
    echo "before built $(date -Is)" >> "$B/status"
    "$T/nuc_build.sh" "$B/after/src" "$B/after/build" >> "$B/status" 2>&1
    echo "after built $(date -Is)" >> "$B/status"
    checks=$(cd "$B/after/build/gateway" && ls -- *_check | grep -vE '^(engine_link_check|recorder_check)$' |
        tr '\n' ' ')
    "$T/nuc_checks.sh" "$B/after/src" "$B/after/build" $checks > "$B/checks.out" 2>&1
    echo "checks done $(date -Is)" >> "$B/status"
fi
echo "bench start $(date -Is)" >> "$B/status"
mkdir -p "$L"
for t in before after; do
    d=""
    [ "$t" = after ] && d="-DAFTER"
    g++ -O3 -DNDEBUG -std=c++20 -DSCM_FFTW $d -I"$B/$t/src/engine/src" -o "$L/bench_engine_$t" \
        "$T/opt_bench_c104_engine.cpp" "$B/$t/build/engine/libengine_core.a" "$B/$t/build/engine/libengine_yyjson.a" \
        "$deps/fftw/lib/libfftw3.a" -lm -lpthread
    g++ -O3 -DNDEBUG -std=c++20 -DSCM_FFTW -DSCM_ZLIBNG -DZLIBNG_NATIVE_API -I"$B/$t/src/gateway/src" \
        -I"$B/$t/src/engine/src" -isystem "$B/$t/src/gateway/third_party/yyjson" \
        -isystem "$B/$t/src/gateway/third_party/civetweb/include" -o "$L/bench_gateway_$t" \
        "$T/opt_bench_c104_gateway.cpp" "$B/$t/build/gateway/libgateway_lib.a" "$B/$t/build/gateway/libcivetweb.a" \
        "$B/$t/build/gateway/libyyjson.a" "$deps/fftw/lib/libfftw3.a" "$deps/zlib-ng/lib/libz-ng.a" \
        "$deps/hdf5/lib/libhdf5.a" "$deps/zlib/lib/libz.a" -lm -ldl -lpthread
done
for round in 1 2; do
    for t in before after; do
        "$L/bench_engine_$t" > "$L/engine_${t}_$round.txt" 2>&1
        "$L/bench_gateway_$t" > "$L/gateway_${t}_$round.txt" 2>&1
    done
done
echo "bench done $(date -Is)" >> "$B/status"
