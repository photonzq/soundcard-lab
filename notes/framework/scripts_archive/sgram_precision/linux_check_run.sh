#!/bin/sh
# Plan Section 162.6 on the Linux test computer: build.sh --run-checks on an export of the 16-bit levels' commit object
# (core.eol=lf, without notes/), unpacked in <work>/src, with a scratch HOME in <work>/home so that the build folders
# are its own, and the libraries of ~/soundcard-deps/install. The engine's diagnostics, every gateway check program
# (queue_check among them, with the 16-bit join and coding) and the page checks. <work>/logs/status says where it
# stands, <work>/logs/build.log holds the output. Nothing must run from a package meanwhile: some gateway checks publish
# under the real instance's name. Argument: <work> (an absolute path).
W=$1
DEPS="$HOME/soundcard-deps/install"  # the real HOME's libraries, before HOME is pointed at the scratch folder
echo "start $(date -Is)" >> "$W/logs/status"
cd "$W/src" || exit 1
HOME="$W/home" SOUNDCARD_DEPS="$DEPS" nice -n 10 sh build.sh --run-checks > "$W/logs/build.log" 2>&1
echo "build.sh --run-checks exit $? $(date -Is)" >> "$W/logs/status"
