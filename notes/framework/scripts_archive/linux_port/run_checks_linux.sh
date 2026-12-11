#!/usr/bin/env bash
# Runs the Python checks of frontend/checks one after another on a Linux machine (framework plan, Section 37.5) and
# prints, for each, its exit code, its time and its last line; each check's whole output goes to LOGDIR/<check>.log.
# Refuses to start while an engine or a gateway of this user runs.
#
#   run_checks_linux.sh REPO LOGDIR PYTHON [check.py ...]     (no checks named: every *_check.py and processing_checks.py)
set -u
repo=$1
logdir=$2
python=$3
shift 3
if pgrep -x -u "$(id -u)" engine >/dev/null || pgrep -x -u "$(id -u)" gateway >/dev/null; then
    echo "an engine or a gateway runs; not starting"
    exit 2
fi
mkdir -p "$logdir"
cd "$repo/frontend/checks" || exit 2
if [ $# -eq 0 ]; then
    set -- processing_checks.py $(ls *_check.py)
fi
for c in "$@"; do
    t0=$(date +%s)
    timeout -s INT 900 "$python" "$c" > "$logdir/${c%.py}.log" 2>&1
    code=$?
    t1=$(date +%s)
    # A check that ended by its time limit may leave its engine or gateway: end them before the next check.
    pkill -INT -x -u "$(id -u)" gateway 2>/dev/null
    pkill -INT -x -u "$(id -u)" engine 2>/dev/null
    sleep 1
    printf '%-38s exit %3d  %4d s  %s\n' "$c" "$code" $((t1 - t0)) "$(tail -n 1 "$logdir/${c%.py}.log" | cut -c1-110)"
done
