#!/bin/bash
# The automatic refinement's branch built and checked on the Linux test computer (framework_plan.md, Section 108.10):
# a release build of an exported tree with build.sh --run-checks (the engine diagnostics, the gateway's check programs
# and the page checks), in a scratch HOME so that the user's builds stay untouched. The summary of its log is
# research_records/auto_refinement/linux_build_checks.txt, the work folder's paths written as <work> and ~.
#
# Export the tree from the Windows checkout first, with LF line endings (the repository's .gitattributes has
# text=auto, so an archive follows core.eol, which is CRLF on Windows), and start this script detached:
#   git -c core.autocrlf=false -c core.eol=lf archive --format=tar HEAD build.sh CMakeLists.txt CMakePresets.json \
#       engine gateway frontend launcher licenses packaging LICENSE BUILDING.md README.md |
#       ssh USER@HOST 'mkdir -p ~/scm-work/auto-refine/src ~/scm-work/auto-refine/home &&
#                      tar xf - -C ~/scm-work/auto-refine/src'
#   ssh USER@HOST 'setsid nohup bash linux_build_run.sh > /dev/null 2>&1 < /dev/null & disown; exit 0'
# Check that no engine, gateway or build runs there first (pgrep -x engine, gateway, ninja). The work folder is removed
# after the run.
W=$HOME/scm-work/auto-refine
export SOUNDCARD_DEPS=$HOME/soundcard-deps/install
export HOME=$W/home XDG_RUNTIME_DIR=/run/user/$(id -u)
cd "$W/src" || exit 1
date > "$W/started"
bash build.sh --run-checks > "$W/build.log" 2>&1
echo "exit $?" > "$W/status"
date >> "$W/status"
