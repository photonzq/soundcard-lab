#!/bin/sh
# The check of plan Section 179.5 on the Linux test computer: the export of the prepared commit in <work>/tree built as
# the Linux package (packaging/build_package_linux.sh, its build folder ~/soundcard-package-build/linux made afresh and
# removed after) and unpacked into <work>/pkg without installing it. Then the recorder: its help; --instance 0 and
# --instance x refused; with no engine, instance 1 and instance 2 each find none; with an engine of instance 2 that
# has no audio device (device names that match none, so that it runs without streams and opens no card), instance 2
# finds that engine and says that it has no input stream, while instance 1 still finds none; the engine stopped by
# SIGINT. Each output and exit code goes into <work>/logs/recorder.txt. Then the Android programs and libraries
# compiled (build_android.sh) in a build root of its own, HOME pointed at <android-home>. Nothing is installed.
#
#   sh instance_run.sh <work> <android-home> <build number> <commit>     (absolute paths)
W=$1
AHOME=$2
N=$3
C=$4
REAL=$HOME
L=$W/logs
B=$REAL/soundcard-package-build/linux
mkdir -p "$L"
export SCM_BUILD_NUMBER="$N" SCM_COMMIT="$C"
echo "start $(date -Is)" >> "$L/status"
rm -rf "$B"
cd "$W/tree" || exit 1
nice -n 10 sh packaging/build_package_linux.sh > "$L/package-build.log" 2>&1
echo "package build exit $? $(date -Is)" >> "$L/status"
A=$(ls "$B"/soundcardlab-*-linux-*.tar.gz 2>/dev/null | head -1)
if [ -f "$A" ]; then
    rm -rf "$W/pkg" && mkdir -p "$W/pkg" && tar -xzf "$A" -C "$W/pkg"
    P=$W/pkg/$(ls "$W/pkg")/bin
    R=$W/rec
    mkdir -p "$R"
    T=$L/recorder.txt
    run() {  # the command line, its output and its exit code
        echo "\$ $*" >> "$T"
        "$@" >> "$T" 2>&1
        echo "exit $?" >> "$T"
    }
    "$P/recorder" --help | grep -A3 -- "--instance K" > "$L/recorder-help.txt" 2>&1
    run "$P/recorder" --instance 0 --seconds 1 --dir "$R"
    run "$P/recorder" --instance x --seconds 1 --dir "$R"
    run "$P/recorder" --seconds 1 --dir "$R" --name no-engine-1
    run "$P/recorder" --instance 2 --seconds 1 --dir "$R" --name no-engine-2
    "$P/engine" --instance 2 --capture-device no-such-device-zz --render-device no-such-device-zz \
        > "$L/engine2.txt" 2>&1 &
    E=$!
    sleep 3
    run "$P/recorder" --instance 2 --seconds 1 --dir "$R" --name engine-2
    run "$P/recorder" --seconds 1 --dir "$R" --name engine-1
    kill -INT "$E"
    wait "$E"
    echo "engine of instance 2 exit $?" >> "$T"
else
    echo "no package" >> "$L/status"
fi
rm -rf "$B"
cd "$W/tree" || exit 1
HOME="$AHOME" ANDROID_HOME="$REAL/Android/Sdk" ANDROID_NDK_HOME="$REAL/Android/Sdk/ndk/30.0.16248370" \
    nice -n 10 sh build_android.sh --build-root "$W/android-root" > "$L/android.log" 2>&1
echo "android exit $? $(date -Is)" >> "$L/status"
echo "done $(date -Is)" >> "$L/status"
