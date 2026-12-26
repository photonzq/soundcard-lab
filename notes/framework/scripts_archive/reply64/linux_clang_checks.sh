#!/bin/sh
# The command reply widened to 64 bytes, checked with clang on the Linux test computer while a copy of the program runs
# there: build.sh --compiler clang --checks (programs and checks built, none run) into the reused linux-clang-release
# folders, then every engine diagnostic, every gateway check program except recorder_check and rec_trigger_check (they
# publish under the real instance's name, which the running copy holds), layout_check.py against layout_dump, and the
# page checks, as build.sh --run-checks runs them. Logs and a status file in L.
#
#   linux_clang_checks.sh <work folder, the export in src/> <logs folder> [python with NumPy]
set -u
W=$1; L=$2; PY=${3:-$HOME/anaconda3/bin/python3}
mkdir -p "$L"
cd "$W/src" || exit 1
echo "start $(date +%T)" > "$L/status"
nice -n 10 ./build.sh --compiler clang --checks > "$L/build.log" 2>&1
echo "build exit $? ($(grep '^compiler warnings' "$L/build.log"))" >> "$L/status"
E=$HOME/soundcard-engine-build/linux-clang-release
G=$HOME/soundcard-gateway-build/linux-clang-release
for n in core_checks command_checks dsp_checks fft_checks meters_checks pass_checks zoom_checks mod_checks \
         asio_core_checks platform_checks input_controls_checks; do
    "$E/$n" > "$L/$n.log" 2>&1
    echo "$n exit $? ($(grep -E 'checks|passed|failed' "$L/$n.log" | tail -n 1))" >> "$L/status"
done
GATEWAY_SOURCE_DIR=$W/src/gateway; export GATEWAY_SOURCE_DIR
for exe in "$G"/*_check; do
    n=$(basename "$exe")
    case $n in
        recorder_check|rec_trigger_check) echo "$n skipped: a copy of the program runs here" >> "$L/status" ;;
        *) "$exe" > "$L/$n.log" 2>&1; echo "$n exit $? ($(grep -E 'checks|passed|failed' "$L/$n.log" | tail -n 1))" >> "$L/status" ;;
    esac
done
"$PY" frontend/checks/layout_check.py "$E/layout_dump" > "$L/layout_check.log" 2>&1
echo "layout_check exit $? ($(tail -n 1 "$L/layout_check.log"))" >> "$L/status"
for js in frontend/checks/*_check.js; do
    n=$(basename "$js" .js)
    if node "$js" > "$L/$n.log" 2>&1 && ! grep -qE '^[[:space:]]*FAIL' "$L/$n.log"; then r=ok; else r=FAIL; fi
    echo "$n $r" >> "$L/status"
done
echo "end $(date +%T)" >> "$L/status"
