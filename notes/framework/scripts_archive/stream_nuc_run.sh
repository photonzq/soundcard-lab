#!/bin/sh
# File playback on the Linux mini PC (plan Section 48.2): builds the engine and the gateway of SOURCE_TREE into
# BUILD_ROOT (Release, Ninja), runs the file playback's check programs (command_checks, arb_stream_check), then
# stream_live_check.py's run of the features and the minimarathon (a two-channel file of 10 minutes at -15 dBFS played
# through, every frame compared, a record each second in OUT_FOLDER/minimarathon_linux.json).
#   sh stream_nuc_run.sh SOURCE_TREE BUILD_ROOT OUT_FOLDER
# The live runs start their own engine (shared modes: PipeWire's default output) and gateway on a port of their own;
# start nothing else on the engine's directory meanwhile. The tones play into the default output (on that computer a
# headset in the jack). PYTHON names the interpreter (numpy, aiohttp, psutil).
set -u
src=$1; b=$2; out=$3
py=${PYTHON:-python3}
mkdir -p "$b" "$out"
step() { echo "== $1 $(date +%T)"; }
step "configure and build the engine"
cmake -S "$src/engine" -B "$b/engine" -G Ninja -DCMAKE_BUILD_TYPE=Release > "$out/engine_configure.txt" 2>&1 &&
    cmake --build "$b/engine" --target engine command_checks > "$out/engine_build.txt" 2>&1 || { echo "   failed"; exit 1; }
step "configure and build the gateway"
cmake -S "$src/gateway" -B "$b/gateway" -G Ninja -DCMAKE_BUILD_TYPE=Release > "$out/gateway_configure.txt" 2>&1 &&
    cmake --build "$b/gateway" > "$out/gateway_build.txt" 2>&1 || { echo "   failed"; exit 1; }
grep -iE "warning" "$out/engine_build.txt" "$out/gateway_build.txt" | head -5
step "command_checks"
"$b/engine/command_checks" > "$out/command_checks.txt" 2>&1; echo "   exit $?; $(tail -1 "$out/command_checks.txt")"
step "arb_stream_check"
"$b/gateway/arb_stream_check" > "$out/arb_stream_check.txt" 2>&1; echo "   exit $?; $(tail -1 "$out/arb_stream_check.txt")"
cd "$src" || exit 1
step "stream_live_check (features)"
"$py" frontend/checks/stream_live_check.py --engine "$b/engine/engine" --gateway "$b/gateway/gateway" --port 8796 \
    > "$out/features.txt" 2>&1
echo "   exit $?; $(tail -1 "$out/features.txt")"
step "stream_live_check --pure --minutes 10 (the minimarathon)"
"$py" frontend/checks/stream_live_check.py --pure --minutes 10 --level-dbfs -15 --engine "$b/engine/engine" \
    --gateway "$b/gateway/gateway" --port 8796 --report "$out/minimarathon_linux.json" > "$out/minimarathon.txt" 2>&1
echo "   exit $?; $(tail -1 "$out/minimarathon.txt")"
step "done"
