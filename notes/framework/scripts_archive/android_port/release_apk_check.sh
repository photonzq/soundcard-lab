#!/bin/bash
# The release option of android/build_apk.sh checked on the Linux test computer (framework_plan.md, Section 159.53),
# from an export of the tree in $W/src, in a scratch HOME with a copy of an HDF5 for the phone (the first argument, an
# install-android folder): a trial build with --build, --release refused in a tree without git and no --version-code,
# a release with --version-code, --release with --debuggable refused, and the version code read from git in a
# repository made of the export. Each APK is read back: its size, whether it is debuggable, its version code, and
# whether its libraries keep a symbol table or debug sections. One status line per step goes to $W/status.
#
#   git -c core.autocrlf=false -c core.eol=lf archive --format=tar <commit> <top-level paths but notes> |
#       ssh USER@HOST 'mkdir -p ~/scm-work/release-apk/src && tar xf - -C ~/scm-work/release-apk/src'
#   ssh USER@HOST 'setsid nohup bash ~/scm-work/release-apk/release_apk_check.sh <install-android> > /dev/null 2>&1 &'
HDF5_FROM=$1
REAL=$HOME
W=$REAL/scm-work/release-apk
export HOME=$W/home ANDROID_HOME=$REAL/Android/Sdk
S=$(ls -d "$ANDROID_HOME"/ndk/*/toolchains/llvm/prebuilt/linux-x86_64/bin | sort -V | tail -n 1)
AAPT2=$(ls -d "$ANDROID_HOME"/build-tools/36.* | sort -V | tail -n 1)/aapt2
: > "$W/status"
note() { echo "$(date '+%H:%M:%S') $*" >> "$W/status"; }
describe() {  # apk, label
    local d; d=$(mktemp -d)
    unzip -q -o "$1" 'lib/arm64-v8a/*' -d "$d"
    local dbg; dbg=$("$AAPT2" dump badging "$1" | grep -c "application-debuggable")
    local code; code=$("$AAPT2" dump badging "$1" | sed -n "s/.*versionCode='\([0-9]*\)'.*/\1/p")
    note "$2: $(stat -c%s "$1") bytes, debuggable $dbg, version code $code"
    for f in "$d"/lib/arm64-v8a/*.so; do
        local secs; secs=$("$S/llvm-readelf" -S "$f" | grep -c -E '\.symtab|\.debug_')
        note "   $(basename "$f") $(stat -c%s "$f") bytes, .symtab/.debug_ sections $secs"
    done
    rm -rf "$d"
}
mkdir -p "$HOME/soundcard-deps"
cp -a "$HDF5_FROM" "$HOME/soundcard-deps/install-android"
cd "$W/src" || exit 1

note "trial --build"
sh android/build_apk.sh --build > "$W/trial.log" 2>&1; note "trial exit $?"
describe "$HOME/soundcard-app-build/soundcardlab.apk" trial
note "   symbols folder: $(ls "$HOME/soundcard-app-build/soundcardlab.symbols" | tr '\n' ' ')"

sh android/build_apk.sh --release > "$W/release-nogit.log" 2>&1; note "release without git or --version-code: exit $?"
tail -1 "$W/release-nogit.log" >> "$W/status"

sh android/build_apk.sh --release --version-code 1234 --out "$HOME/soundcard-app-build/release.apk" \
    > "$W/release.log" 2>&1; note "release --version-code 1234: exit $?"
describe "$HOME/soundcard-app-build/release.apk" release
note "   symbols folder: $(ls "$HOME/soundcard-app-build/release.symbols" | tr '\n' ' ')"

sh android/build_apk.sh --release --debuggable > "$W/both.log" 2>&1; note "release with debuggable: exit $?"
tail -1 "$W/both.log" >> "$W/status"

git init -q . && git add -A && git -c user.name=check -c user.email=check@invalid commit -q -m check
sh android/build_apk.sh --out "$HOME/soundcard-app-build/git.apk" > "$W/git.log" 2>&1; note "trial in a repository: exit $?"
describe "$HOME/soundcard-app-build/git.apk" "trial from git (one commit)"
note done
