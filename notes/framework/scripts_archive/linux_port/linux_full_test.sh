#!/bin/sh
# Every test on the Linux test computer, one after another (framework_plan.md, Sections 37.5 and 98): the development
# build from scratch with its checks (so that every compiler warning is counted), the end-to-end suite on the USB
# interface's loop (e2e_suite_linux.sh, beside this script in the tools folder), and the package built and checked
# (packaging/package_check_linux.py), whose launcher runs fft_wisdom. A status file in the log folder says where the run
# stands. The package is built into ~/scm-work/release/build on the computer's SSD (or $SCM_RELEASE_BUILD), not on the
# USB stick, which the user gave up as the development drive: its writes stalled builds; the package is not installed.
# Run on that computer: sh linux_full_test.sh <log folder> <tools folder>
set -u
L=$1
T=$2
B=${SCM_RELEASE_BUILD:-$HOME/scm-work/release/build}
PY=$HOME/anaconda3/bin/python3
mkdir -p "$L"
S=$L/status
cd ~/scm-linux || exit 1
echo "start $(date -Is), checkout $(git log --oneline -1 | cut -c1-60)" > "$S"
nice -n 10 ./build.sh --fresh --run-checks > "$L/build.log" 2>&1
echo "build exit $? $(date -Is)" >> "$S"
bash "$T/e2e_suite_linux.sh" "$L/e2e" "$T/run_checks_linux.sh" "$PY"
echo "end-to-end suite done $(date -Is)" >> "$S"
rm -rf "$B"
{ cmake --preset package-linux -B "$B" && nice -n 10 cmake --build "$B" && cmake --build "$B" --target package; } \
    > "$L/package.log" 2>&1
echo "package exit $? $(date -Is)" >> "$S"
A=$(ls "$B"/soundcardlab-*-linux-*.tar.gz 2>/dev/null | head -n 1)
if [ -n "$A" ]; then
    "$PY" packaging/package_check_linux.py "$A" > "$L/package_check.log" 2>&1
    echo "package check exit $? ($A) $(date -Is)" >> "$S"
fi
echo "all done $(date -Is)" >> "$S"
