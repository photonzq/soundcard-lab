#!/bin/bash
# The CivetWeb change (framework_plan.md, Section 168) on the Linux test computer, each step in folders of its own under
# <work>, so that no other build folder of the computer is touched. <work>/tree holds an export of the commit without
# notes/ (made with core.eol=lf), <work>/binary_scan.py the scan beside it.
#   1. Linux: build.sh --run-checks with HOME at <work>/home (the libraries from ~/soundcard-deps/install): the engine's
#      diagnostics, every gateway check program and the page checks.
#   2. The Linux package: packaging/build_package_linux.sh with HOME at <work>/pkghome, whose soundcard-deps links to
#      ~/soundcard-deps, then packaging/package_check_linux.py on the archive. Nothing is installed.
#   3. Android: build_android.sh --checks --build-root <work>/android (HDF5 from ~/soundcard-deps/install-android, the
#      NDK from ~/Android/Sdk).
#   4. binary_scan.py on every gateway and recorder program and library that the three built.
# <work>/logs/status says where it stands. Argument: <work> (an absolute path).
W=$1
L=$W/logs
REAL_HOME=$HOME
mkdir -p "$L" "$W/home" "$W/pkghome" "$W/android"
ln -sfn "$REAL_HOME/soundcard-deps" "$W/pkghome/soundcard-deps"
echo "start $(date -Is)" >> "$L/status"
cd "$W/tree" || exit 1

HOME=$W/home SOUNDCARD_DEPS=$REAL_HOME/soundcard-deps/install nice -n 10 ./build.sh --run-checks > "$L/linux.log" 2>&1
echo "linux build.sh --run-checks exit $? $(date -Is)" >> "$L/status"

HOME=$W/pkghome nice -n 10 sh packaging/build_package_linux.sh > "$L/package-build.log" 2>&1
echo "package build exit $? $(date -Is)" >> "$L/status"
A=$(ls "$W"/pkghome/soundcard-package-build/linux/soundcardlab-*-linux-*.tar.gz 2>/dev/null | head -1)
if [ -f "$A" ]; then
    python3 packaging/package_check_linux.py "$A" > "$L/package-check.log" 2>&1
    echo "package check exit $? $(date -Is)" >> "$L/status"
else
    echo "no package archive" >> "$L/status"
fi

ANDROID_HOME=$REAL_HOME/Android/Sdk ANDROID_NDK_HOME=$REAL_HOME/Android/Sdk/ndk/30.0.16248370 \
    nice -n 10 sh ./build_android.sh --checks --build-root "$W/android" > "$L/android.log" 2>&1
echo "android build_android.sh --checks exit $? $(date -Is)" >> "$L/status"

find "$W/home/soundcard-gateway-build" "$W/pkghome/soundcard-package-build" "$W/android/soundcard-gateway-build" \
    -type f \( -name gateway -o -name recorder -o -name libgateway.so -o -name librecorder.so \) 2>/dev/null \
    | sort | xargs -r python3 "$W/binary_scan.py" > "$L/scan.log" 2>&1
echo "scan exit $? $(date -Is)" >> "$L/status"
echo "done $(date -Is)" >> "$L/status"
