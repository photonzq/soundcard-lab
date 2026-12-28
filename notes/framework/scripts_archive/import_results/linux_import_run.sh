#!/bin/sh
# The import of FRD, CSV and ZMA files (plan Section 169) on the Linux test computer, one step after another in an
# export of the commit (<work>/tree, made with core.eol=lf, without notes/):
#   1. build.sh --run-checks with a scratch HOME (<work>/home) and the real HOME's libraries: the engine's diagnostics,
#      every gateway check program (impedance_check's Section 9 among them) and the page checks (fra_import_check.js);
#   2. the runnable package by linux_package_run.sh (copied beside this script into <work>): build, package check, and
#      installed as current when both pass;
#   3. the Android APK: android/build_apk.sh --build --debuggable with its build folders under <work>/android-root, HOME
#      pointed at <android-home>, the folder whose soundcard-deps/install-android holds HDF5 for the phone, and signed
#      with <keystore>, the debug key of the app already on the phone, so that it installs over it.
# Nothing may run from a package meanwhile: some gateway checks and the package check publish under the real instance's
# name. <work>/logs/status says where it stands; each step's output is in <work>/logs.
#   sh linux_import_run.sh <work> <short hash> <android-home> <keystore>     (absolute paths)
W=$1
H=$2
AHOME=$3
KEY=$4
REAL=$HOME  # the real HOME, before any step points HOME elsewhere
L=$W/logs
mkdir -p "$L"
echo "start $(date -Is)" >> "$L/status"

cd "$W/tree" || exit 1
HOME="$W/home" SOUNDCARD_DEPS="$REAL/soundcard-deps/install" nice -n 10 sh build.sh --run-checks \
    > "$L/build-checks.log" 2>&1
echo "build.sh --run-checks exit $? $(date -Is)" >> "$L/status"

bash "$W/linux_package_run.sh" "$W" "$H"
echo "package run exit $? $(date -Is)" >> "$L/status"

cd "$W/tree" || exit 1
HOME="$AHOME" ANDROID_HOME="$REAL/Android/Sdk" ANDROID_NDK_HOME="$REAL/Android/Sdk/ndk/30.0.16248370" \
    nice -n 10 sh android/build_apk.sh --build --debuggable --build-root "$W/android-root" --keystore "$KEY" \
    > "$L/android.log" 2>&1
echo "android exit $? $(date -Is)" >> "$L/status"
echo "done $(date -Is)" >> "$L/status"
