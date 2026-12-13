#!/bin/sh
# Where the engine's processor time goes, by function, with Linux's perf (performance_review.md, The engine on weak
# computers): starts the engine (input only, nothing played) and the gateway from the given builds, opens the given
# pages in a headless browser through perf_profile.py for the run's length, and records the engine with call graphs
# meanwhile. Needs kernel.perf_event_paranoid at 1 or less (frontend/README.md, Profiling).
#   sh engine_perf_record.sh SOURCE_TREE ENGINE_BUILD GATEWAY_PROGRAM OUT_FOLDER NAME [perf_profile.py options...]
set -u
src=$1; export SCM_ENGINE_BIN=$2 SCM_GATEWAY_BIN=$3; out=$4; name=$5; shift 5
py=${PYTHON:-python3}
mkdir -p "$out"
cd "$src" || exit 1
"$py" frontend/tools/perf_profile.py --local --no-all --rtt 5 "$@" --json "$out/$name-profile.json" > "$out/$name-profile.txt" 2>&1 &
prof=$!
# the engine of this run: wait for it, then record it for 20 s while the page is measured
for i in $(seq 1 50); do pid=$(pgrep -n -x engine) && break; sleep 0.2; done
sleep 6
perf record -F 2000 -g -p "$pid" -o "$out/$name.perf.data" -- sleep 20 > "$out/$name-perf.txt" 2>&1
wait $prof
perf report -i "$out/$name.perf.data" --no-children --sort symbol --stdio 2>/dev/null | grep -v "^$" | head -60 > "$out/$name-self.txt"
perf report -i "$out/$name.perf.data" --children --sort symbol --stdio -g none 2>/dev/null | grep -v "^$" | head -60 > "$out/$name-children.txt"
echo "engine $pid recorded: $out/$name-self.txt"
