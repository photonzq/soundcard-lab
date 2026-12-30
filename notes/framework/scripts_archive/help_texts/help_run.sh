#!/bin/sh
# The check of plan Section 179 on the Linux test computer: the export of the prepared commit in <work>/tree built as
# the Linux package (packaging/build_package_linux.sh, its build folder ~/soundcard-package-build/linux made afresh and
# removed after), unpacked into <work>/pkg without installing it, and each program's --help and -h written into
# <work>/logs with its exit code; an unknown option's exit code too. Then the Android programs and libraries compiled
# (build_android.sh) in a build root of its own, HOME pointed at <android-home> (whose soundcard-deps holds HDF5 for
# the phone). Nothing is installed. <work>/logs/status says where it stands.
#
#   sh help_run.sh <work> <android-home> <build number> <commit>     (absolute paths)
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
    P=$W/pkg/$(ls "$W/pkg")
    for prog in soundcardlab bin/engine bin/gateway bin/recorder; do
        name=$(basename "$prog")
        "$P/$prog" --help > "$L/help-$name.txt" 2>&1
        echo "$prog --help exit $?" >> "$L/status"
        "$P/$prog" -h > "$L/h-$name.txt" 2>&1
        echo "$prog -h exit $?" >> "$L/status"
        "$P/$prog" --no-such-option > "$L/bad-$name.txt" 2>&1
        echo "$prog --no-such-option exit $?" >> "$L/status"
    done
else
    echo "no package" >> "$L/status"
fi
rm -rf "$B"
cd "$W/tree" || exit 1
HOME="$AHOME" ANDROID_HOME="$REAL/Android/Sdk" ANDROID_NDK_HOME="$REAL/Android/Sdk/ndk/30.0.16248370" \
    nice -n 10 sh build_android.sh --build-root "$W/android-root" > "$L/android.log" 2>&1
echo "android exit $? $(date -Is)" >> "$L/status"
echo "done $(date -Is)" >> "$L/status"
