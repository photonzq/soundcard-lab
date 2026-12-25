#!/bin/sh
# Starts the engine and, under heaptrack, the gateway that linux_heaptrack_build.sh built, as the launcher starts them
# (launcher/launcher.cpp, its Linux main: the engine without arguments as instance 1, the gateway with --port 8765
# --port-tries 16 --host 0.0.0.0 --web <web folder>), detached from the shell, and linux_mem_sampler.sh beside them. The
# programs run with the real HOME, so that they use the user's data folder, settings and FFT wisdom. heaptrack writes
# <log folder>/gateway.zst (heaptrack 1.5.0: -o NAME gives NAME.zst); stop with Shut down in the page's Settings, or
# kill -INT the gateway and then the engine, so that heaptrack finishes its file.
#
#   linux_heaptrack_run.sh <work folder> <log folder>      absolute paths; refuses while an engine or a gateway runs
set -u
W=$1; L=$2
E=$W/home/soundcard-engine-build/linux-release/engine
G=$W/home/soundcard-gateway-build/linux-release/gateway
command -v heaptrack > /dev/null || { echo "heaptrack is not installed (sudo apt install heaptrack)"; exit 1; }
[ -x "$E" ] && [ -x "$G" ] || { echo "no engine or gateway in $W/home: build first"; exit 1; }
if pgrep -x engine > /dev/null || pgrep -x gateway > /dev/null; then
    echo "an engine or a gateway already runs: nothing started"; exit 1
fi
mkdir -p "$L"
cd "$L" || exit 1
setsid nohup "$E" > "$L/engine.log" 2>&1 < /dev/null &
sleep 3
setsid nohup heaptrack -o "$L/gateway" "$G" --port 8765 --port-tries 16 --host 0.0.0.0 --web "$W/src/frontend/web" \
    > "$L/gateway.log" 2>&1 < /dev/null &
sleep 5
EP=$(pgrep -x engine | head -1); GP=$(pgrep -x gateway | head -1)
[ -n "$EP" ] && [ -n "$GP" ] || { echo "engine ($EP) or gateway ($GP) did not start: see $L"; exit 1; }
echo "engine $EP, gateway $GP" > "$L/pids.txt"
setsid nohup sh "$W/linux_mem_sampler.sh" "$EP" "$GP" 8765 "$L/samples.txt" 60 > /dev/null 2>&1 < /dev/null &
cat "$L/pids.txt"
