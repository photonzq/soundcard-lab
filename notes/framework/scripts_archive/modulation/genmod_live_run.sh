#!/bin/bash
# The modulation's live check (frontend/checks/genmod_live_check.py; framework_plan.md, Section 105) on the Linux test
# computer, as run for the plan: a release build of an exported tree in a scratch HOME, so that the user's builds stay
# untouched, then the check on the E2x2 twice, with the analog loop asked for on output 1 and with output 5's digital
# loop standing in for it. The build's log, the check's two logs and its lines (--save) go to the work folder;
# live_records.py copies them into the plan's records with the paths replaced.
#
# Export the tree from the Windows checkout first, with LF line endings (the repository's .gitattributes has
# text=auto, so an archive follows core.eol, which is CRLF on Windows):
#   git -c core.autocrlf=false -c core.eol=lf archive --format=tar HEAD |
#       ssh USER@HOST 'mkdir -p ~/scm-work/genmod-live/src && tar xf - -C ~/scm-work/genmod-live/src'
# Then on the test computer:  bash genmod_live_run.sh ~/scm-work/genmod-live
# (SOUNDCARD_DEPS: the libraries' install folder, ~/soundcard-deps/install by default; PY: the Python with NumPy and
# SciPy, ~/anaconda3/bin/python3 by default.)
set -u
W=$(cd "$1" && pwd) || exit 1
if pgrep -x engine > /dev/null || pgrep -x gateway > /dev/null; then
    echo "an engine or a gateway runs: the check starts its own engine and gateway; not started"
    exit 2
fi
DEPS=${SOUNDCARD_DEPS:-$HOME/soundcard-deps/install}
PY=${PY:-$HOME/anaconda3/bin/python3}
export HOME=$W/home XDG_RUNTIME_DIR=/run/user/$(id -u) SOUNDCARD_DEPS=$DEPS
mkdir -p "$HOME"
cd "$W/src" || exit 1
bash build.sh > "$W/build.log" 2>&1 || { echo "the build failed; see $W/build.log"; exit 1; }
"$PY" -u frontend/checks/genmod_live_check.py --save "$W/genmod_live.json" > "$W/check_default.log" 2>&1
a=$?
sleep 3
"$PY" -u frontend/checks/genmod_live_check.py --analog-loop 5 > "$W/check_loop5.log" 2>&1
b=$?
echo "exit codes: $a (the analog loop asked for on output 1), $b (output 5's digital loop as the analog loop)"
