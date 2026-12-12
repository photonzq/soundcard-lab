#!/bin/sh
# The measurements of performance_review.md, "The pages on weak computers", after the changes, on the Linux mini PC:
# the cases of weak_nuc_runs.sh again, the main page with the plots' redraws capped at 30 and 15 a second (the header's
# Display dialog, display.js), with a display of density 2 drawn at full density and in low-power drawing, the clock
# sweep again without and with the cap of 15, and the engine recorded by perf with the scope's persistence on.
#   sh weak_nuc_runs_after.sh SOURCE_TREE ENGINE_BUILD GATEWAY_PROGRAM OUT_FOLDER
# Nothing is played. The clock runs need the helper frontend/tools/scm-cpu-cap.sh installed for sudo (frontend/README.md,
# Profiling); perf_profile.py sets full speed again after each run. The perf record needs kernel.perf_event_paranoid at
# 1 or less.
set -u
src=$1; eng=$2; gw=$3; out=$4
export SCM_ENGINE_BIN=$eng SCM_GATEWAY_BIN=$gw
py=${PYTHON:-python3}
mkdir -p "$out"
cd "$src" || exit 1
run() { name=$1; shift; echo "== $name $(date +%T)"; "$py" frontend/tools/perf_profile.py --local "$@" --json "$out/$name.json" > "$out/$name.txt" 2>&1; echo "   exit $?"; }
run all_pages --cpu-profile
run trace --pages main lockin meters generator --trace --no-all
run lockin_full --pages lockin --set lockin:li-rate=2000 --set lockin:li-span=50 --warmup 55 --cpu-profile --no-all
run main_cap30 --pages main --set main:hdr-redraw=30 --cpu-profile --no-all
run main_cap15 --pages main --set main:hdr-redraw=15 --cpu-profile --no-all
run main_cap15_trace --pages main --set main:hdr-redraw=15 --trace --no-all
run main_scale2 --pages main --scale 2 --cpu-profile --no-all
run main_scale2_low --pages main --scale 2 --set main:hdr-lowpower=true --cpu-profile --no-all
"$py" frontend/tools/perf_matrix.py --local --only fps30_off --clocks 4000 2000 1200 800 --cpu-profile --out "$out/clocks" > "$out/clocks.txt" 2>&1
echo "== clocks exit $? $(date +%T)"
"$py" frontend/tools/perf_matrix.py --local --only fps30_off --clocks 4000 2000 1200 800 --cpu-profile --set main:hdr-redraw=15 --out "$out/clocks_cap15" > "$out/clocks_cap15.txt" 2>&1
echo "== clocks_cap15 exit $? $(date +%T)"
sudo -n /usr/local/sbin/scm-cpu-cap max > /dev/null 2>&1 || true
PYTHON=$py sh notes/framework/scripts_archive/perf/engine_perf_record.sh "$src" "$eng" "$gw" "$out/engine" persist30 --pages main --seconds 25 --persist-rate 30 --set main:persist=records:32
