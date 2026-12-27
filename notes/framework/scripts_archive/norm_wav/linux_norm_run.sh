#!/bin/bash
# The normalized copy (framework_plan.md, Section 164.4) on the Linux test computer before its commit. <work>/tree holds
# an export of main without notes/ with this work's changed files laid over it, with LF line ends (made by the caller).
# build.sh --run-checks runs with HOME pointed at <work>/home, so that its build folders are its own (the libraries from
# ~/soundcard-deps/install): the engine's diagnostics, every gateway check program (norm_wav_check among them) and the
# page checks. Nothing is installed. <work>/logs/status says where it stands. Argument: <work> (an absolute path).
W=$1
L=$W/logs
REAL_HOME=$HOME
mkdir -p "$L" "$W/home"
echo "start $(date -Is)" >> "$L/status"
cd "$W/tree" || exit 1
HOME=$W/home SOUNDCARD_DEPS=$REAL_HOME/soundcard-deps/install nice -n 10 ./build.sh --run-checks > "$L/build.log" 2>&1
echo "build.sh --run-checks exit $? $(date -Is)" >> "$L/status"
