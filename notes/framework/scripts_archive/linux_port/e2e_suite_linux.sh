#!/bin/bash
# The Python checks of frontend/checks (the end-to-end suite) on the Linux test computer, on the USB interface's loop
# through PipeWire: its default sink and source switched to the interface's for the run and put back to what they
# were when it ends, whatever way it ends (the user agreed to the switch). The runner is run_checks_linux.sh (beside
# this script), its summary in $L/summary.txt and each check's output in $L/suite; options_check.py, which needs the
# programs' paths, is run after it with them. A status file $L/status says where the run stands.
# It needs the interface's pass-through from the output to the input: line output 1 cabled to inputs 1 and 2 (a
# Y-cable), its gain at 1 kHz at least -40 dB without clipping the inputs; the interface returns its USB output
# channels 3 to 6 as inputs 3 to 6 by itself. Without the cable the checks that look for the tone fail.
# Run on that computer: bash e2e_suite_linux.sh <log folder> <run_checks_linux.sh> [python, default ~/anaconda3/bin/python3]
#   [check.py ...]   (checks named: only those, as run_checks_linux.sh takes them)
set -u
L=$1
RUNNER=$2
PY=${3:-$HOME/anaconda3/bin/python3}
mkdir -p "$L"
S=$L/status
echo "start $(date -Is), checkout $(git -C ~/scm-linux log --oneline -1 | cut -c1-60)" > "$S"
export XDG_RUNTIME_DIR=/run/user/$(id -u)
id_of() { wpctl inspect "$1" | head -1 | sed -E 's/^id ([0-9]+),.*/\1/'; }
# the interface's node in wpctl's Sinks or Sources list
node_of() {
    wpctl status | awk -v want="$1" '
        /Sinks:/ {sec = "sink"} /Sources:/ {sec = "source"}
        /Filters:|Streams:|Devices:|Video|Settings/ {sec = ""}
        sec == want && /E2x2/ {match($0, /[0-9]+\./); print substr($0, RSTART, RLENGTH - 1); exit}'
}
OLD_SINK=$(id_of @DEFAULT_AUDIO_SINK@)
OLD_SRC=$(id_of @DEFAULT_AUDIO_SOURCE@)
NEW_SINK=$(node_of sink)
NEW_SRC=$(node_of source)
echo "defaults before: sink $OLD_SINK, source $OLD_SRC; the interface's sink $NEW_SINK, source $NEW_SRC" >> "$S"
if [ -z "$NEW_SINK" ] || [ -z "$NEW_SRC" ]; then echo "the interface's nodes not found" >> "$S"; exit 1; fi
restore() {
    pkill -INT -x -u "$(id -u)" gateway 2>/dev/null
    pkill -INT -x -u "$(id -u)" engine 2>/dev/null
    wpctl set-default "$OLD_SINK"
    wpctl set-default "$OLD_SRC"
    echo "defaults back: sink $(id_of @DEFAULT_AUDIO_SINK@), source $(id_of @DEFAULT_AUDIO_SOURCE@) $(date -Is)" >> "$S"
}
trap restore EXIT
wpctl set-default "$NEW_SINK" && wpctl set-default "$NEW_SRC" || { echo "switch failed" >> "$S"; exit 1; }
echo "running on sink $(id_of @DEFAULT_AUDIO_SINK@), source $(id_of @DEFAULT_AUDIO_SOURCE@)" >> "$S"
bash "$RUNNER" ~/scm-linux "$L/suite" "$PY" "${@:4}" > "$L/summary.txt" 2>&1
echo "suite exit $? $(date -Is)" >> "$S"
cd ~/scm-linux/frontend/checks || exit 1
"$PY" options_check.py --engine ~/soundcard-engine-build/linux-release/engine \
    --gateway ~/soundcard-gateway-build/linux-release/gateway > "$L/suite/options_check_with_paths.log" 2>&1
echo "options_check with the programs' paths exit $?: $(tail -n 1 "$L/suite/options_check_with_paths.log")" >> "$S"
echo "suite done" >> "$S"
