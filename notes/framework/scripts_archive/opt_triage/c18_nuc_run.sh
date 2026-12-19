#!/bin/bash
# C18 on the Linux computer's SSD: builds the before tree (an export of main) and the after tree (with the lock-in's
# statistics in blocks), runs the engine's diagnostics and the gateway's lock-in and main checks on the after tree, then
# the before-and-after benchmark of the statistics (opt_bench_lockin.sh). A status file in <base> says where it stands.
# Usage: c18_nuc_run.sh [base]   (default ~/scm-work/opt/c18, holding before/src, after/src and tools/)
B=${1:-$HOME/scm-work/opt/c18}
echo "start $(date -Is)" > "$B/status"
"$B/tools/nuc_build.sh" "$B/before/src" "$B/before/build" >> "$B/status" 2>&1
echo "before built $(date -Is)" >> "$B/status"
"$B/tools/nuc_build.sh" "$B/after/src" "$B/after/build" >> "$B/status" 2>&1
echo "after built $(date -Is)" >> "$B/status"
"$B/tools/nuc_checks.sh" "$B/after/src" "$B/after/build" lockin_check lockin_disk_check main_check > "$B/checks.out" 2>&1
echo "checks done $(date -Is)" >> "$B/status"
SCM_OPT_BASE=$B "$B/tools/opt_bench_lockin.sh" /tmp/scm-c18-bench > "$B/bench.out" 2>&1
echo "bench done $(date -Is)" >> "$B/status"
