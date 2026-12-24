#!/bin/sh
# The checks of plan Section 148 that can run on the Linux test computer while a copy of the program is in use there:
# none starts an engine or a gateway on a device, publishes a directory under a real instance's name, or holds a port
# outside 31000 to 55000. The export of the branch in W/tree (core.eol=lf) is built with build.sh --checks (programs
# and checks, none run) at the lowest priority in a scratch HOME, W/home, against the dependency folder D; then:
# platform_checks (the instances' directory names), port_search_check, lockin_disk_check and meters_log_check (two
# instances in one data folder, in temporary folders), options_check.py (options refused or taken, no program
# started), and parent_check_linux.cpp against the running launcher's engine (reads /proc and the directories only).
# Logs and a status file in L.
# Usage: linux_safe_checks.sh W D L   (absolute paths: HOME is changed below)
W=$1
D=$2
L=$3
mkdir -p "$L"
echo "start $(date -Is)" > "$L/status"
cd "$W/tree" || exit 1
HOME="$W/home" SOUNDCARD_DEPS="$D" nice -n 19 ./build.sh --checks --deps "$D" > "$L/build.log" 2>&1
echo "build exit $? $(date -Is)" >> "$L/status"
E="$W/home/soundcard-engine-build/linux-release"
G="$W/home/soundcard-gateway-build/linux-release"
for c in "$(find "$E" -name platform_checks -type f | head -1)" "$G/port_search_check" "$G/lockin_disk_check" \
         "$G/meters_log_check"; do
    n=$(basename "$c")
    "$c" > "$L/$n.log" 2>&1
    echo "$n exit $? ($(tail -1 "$L/$n.log"))" >> "$L/status"
done
# the launcher alone, for options_check.py's launcher part (its options end before anything starts)
g++ -std=c++20 -O1 -I"$W/tree/engine/src" "$W/tree/launcher/launcher.cpp" "$W/tree/engine/src/engine_dir.cpp" \
    "$W/tree/engine/src/platform_posix.cpp" "$W/tree/engine/src/shm_posix.cpp" -o "$W/soundcardlab" -lpthread -lrt \
    > "$L/launcher-compile.log" 2>&1
echo "launcher compile exit $?" >> "$L/status"
python3 "$W/tree/frontend/checks/options_check.py" --engine "$E/engine" --gateway "$G/gateway" \
    --launcher "$W/soundcardlab" > "$L/options_check.log" 2>&1
echo "options_check exit $? ($(tail -1 "$L/options_check.log"))" >> "$L/status"
g++ -std=c++20 -O1 -Dmain=launcher_main -I"$W/tree/launcher" -I"$W/tree/engine/src" "$W/parent_check_linux.cpp" \
    "$W/tree/engine/src/engine_dir.cpp" "$W/tree/engine/src/platform_posix.cpp" "$W/tree/engine/src/shm_posix.cpp" \
    -o "$W/parent_check" -lpthread -lrt > "$L/parent-compile.log" 2>&1
echo "parent_check compile exit $?" >> "$L/status"
launcher=$(pgrep -x soundcardlab | head -1)
engine=$(pgrep -x -P "$launcher" engine | head -1)
"$W/parent_check" "$engine" "$launcher" > "$L/parent_check.log" 2>&1
echo "parent_check exit $? (engine $engine, launcher $launcher; $(tail -1 "$L/parent_check.log"))" >> "$L/status"
grep -c "warning:" "$L/build.log" | sed 's/^/build warnings: /' >> "$L/status"
echo "end $(date -Is)" >> "$L/status"
