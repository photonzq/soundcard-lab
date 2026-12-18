#!/bin/bash
# Runs linux_path_probe.py on the Linux test computer (framework_plan.md, Section 89.8): PipeWire's default sink and
# source switched to the USB interface's (put back after, also on failure), the engine started in shared mode as the
# FRA live checks start it, the probe run, the engine stopped. Output in $1/probe.log.
# Run on that computer: bash linux_path_probe.sh <log folder> [probe script, default linux_path_probe.py] [its arguments]
set -u
L=$1
mkdir -p "$L"
export XDG_RUNTIME_DIR=/run/user/$(id -u)
id_of() { wpctl inspect "$1" | head -1 | sed -E 's/^id ([0-9]+),.*/\1/'; }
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
if [ -z "$NEW_SINK" ] || [ -z "$NEW_SRC" ]; then echo "the interface's nodes not found" > "$L/probe.log"; exit 1; fi
ENG=
restore() {
    [ -n "$ENG" ] && kill -INT "$ENG" 2>/dev/null && sleep 2
    wpctl set-default "$OLD_SINK"
    wpctl set-default "$OLD_SRC"
    echo "defaults back: sink $(id_of @DEFAULT_AUDIO_SINK@), source $(id_of @DEFAULT_AUDIO_SOURCE@)" >> "$L/probe.log"
}
trap restore EXIT
wpctl set-default "$NEW_SINK" && wpctl set-default "$NEW_SRC"
echo "defaults: sink $NEW_SINK, source $NEW_SRC (were $OLD_SINK, $OLD_SRC)" > "$L/probe.log"
~/soundcard-engine-build/linux-release/engine --capture-shared --render-shared > "$L/probe_engine.log" 2>&1 &
ENG=$!
sleep 3
cd ~/scm-linux/frontend || exit 1
PROBE=${2:-linux_path_probe.py}
shift 2 2>/dev/null || shift $#
timeout -s INT 120 ~/anaconda3/bin/python3 "$L/$PROBE" "$@" >> "$L/probe.log" 2>&1
echo "probe exit $?" >> "$L/probe.log"
