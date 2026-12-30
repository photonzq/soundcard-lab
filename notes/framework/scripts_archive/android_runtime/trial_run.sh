#!/bin/sh
# The trial APK of plan Section 178.9 on the Linux test computer: the export in <work>/tree patched by trial_patch.py
# (with trim_cxx_runtime.sh copied into its android/), then android/build_apk.sh --build --debuggable into a build root
# of its own, HOME pointed at <android-home> (whose soundcard-deps holds HDF5 for the phone), signed with <keystore>, as
# version <number>+<commit>.trial with version code <number>. Nothing is installed. <work>/logs/status says where it is.
#
# With [hidden-static], the third case: the static runtime kept and hidden in each library by --exclude-libs, which
# LDFLAGS gives the CMake builds (CMake takes it into the linker flags when it configures).
#
#   sh trial_run.sh <work> <android-home> <keystore> <number> <commit> [hidden-static]
W=$1
AHOME=$2
KEY=$3
N=$4
C=$5
MODE=${6:-}
REAL=$HOME
L=$W/logs
mkdir -p "$L"
echo "start $(date -Is)" >> "$L/status"
cd "$W/tree" || exit 1
python3 "$W/trial_patch.py" "$W/tree" $MODE >> "$L/status" 2>&1 || { echo "patch failed" >> "$L/status"; exit 1; }
cp "$W/trim_cxx_runtime.sh" "$W/tree/android/trim_cxx_runtime.sh"
export SCM_BUILD_NUMBER="$N" SCM_COMMIT="$C"
if [ "$MODE" = hidden-static ]; then
    export LDFLAGS="-Wl,--exclude-libs,libc++_static.a -Wl,--exclude-libs,libc++abi.a -Wl,--exclude-libs,libunwind.a"
fi
HOME="$AHOME" ANDROID_HOME="$REAL/Android/Sdk" ANDROID_NDK_HOME="$REAL/Android/Sdk/ndk/30.0.16248370" \
    nice -n 10 sh android/build_apk.sh --build --debuggable --build-root "$W/android-root" --keystore "$KEY" \
    --version-code "$N" --version-name "$N+$C.trial${MODE:+-$MODE}" > "$L/android.log" 2>&1
echo "android exit $? $(date -Is)" >> "$L/status"
echo "done $(date -Is)" >> "$L/status"
