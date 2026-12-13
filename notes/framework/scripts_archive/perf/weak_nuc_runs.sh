#!/bin/sh
# The measurements of performance_review.md, "The pages on weak computers", on the Linux mini PC: every page at full
# speed with the CPU profile, four pages with the browser's trace, the Lock-in page with a full history, the main page
# with the clock capped at 4000, 2000, 1200 and 800 MHz, and the main page with the browser on the GPU.
#   sh weak_nuc_runs.sh SOURCE_TREE ENGINE_BUILD GATEWAY_PROGRAM OUT_FOLDER
# Nothing is played. The clock runs need the helper frontend/tools/scm-cpu-cap.sh installed for sudo (frontend/README.md,
# Profiling); perf_profile.py sets full speed again after each run.
set -u
src=$1; export SCM_ENGINE_BIN=$2 SCM_GATEWAY_BIN=$3; out=$4
py=${PYTHON:-python3}
mkdir -p "$out"
cd "$src" || exit 1
run() { name=$1; shift; echo "== $name $(date +%T)"; "$py" frontend/tools/perf_profile.py --local "$@" --json "$out/$name.json" > "$out/$name.txt" 2>&1; echo "   exit $?"; }
run all_pages --cpu-profile
run trace --pages main lockin meters generator --trace --no-all
run lockin_full --pages lockin --set lockin:li-rate=2000 --set lockin:li-span=50 --warmup 55 --cpu-profile --no-all
run lockin_full_trace --pages lockin --set lockin:li-rate=2000 --set lockin:li-span=50 --warmup 55 --trace --no-all
run main_gpu --pages main --gpu --cpu-profile --no-all
"$py" frontend/tools/perf_matrix.py --local --only fps30_off --clocks 4000 2000 1200 800 --cpu-profile --out "$out/clocks" > "$out/clocks.txt" 2>&1
echo "== clocks exit $? $(date +%T)"
sudo -n /usr/local/sbin/scm-cpu-cap max > /dev/null 2>&1 || true
