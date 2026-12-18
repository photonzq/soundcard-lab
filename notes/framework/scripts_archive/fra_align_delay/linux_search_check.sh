#!/bin/bash
# The pilot's widened search (framework_plan.md, Section 89.8) on the Linux test computer: the build with its checks,
# then the FRA's stepped live checks on the USB interface's loop through PipeWire, whose default sink and source are
# switched to the interface's for the checks and put back after (also on failure). Logs and a status file in $L.
# Run on that computer from the repository's checkout: bash linux_search_check.sh <log folder>
set -u
L=$1
mkdir -p "$L"
S=$L/status
echo "start $(date -Is)" > "$S"
cd ~/scm-linux || exit 1
nice -n 10 ./build.sh --run-checks > "$L/build.log" 2>&1
echo "build exit $? $(date -Is)" >> "$S"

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
    wpctl set-default "$OLD_SINK"
    wpctl set-default "$OLD_SRC"
    echo "defaults back: sink $(id_of @DEFAULT_AUDIO_SINK@), source $(id_of @DEFAULT_AUDIO_SOURCE@)" >> "$S"
}
trap restore EXIT
wpctl set-default "$NEW_SINK" && wpctl set-default "$NEW_SRC"
cd ~/scm-linux/frontend/checks || exit 1
for c in fra_live_check fra_partial_live_check fra_points_live_check; do
    timeout -s INT 400 ~/anaconda3/bin/python3 "$c.py" > "$L/$c.log" 2>&1
    echo "$c exit $? $(date -Is)" >> "$S"
    pkill -INT -x gateway; pkill -INT -x engine; sleep 2
done
echo "done $(date -Is)" >> "$S"
