#!/bin/sh
# The dB conversion as built (engine/src/db_levels*.cpp; performance_review.md, "The dB conversion timed"), checked on
# the Linux computer with both compilers: for gcc and then clang, build.sh --compiler X --checks into its reused
# folders, which build the programs and the checks, then every engine diagnostic, every gateway check program and
# layout_check.py, as build.sh --run-checks runs them; recorder_check and rec_trigger_check only where no copy of the
# program runs (they publish under the real instance's name). Then which logarithm the GCC programs call: glibc's
# vector one (_ZGVbN2v_log10) or the scalar one. Logs and a status file in L. The build folders are the presets'
# $HOME/soundcard-*-build/<preset>, so HOME is set to a folder of the work folder's own, with the computer's built
# dependencies linked into it: the computer's own build folders, whose CMake caches belong to its checkout, stay
# untouched.
#
#   linux_db_checks.sh <work folder, the export in src/> <logs folder> [python with NumPy]
set -u
W=$1; L=$2; PY=${3:-$HOME/anaconda3/bin/python3}
mkdir -p "$L" "$W/home"
ln -sfn "$HOME/soundcard-deps" "$W/home/soundcard-deps"
HOME=$W/home; export HOME
cd "$W/src" || exit 1
echo "start $(date +%T)" > "$L/status"
running=$(pgrep -x engine || true)
for cc in gcc clang; do
    if [ "$cc" = gcc ]; then preset=linux-release; else preset=linux-clang-release; fi
    nice -n 10 ./build.sh --compiler "$cc" --checks > "$L/build-$cc.log" 2>&1
    echo "$cc: build exit $? ($(grep '^compiler warnings' "$L/build-$cc.log"))" >> "$L/status"
    E=$HOME/soundcard-engine-build/$preset
    G=$HOME/soundcard-gateway-build/$preset
    for n in core_checks command_checks dsp_checks fft_checks meters_checks pass_checks zoom_checks mod_checks \
             asio_core_checks platform_checks input_controls_checks; do
        "$E/$n" > "$L/$cc-$n.log" 2>&1
        echo "$cc: $n exit $? ($(grep -E 'checks|passed|failed' "$L/$cc-$n.log" | tail -n 1))" >> "$L/status"
    done
    GATEWAY_SOURCE_DIR=$W/src/gateway; export GATEWAY_SOURCE_DIR
    for exe in "$G"/*_check; do
        n=$(basename "$exe")
        case $n in
            recorder_check|rec_trigger_check)
                if [ -n "$running" ]; then echo "$cc: $n skipped: a copy of the program runs here" >> "$L/status"; continue; fi ;;
        esac
        "$exe" > "$L/$cc-$n.log" 2>&1
        echo "$cc: $n exit $? ($(grep -E 'checks|passed|failed' "$L/$cc-$n.log" | tail -n 1))" >> "$L/status"
    done
    "$PY" frontend/checks/layout_check.py "$E/layout_dump" > "$L/$cc-layout_check.log" 2>&1
    echo "$cc: layout_check exit $? ($(tail -n 1 "$L/$cc-layout_check.log"))" >> "$L/status"
    for prog in "$E/engine" "$G/gateway"; do
        calls=$(objdump -d "$prog" | grep -oE "call.*<(_ZGV[a-zA-Z0-9]*_log10|log10)@plt>" | sed -E 's/.*<//; s/>//' | sort | uniq -c | tr "\n" " ")
        echo "$cc: $(basename "$prog") calls: $calls" >> "$L/status"
    done
done
echo "end $(date +%T)" >> "$L/status"
