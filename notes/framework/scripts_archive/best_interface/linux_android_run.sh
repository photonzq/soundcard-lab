#!/bin/sh
# Plan 185.14 on the Linux test computer: the Android build of the tree in <work>/src with android/build_apk.sh --build
# --debuggable (the engine and the gateway for the phone with the NDK's clang, then the APK), its build folders under
# <work>/android-root, so that a second run rebuilds only what changed, HOME pointed at <android-home>, whose
# soundcard-deps holds HDF5 for the phone, signed with <keystore>. The compiler's warnings of the run are counted.
# Nothing is installed on a phone. <work>/logs/status says where it stands; the log is <work>/logs/android-<label>.log.
#   sh linux_android_run.sh <work> <android-home> <keystore> <label>     (absolute paths)
W=$1
AHOME=$2
KEY=$3
LABEL=$4
REAL=$HOME  # the real HOME, whose Android SDK the build takes, before HOME is pointed elsewhere
L="$W/logs/android-$LABEL.log"
mkdir -p "$W/logs"
echo "$LABEL: start $(date -Is)" >> "$W/logs/status"
cd "$W/src" || exit 1
HOME="$AHOME" ANDROID_HOME="$REAL/Android/Sdk" ANDROID_NDK_HOME="$REAL/Android/Sdk/ndk/30.0.16248370" \
    nice -n 19 sh android/build_apk.sh --build --debuggable --build-root "$W/android-root" --keystore "$KEY" \
    > "$L" 2>&1
echo "$LABEL: android exit $? $(date -Is)" >> "$W/logs/status"
echo "$LABEL: compiler warnings: $(grep -c 'warning:' "$L")" >> "$W/logs/status"
