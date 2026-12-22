#!/bin/bash
# fra_periodic_live_check.py at two levels on the Linux test computer's USB interface loop, to tell a floor set by
# noise from one locked to the stimulus: averaging 8 periods lowers noise by 10 log10 8 = 9 dB and leaves what the
# periodic stimulus itself leaves behind (the loop's distortion of a broadband signal, which repeats with every
# period). At -22 dBFS rms (the check's default) and at -42 dBFS rms, PipeWire's default sink and source switched to the
# interface for the run and put back afterwards, as e2e_suite_linux.sh does. Each run's output goes to <log folder>.
# Run on that computer, with the programs of the preset builds:  bash periodic_floor_levels.sh <log folder>
set -u
L=$1
PY=$HOME/anaconda3/bin/python3
mkdir -p "$L"
S=$L/status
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
echo "start $(date -Is); defaults before: sink $OLD_SINK, source $OLD_SRC" > "$S"
echo "the interface: sink $NEW_SINK, source $NEW_SRC" >> "$S"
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
cd ~/scm-linux/frontend/checks || exit 1
for rms in -22 -42; do
    timeout -s INT 300 "$PY" fra_periodic_live_check.py --rms "$rms" > "$L/rms$rms.log" 2>&1
    echo "rms $rms exit $? $(date -Is)" >> "$S"
    pkill -INT -x -u "$(id -u)" gateway 2>/dev/null
    pkill -INT -x -u "$(id -u)" engine 2>/dev/null
    sleep 1
done
