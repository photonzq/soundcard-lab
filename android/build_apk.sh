#!/bin/sh
# Builds the app's APK without Gradle (notes/framework/framework_plan.md, Sections 159.10, 159.23 and 159.24): the
# Java classes with the JDK against the platform's android.jar, d8, aapt2 for the manifest and the pages as assets,
# the JNI bridge with the NDK's clang, the programs' libraries that build_android.sh built, zipalign, and apksigner.
#
#   sh android/build_apk.sh [--app-id ID] [--keystore FILE] [--out FILE] [--debuggable]
#
# --debuggable marks the APK debuggable (aapt2's --debug-mode), so that adb may read the app's own files with
# `run-as <application id>`, the programs' logs and recordings included; a build for the trials only, never the default.
# --app-id is the application id that Android knows the app by: org.soundcardlab, the user's choice (Section 159.24),
# unless another is given. --keystore signs the APK with the key of that keystore, made as Android's own debug keystore
# is (alias androiddebugkey, password android); by default ~/.android/debug.keystore, Android's own place for it, if
# that file exists. Without a keystore the APK comes out aligned but unsigned, and a phone does not install it; the
# script then gives the command that makes the debug keystore. --out is the APK's path, by default
# ~/soundcard-app-build/soundcardlab.apk.
#
# It takes the programs from ~/soundcard-engine-build/android-arm64-release and ~/soundcard-gateway-build/
# android-arm64-release (build_android.sh puts them there), the pages from frontend/web, with the licences that
# packaging/web_licenses.cmake copies into their licenses folder (so cmake must be on the PATH), and works in
# ~/soundcard-app-build. The SDK is $ANDROID_HOME (by default ~/Android/Sdk), the NDK $ANDROID_NDK_HOME or else the
# newest under the SDK; a shell started by ssh for one command does not read ~/.bashrc, so both may need setting.
set -eu

app_id=org.soundcardlab
keystore=""
out=""
debug_mode=""
while [ $# -gt 0 ]; do
    case "$1" in
        --app-id) app_id=${2:-}; shift 2 ;;
        --keystore) keystore=${2:-}; shift 2 ;;
        --out) out=${2:-}; shift 2 ;;
        --debuggable) debug_mode=--debug-mode; shift ;;
        *) echo "build_apk.sh: unknown option $1" >&2; exit 2 ;;
    esac
done
case "$app_id" in
    "" | .* | *. | *..* | *[!A-Za-z0-9_.]* | [0-9_]* | *.[0-9_]*)
        echo "build_apk.sh: --app-id is needed: dotted words, each beginning with a letter, such as" \
             "org.example.soundcardlab" >&2; exit 2 ;;
    *.*) ;;
    *) echo "build_apk.sh: the application id needs two words at least, such as org.soundcardlab" >&2; exit 2 ;;
esac

here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/.." && pwd)
sdk=${ANDROID_HOME:-$HOME/Android/Sdk}
ndk=${ANDROID_NDK_HOME:-$(ls -d "$sdk"/ndk/* 2>/dev/null | sort -V | tail -n 1)}
# The versions of Section 159.10: API 28 the lowest, API 36 the target, with the build tools of that platform.
min_sdk=28
target_sdk=36
tools=$sdk/build-tools/36.0.0
platform=$sdk/platforms/android-36/android.jar
clang=$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin/aarch64-linux-android$min_sdk-clang++
engine_build=$HOME/soundcard-engine-build/android-arm64-release
gateway_build=$HOME/soundcard-gateway-build/android-arm64-release
work=$HOME/soundcard-app-build
[ -n "$out" ] || out=$work/soundcardlab.apk

need() {
    if [ ! -e "$1" ]; then
        echo "build_apk.sh: $2 is missing: $1" >&2
        exit 1
    fi
}
need "$platform" "the platform android-36"
need "$tools/aapt2" "the build tools 36.0.0"
need "$clang" "the NDK's clang for API $min_sdk"
need "$engine_build/libengine.so" "the engine's library (run build_android.sh first)"
need "$gateway_build/libgateway.so" "the gateway's library (run build_android.sh first)"
need "$gateway_build/librecorder.so" "the recorder's library (run build_android.sh first)"
need "$root/frontend/web/index.html" "the pages"
if [ -n "$keystore" ]; then
    need "$keystore" "the keystore"
elif [ -f "$HOME/.android/debug.keystore" ]; then
    keystore=$HOME/.android/debug.keystore
fi

rm -rf "$work/classes" "$work/dex" "$work/assets" "$work/stage" "$work/base.apk" "$work/aligned.apk"
mkdir -p "$work/classes" "$work/dex" "$work/assets" "$work/stage/lib/arm64-v8a"

echo "== the Java classes"
# Java 8's language level, which d8 turns into code for API 28; android.jar takes the JDK's own classes' place.
javac -source 8 -target 8 -bootclasspath "$platform" -encoding UTF-8 -Xlint:-options -d "$work/classes" \
    $(find "$here/src" -name '*.java' | sort)
"$tools/d8" --release --min-api "$min_sdk" --lib "$platform" --output "$work/dex" \
    $(find "$work/classes" -name '*.class' | sort)

echo "== the manifest and the pages"
cp -r "$root/frontend/web" "$work/assets/web"
# Steinberg's ASIO Compatible logo only in a build whose engine offers ASIO drivers, as the computers' packages do (top
# CMakeLists.txt), since Steinberg's usage guidelines bind the logo to ASIO-compatible products (framework_plan.md,
# Section 110.19); the Android engine has no ASIO, so the APK leaves the logo out (the user's choice).
rm -f "$work/assets/web/asio-compatible-logo.png"
# The licences of the program and of what it carries, copied unchanged into the pages' licenses folder with an index,
# which the Settings dialog links and the gateway serves at /static/licenses/ (framework_plan.md, Section 166.8, the
# user's choice). The Android build carries PFFFT: its presets turn ENGINE_PFFFT and GATEWAY_PFFFT on. It carries HDF5
# too: the gateway's Android preset links the static HDF5 that packaging/build_deps_android.sh cross-builds (GATEWAY_HDF5
# and GATEWAY_HDF5_STATIC, framework_plan.md, Section 159.43). zlib's text stays out: that HDF5 links Android's own
# libz.so, which the APK does not carry (WITH_ZLIB, framework_plan.md, Section 159.44).
cmake -DSRC="$root" -DDEST="$work/assets/web/licenses" -DWITH_PFFFT=ON -DWITH_HDF5=ON -DWITH_ZLIB=OFF \
    -P "$root/packaging/web_licenses.cmake"
"$tools/aapt2" link -o "$work/base.apk" -I "$platform" --manifest "$here/AndroidManifest.xml" \
    --min-sdk-version "$min_sdk" --target-sdk-version "$target_sdk" --version-code 1 --version-name dev \
    --rename-manifest-package "$app_id" -A "$work/assets" $debug_mode

echo "== the JNI bridge and the programs' libraries"
# libc++ linked in, as the programs' libraries have it, so that the APK carries no libc++_shared.so; pages of 16 KiB,
# which phones with 16 KiB memory pages need; gateway/src for app_recorder.h, the messages it shares with the gateway.
"$clang" -std=c++17 -O2 -fPIC -shared -Wall -Wextra -static-libstdc++ -Wl,--no-undefined \
    -Wl,-z,max-page-size=16384 -I "$root/gateway/src" -o "$work/stage/lib/arm64-v8a/libscmbridge.so" \
    "$here/jni/scm_bridge.cpp" -ldl
cp "$engine_build/libengine.so" "$gateway_build/libgateway.so" "$gateway_build/librecorder.so" \
    "$work/stage/lib/arm64-v8a/"
cp "$work/dex/classes.dex" "$work/stage/"
(cd "$work/stage" && zip -q -r -D "$work/base.apk" classes.dex lib)  # -D: files only, no folder entries

echo "== aligned and signed"
"$tools/zipalign" -p -f 4 "$work/base.apk" "$work/aligned.apk"
mkdir -p "$(dirname "$out")"
if [ -n "$keystore" ]; then
    "$tools/apksigner" sign --ks "$keystore" --ks-pass pass:android --key-pass pass:android \
        --ks-key-alias androiddebugkey --out "$out" "$work/aligned.apk"
    "$tools/apksigner" verify "$out"
    echo "done: $out ($(wc -c < "$out") bytes), application id $app_id"
else
    cp "$work/aligned.apk" "$out"
    echo "done: $out ($(wc -c < "$out") bytes), application id $app_id, NOT signed: no keystore. Android's debug"
    echo "keystore comes from: keytool -genkeypair -keystore ~/.android/debug.keystore -storepass android" \
         "-alias androiddebugkey -keypass android -keyalg RSA -keysize 2048 -validity 10000" \
         "-dname 'CN=Android Debug,O=Android,C=US'"
fi
unzip -l "$out" | awk '/lib\/arm64-v8a\/|classes\.dex|AndroidManifest\.xml/ {print "   " $1, $4}'
