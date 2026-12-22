#!/bin/bash
# The calibration fixes (framework_plan.md, Section 130) built and checked on the Linux test computer: the exported
# tree in <work>/src, built with build.sh --run-checks under a scratch HOME (<work>/home, its own build folders), so
# that the user's build folders stay untouched. <work>/logs/status says where it stands; <work>/logs/build.log holds the
# build and every check's output. The paths are fixed before HOME changes, so that none points into the scratch HOME.
#
# Export the tree from the Windows checkout first, with LF line endings (the repository's .gitattributes has
# text=auto, so an archive follows core.eol, which is CRLF on Windows), lay the changed files over it, and start this
# script detached:
#   git -c core.autocrlf=false -c core.eol=lf archive --format=tar HEAD build.sh CMakeLists.txt CMakePresets.json \
#       engine gateway frontend launcher licenses packaging LICENSE BUILDING.md README.md |
#       ssh USER@HOST 'mkdir -p ~/scm-work/calfix/src && tar xf - -C ~/scm-work/calfix/src'
#   tar cf - <changed files> | ssh USER@HOST 'cd ~/scm-work/calfix/src && tar xf - && sed -i "s/\r$//" <changed files>'
#   ssh USER@HOST 'setsid nohup ~/scm-work/calfix/run.sh > /dev/null 2>&1 < /dev/null & disown; exit 0'
# Argument: <work>, ~/scm-work/calfix when left out.
W=${1:-$HOME/scm-work/calfix}
DEPS=$HOME/soundcard-deps/install
L=$W/logs
mkdir -p "$L" "$W/home"
echo "start $(date -Is)" > "$L/status"
cd "$W/src" || exit 1
HOME="$W/home" SOUNDCARD_DEPS="$DEPS" nice -n 10 ./build.sh --run-checks > "$L/build.log" 2>&1
echo "build.sh exit $? $(date -Is)" >> "$L/status"
