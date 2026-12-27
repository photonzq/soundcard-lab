#!/bin/bash
# The merge of android-port into main (framework_plan.md, Section 159.48) built and checked on the Linux test computer
# from an export of the prepared commit: the Linux release build with build.sh --run-checks (the engine's diagnostics,
# the gateway's check programs and the page checks), then the Android build (build_android.sh --checks) and its APK
# (android/build_apk.sh --debuggable), each in a scratch HOME of its own, so that the user's and the other sessions'
# builds stay untouched. The Linux build takes the computer's static libraries through SOUNDCARD_DEPS; the Android
# build takes a copy of an HDF5 for the phone that packaging/build_deps_android.sh made (the first argument, a folder
# install-android), and the SDK through ANDROID_HOME. One status line per step goes to $W/status, the logs to
# $W/linux.log, $W/android.log and $W/apk.log.
#
# Export the tree first, with LF line endings (the repository's .gitattributes has text=auto, so an archive follows
# core.eol, which is CRLF on Windows), into $W/src, and start this script detached:
#   git -c core.autocrlf=false -c core.eol=lf archive --format=tar <commit> <top-level paths but notes> |
#       ssh USER@HOST 'mkdir -p ~/scm-work/merge/src && tar xf - -C ~/scm-work/merge/src'
#   ssh USER@HOST 'setsid nohup bash ~/scm-work/merge/merge_build_run.sh <install-android> > /dev/null 2>&1 < /dev/null &'
# Check first that no engine, gateway or build runs there (pgrep -x engine, gateway, ninja).
HDF5_FROM=$1
REAL=$HOME
W=$REAL/scm-work/merge
export XDG_RUNTIME_DIR=/run/user/$(id -u)
: > "$W/status"
note() { echo "$(date '+%H:%M:%S') $*" >> "$W/status"; }

note "linux start"
(export HOME=$W/linux-home SOUNDCARD_DEPS=$REAL/soundcard-deps/install
 mkdir -p "$HOME" && cd "$W/src" && nice -n 10 bash build.sh --run-checks) > "$W/linux.log" 2>&1
note "linux exit $?"

note "android start"
mkdir -p "$W/android-home/soundcard-deps"
rm -rf "$W/android-home/soundcard-deps/install-android"
cp -a "$HDF5_FROM" "$W/android-home/soundcard-deps/install-android"
(export HOME=$W/android-home ANDROID_HOME=$REAL/Android/Sdk
 cd "$W/src" && nice -n 10 ./build_android.sh --checks) > "$W/android.log" 2>&1
note "android exit $?"
(export HOME=$W/android-home ANDROID_HOME=$REAL/Android/Sdk
 cd "$W/src" && nice -n 10 sh android/build_apk.sh --debuggable) > "$W/apk.log" 2>&1
note "apk exit $?"
note "done"
