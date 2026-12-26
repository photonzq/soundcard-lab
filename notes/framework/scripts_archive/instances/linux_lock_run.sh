#!/bin/bash
# Plan Section 161's cases A and D1 on the Linux test computer before they are committed. <work>/tree holds an export of
# main without notes/ but with notes/framework/interfaces.md (made by the caller with core.eol=lf), and <work> the edit
# script edit_instance_lock.py. Steps: the edit applied to the tree; build.sh --run-checks with HOME pointed at
# <work>/home, so that its build folders are its own (the libraries from ~/soundcard-deps/install); then, with the real
# HOME, the package built with packaging/build_package_linux.sh in a fresh ~/soundcard-package-build/linux (removed
# after) and packaging/package_check_linux.py run on it on a port of its own. Nothing is installed: the runnable package
# is refreshed from the commit afterwards (live_analysis_gaps/linux_package_run.sh). <work>/logs/status says where it
# stands. Arguments: <work> (an absolute path) and the port.
W=$1
PORT=$2
L=$W/logs
REAL_HOME=$HOME
B=$REAL_HOME/soundcard-package-build/linux
mkdir -p "$L" "$W/home"
echo "start $(date -Is)" >> "$L/status"
cd "$W/tree" || exit 1
python3 "$W/edit_instance_lock.py" "$W/tree" > "$L/edit.log" 2>&1
echo "edit exit $? $(date -Is)" >> "$L/status"
HOME=$W/home SOUNDCARD_DEPS=$REAL_HOME/soundcard-deps/install nice -n 10 ./build.sh --run-checks > "$L/build.log" 2>&1
echo "build.sh --run-checks exit $? $(date -Is)" >> "$L/status"
rm -rf "$B"
nice -n 10 sh packaging/build_package_linux.sh > "$L/package-build.log" 2>&1
echo "package build exit $? $(date -Is)" >> "$L/status"
A=$(ls "$B"/soundcardlab-*-linux-*.tar.gz 2>/dev/null | head -1)
if [ ! -f "$A" ]; then
    echo "no package" >> "$L/status"
    exit 1
fi
cp "$A" "$W/"
python3 packaging/package_check_linux.py "$A" --port "$PORT" > "$L/package-check.log" 2>&1
echo "package check exit $? $(date -Is)" >> "$L/status"
rm -rf "$B"
