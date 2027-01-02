#!/bin/sh
# Plan 185.14 on the Linux test computer while a copy of the program runs there: build.sh --checks (the programs and
# every check program built, none run, since some gateway checks publish under the running instance's name) on the
# export in <work>/src (linux_export.py) with a scratch HOME in <work>/home, at the lowest priority, then the checks
# that open no engine or gateway: device_rank_check (the rating of interfaces), correlation_check (with a stand-in for
# the engine, and the table kept on the host in a file of its own; Section 185.17) and layout_check.py (layout_dump
# against scm_client/layout.py). <work>/logs/status says where it stands. Argument: <work> (an absolute path).
W=$1
DEPS="$HOME/soundcard-deps/install"  # the real HOME's libraries and Python, before HOME is pointed elsewhere
PY="$HOME/anaconda3/bin/python3"
mkdir -p "$W/logs" "$W/home"
echo "start $(date -Is)" > "$W/logs/status"
cd "$W/src" || exit 1
HOME="$W/home" SOUNDCARD_DEPS="$DEPS" nice -n 19 sh build.sh --checks > "$W/logs/build.log" 2>&1
echo "build.sh --checks exit $? $(date -Is)" >> "$W/logs/status"
echo "compiler warnings: $(grep -c 'warning:' "$W/logs/build.log")" >> "$W/logs/status"
B="$W/home/soundcard-engine-build/linux-release"
"$B/device_rank_check" > "$W/logs/device_rank_check.log" 2>&1
echo "device_rank_check exit $?" >> "$W/logs/status"
G="$W/home/soundcard-gateway-build/linux-release"
"$G/correlation_check" > "$W/logs/correlation_check.log" 2>&1
echo "correlation_check exit $?" >> "$W/logs/status"
"$PY" frontend/checks/layout_check.py "$B/layout_dump" > "$W/logs/layout_check.log" 2>&1
echo "layout_check exit $? $(date -Is)" >> "$W/logs/status"
