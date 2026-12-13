#!/bin/sh
# The server's side on a computer that only serves the pages (a board on the network, the browser elsewhere): the
# engine's and the gateway's processor time by function with Linux's perf, with no page connected and with the main
# page open (the page here runs in a headless browser on the same computer, which is not recorded). Needs
# kernel.perf_event_paranoid at 1 or less (frontend/README.md, Profiling). Nothing is played.
#   sh server_perf_record.sh SOURCE_TREE ENGINE_BUILD GATEWAY_PROGRAM OUT_FOLDER
set -u
src=$1; eng=$2; gw=$3; out=$4
export SCM_ENGINE_BIN=$eng SCM_GATEWAY_BIN=$gw
py=${PYTHON:-python3}
mkdir -p "$out"
cd "$src" || exit 1
report() {  # name: the flat self time of each recorded process
    for p in engine gateway; do
        perf report -i "$out/$1-$p.perf.data" --no-children --sort dso,symbol --stdio -g none 2>/dev/null \
            | grep -v "^#" | grep -v "^$" | head -25 > "$out/$1-$p-self.txt"
    done
}
record() {  # name: both processes for 20 s, and their CPU from /proc over the same time
    e=$(pgrep -n -x engine); g=$(pgrep -n -x gateway)
    perf record -F 2000 -g -p "$e" -o "$out/$1-engine.perf.data" -- sleep 20 > /dev/null 2>&1 &
    pe=$!
    perf record -F 2000 -g -p "$g" -o "$out/$1-gateway.perf.data" -- sleep 20 > /dev/null 2>&1 &
    pg=$!
    "$py" frontend/tools/perf_sampler.py 20 > "$out/$1-cpu.json" 2>&1
    wait "$pe" "$pg"  # only the recorders: the engine and the gateway run on in the background
    report "$1"
}
# no page connected
"$eng/engine" --capture-shared --no-render > "$out/idle-engine.log" 2>&1 &
sleep 2
"$gw" --port 8797 --local-only > "$out/idle-gateway.log" 2>&1 &
sleep 4
record idle
kill -INT "$(pgrep -n -x gateway)" 2>/dev/null; sleep 1
kill -INT "$(pgrep -n -x engine)" 2>/dev/null; sleep 2
# the main page open: perf_profile.py starts its own engine and gateway
"$py" frontend/tools/perf_profile.py --local --pages main --no-all --rtt 5 --no-frames --seconds 30 \
    --json "$out/page-profile.json" > "$out/page-profile.txt" 2>&1 &
prof=$!
sleep 8
record page
wait $prof
echo "server profiles in $out"
