#!/bin/sh
# The verification build of plan Section 178.10 on the Linux test computer: the export of the prepared commit in
# <work>/tree, built as it is with android/build_apk.sh --build --debuggable into a build root of its own, HOME pointed
# at <android-home> (whose soundcard-deps holds HDF5 for the phone), signed with <keystore>, as version
# <number>+<commit> with version code <number>. Nothing is installed. <work>/logs/status says where it is.
#
#   sh default_run.sh <work> <android-home> <keystore> <number> <commit>
W=$1
AHOME=$2
KEY=$3
N=$4
C=$5
REAL=$HOME
L=$W/logs
mkdir -p "$L"
echo "start $(date -Is)" >> "$L/status"
cd "$W/tree" || exit 1
export SCM_BUILD_NUMBER="$N" SCM_COMMIT="$C"
HOME="$AHOME" ANDROID_HOME="$REAL/Android/Sdk" ANDROID_NDK_HOME="$REAL/Android/Sdk/ndk/30.0.16248370" \
    nice -n 10 sh android/build_apk.sh --build --debuggable --build-root "$W/android-root" --keystore "$KEY" \
    --version-code "$N" --version-name "$N+$C" > "$L/android.log" 2>&1
echo "android exit $? $(date -Is)" >> "$L/status"
echo "done $(date -Is)" >> "$L/status"
