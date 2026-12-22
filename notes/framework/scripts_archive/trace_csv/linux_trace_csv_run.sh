#!/bin/bash
# The trace CSVs' fix (framework_plan.md, Section 135.3) on the Linux test computer: the whole build with build.sh
# --run-checks on the changed tree in <work>/tree (scratch HOME, its own build folders). <work>/logs/status says where
# it stands. Export the tree first with core.eol=lf. Argument: <work>, ~/scm-work/tracecsv when left out.
W=${1:-$HOME/scm-work/tracecsv}
DEPS=$HOME/soundcard-deps/install
L=$W/logs
mkdir -p "$L" "$W/home"
echo "start $(date -Is)" > "$L/status"
cd "$W/tree" || exit 1
HOME="$W/home" SOUNDCARD_DEPS="$DEPS" nice -n 10 ./build.sh --run-checks > "$L/build.log" 2>&1
echo "build.sh exit $? $(date -Is)" >> "$L/status"
