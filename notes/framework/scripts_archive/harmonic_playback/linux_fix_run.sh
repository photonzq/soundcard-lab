#!/bin/bash
# The harmonic playback's fix (framework_plan.md, Section 133.4) on the Linux test computer: the whole build with
# build.sh --run-checks on the changed tree in <work>/after (scratch HOME, its own build folders), then the render
# benchmark (render_bench.cpp) against engine_core built from the tree before the fix (<work>/before) and after it, each
# by cmake alone with the default options (Release), so that the two differ only in the code. <work>/logs/status says
# where it stands. Export both trees first, as linux_run_checks.sh says (core.eol=lf), the changed files laid over the
# second, and copy render_bench.cpp to <work>. Argument: <work>, ~/scm-work/harmfix when left out.
W=${1:-$HOME/scm-work/harmfix}
DEPS=$HOME/soundcard-deps/install
L=$W/logs
mkdir -p "$L" "$W/home"
echo "start $(date -Is)" > "$L/status"
cd "$W/after" || exit 1
HOME="$W/home" SOUNDCARD_DEPS="$DEPS" nice -n 10 ./build.sh --run-checks > "$L/build.log" 2>&1
echo "build.sh exit $? $(date -Is)" >> "$L/status"
for t in before after; do
    cmake -S "$W/$t/engine" -B "$W/bench-$t" -G Ninja -DCMAKE_BUILD_TYPE=Release -DENGINE_FFTW=OFF -DENGINE_MKL=OFF \
        > "$L/bench-$t-cmake.log" 2>&1
    nice -n 10 cmake --build "$W/bench-$t" --target engine_core engine_yyjson > "$L/bench-$t-build.log" 2>&1
    g++ -O3 -DNDEBUG -std=c++20 -I"$W/$t/engine/src" -o "$W/render_bench_$t" "$W/render_bench.cpp" \
        "$W/bench-$t/libengine_core.a" "$W/bench-$t/libengine_yyjson.a" -lm -lpthread >> "$L/bench-$t-build.log" 2>&1
    echo "bench $t built $? $(date -Is)" >> "$L/status"
done
"$W/render_bench_before" 4094 > "$L/bench-before.txt" 2>&1
"$W/render_bench_after" 2046 > "$L/bench-after.txt" 2>&1
echo "bench done $(date -Is)" >> "$L/status"
