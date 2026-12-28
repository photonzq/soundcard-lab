#!/bin/sh
# Every package the Linux test computer builds, at one commit (the user's "build all pkgs" after the dB conversion's
# push), in an export of that commit made from the computer's bare repository (<work>/tree, core.eol=lf, without
# notes/), one step after another:
#   1. the runnable GCC package by linux_package_run.sh (beside this script in <work>): build, package check, and
#      installed as current when both pass;
#   2. the LLVM package by packaging/build_llvm_linux.sh --fresh: the clang libraries reused, the linux-clang-release
#      build folders configured afresh for this export, every check that needs no sound card, the package and its check;
#   3. the Android APK: android/build_apk.sh --build --debuggable with its build folders under <work>/android-root, HOME
#      pointed at <android-home>, whose soundcard-deps/install-android holds HDF5 for the phone, signed with
#      <keystore>, the debug key of the app already on the phone, so that it installs over it.
# Nothing may run from a package meanwhile: the package checks publish under the real instance's name.
# <work>/logs/status says where it stands; each step's output is in <work>/logs.
#
#   sh linux_all_packages.sh <work> <short hash> <android-home> <keystore>     (absolute paths)
W=$1
H=$2
AHOME=$3
KEY=$4
REAL=$HOME  # the real HOME, before a step points HOME elsewhere
L=$W/logs
mkdir -p "$L"
echo "start $(date -Is)" >> "$L/status"

bash "$W/linux_package_run.sh" "$W" "$H"
echo "gcc package run exit $? $(date -Is)" >> "$L/status"

cd "$W/tree" || exit 1
nice -n 10 sh packaging/build_llvm_linux.sh --fresh --logs "$L/llvm" > "$L/llvm.log" 2>&1
echo "llvm build, checks, package and package check exit $? $(date -Is)" >> "$L/status"

cd "$W/tree" || exit 1
HOME="$AHOME" ANDROID_HOME="$REAL/Android/Sdk" ANDROID_NDK_HOME="$REAL/Android/Sdk/ndk/30.0.16248370" \
    nice -n 10 sh android/build_apk.sh --build --debuggable --build-root "$W/android-root" --keystore "$KEY" \
    > "$L/android.log" 2>&1
echo "android exit $? $(date -Is)" >> "$L/status"
echo "done $(date -Is)" >> "$L/status"
