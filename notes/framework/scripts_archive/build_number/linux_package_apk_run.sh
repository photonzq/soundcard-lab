#!/bin/sh
# The package and the APK of one commit on the Linux test computer with its build number and commit given (plan Section
# 38.12): an export of the commit in <work>/tree (core.eol=lf, without notes/) is no repository, so SCM_BUILD_NUMBER and
# SCM_COMMIT carry the pair into both builds. The package: packaging/build_package_linux.sh with a fresh
# ~/soundcard-package-build/linux (removed after), packaging/package_check_linux.py, and when both pass the package
# installed as ~/soundcardlab-release/<the archive's own name>, with its .tar.gz, and current pointed to it. The APK:
# android/build_apk.sh --build --debuggable, its build folders under <work>/android-root, HOME pointed at <android-home>
# (whose soundcard-deps holds HDF5 for the phone), signed with <keystore>. <work>/logs/status says where it stands.
#   sh linux_package_apk_run.sh <work> <build number> <commit> <android-home> <keystore>     (absolute paths)
W=$1
N=$2
C=$3
AHOME=$4
KEY=$5
REAL=$HOME  # the real HOME, before the APK's step points HOME elsewhere
L=$W/logs
B=$REAL/soundcard-package-build/linux
R=$REAL/soundcardlab-release
mkdir -p "$L"
export SCM_BUILD_NUMBER="$N" SCM_COMMIT="$C"
echo "start $(date -Is), build $N+$C" >> "$L/status"

rm -rf "$B"
cd "$W/tree" || exit 1
nice -n 10 sh packaging/build_package_linux.sh > "$L/package-build.log" 2>&1
echo "package build exit $? $(date -Is)" >> "$L/status"
A=$(ls "$B"/soundcardlab-*-linux-*.tar.gz 2>/dev/null | head -1)
if [ -f "$A" ]; then
    python3 packaging/package_check_linux.py "$A" > "$L/package-check.log" 2>&1
    CHECKED=$?
    echo "package check exit $CHECKED $(date -Is)" >> "$L/status"
    if [ "$CHECKED" -eq 0 ]; then
        NAME=$(basename "$A" .tar.gz)
        rm -rf "$R/$NAME.tmp" && mkdir -p "$R/$NAME.tmp" && tar -xzf "$A" -C "$R/$NAME.tmp"
        TOP=$(ls "$R/$NAME.tmp")
        rm -rf "$R/$NAME"
        mv "$R/$NAME.tmp/$TOP" "$R/$NAME" && rmdir "$R/$NAME.tmp"
        cp "$A" "$R/$NAME.tar.gz"
        ln -sfn "$R/$NAME" "$R/current"
        echo "installed $NAME, current -> it; VERSION: $(cat "$R/$NAME/VERSION") $(date -Is)" >> "$L/status"
    else
        echo "package check failed: not installed, current left as it was" >> "$L/status"
    fi
else
    echo "no package: not installed" >> "$L/status"
fi
rm -rf "$B"

cd "$W/tree" || exit 1
HOME="$AHOME" ANDROID_HOME="$REAL/Android/Sdk" ANDROID_NDK_HOME="$REAL/Android/Sdk/ndk/30.0.16248370" \
    nice -n 10 sh android/build_apk.sh --build --debuggable --build-root "$W/android-root" --keystore "$KEY" \
    > "$L/android.log" 2>&1
echo "android exit $? $(date -Is)" >> "$L/status"
echo "done $(date -Is)" >> "$L/status"
