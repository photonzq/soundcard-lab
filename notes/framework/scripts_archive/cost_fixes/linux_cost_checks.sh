#!/bin/bash
# The full checks of plan Section 137's final tree (the branch rebased on main, with the reviewed tolerance) on the
# Linux test computer: build.sh --run-checks in <base>/tree, exported with core.eol=lf, with a scratch HOME.
# <base>/status says where it stands; the output goes to <base>/checks.log. Written on that computer as run.sh with
# <base> ~/scm-work/costfix2; the same steps here with the base as the argument.
base=${1:-$HOME/scm-work/costfix2}
deps=${SOUNDCARD_DEPS:-$HOME/soundcard-deps/install}  # read before HOME is pointed at the scratch folder
cd "$base/tree" || exit 1
echo "start $(date -Is)" > "$base/status"
HOME="$base/home" SOUNDCARD_DEPS="$deps" nice -n 10 ./build.sh --run-checks > "$base/checks.log" 2>&1
echo "build.sh exit $? $(date -Is)" >> "$base/status"
