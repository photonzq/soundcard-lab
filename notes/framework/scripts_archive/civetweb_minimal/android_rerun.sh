#!/bin/bash
# The Android step of linux_android_run.sh again, after build_android.sh found no HDF5 for Android under the real home
# folder: the Android work keeps its libraries under its own home folders. HOME is <work>/ahome, whose soundcard-deps
# links to the one under ~/scm-work/android-port/app-home (only read), and the build goes to <work>/android as before;
# then binary_scan.py on the Android gateway and recorder, programs and libraries. Appends to <work>/logs/status.
# Argument: <work> (an absolute path).
W=$1
L=$W/logs
REAL_HOME=$HOME
mkdir -p "$W/ahome" "$W/android"
ln -sfn "$REAL_HOME/scm-work/android-port/app-home/soundcard-deps" "$W/ahome/soundcard-deps"
echo "android rerun start $(date -Is)" >> "$L/status"
cd "$W/tree" || exit 1
HOME=$W/ahome ANDROID_HOME=$REAL_HOME/Android/Sdk ANDROID_NDK_HOME=$REAL_HOME/Android/Sdk/ndk/30.0.16248370 \
    nice -n 10 sh ./build_android.sh --checks --build-root "$W/android" > "$L/android2.log" 2>&1
echo "android build_android.sh --checks exit $? $(date -Is)" >> "$L/status"
find "$W/android/soundcard-gateway-build" -type f \
    \( -name gateway -o -name recorder -o -name libgateway.so -o -name librecorder.so \) 2>/dev/null \
    | sort | xargs -r python3 "$W/binary_scan.py" > "$L/scan-android.log" 2>&1
echo "android scan exit $? $(date -Is)" >> "$L/status"
echo "android done $(date -Is)" >> "$L/status"
