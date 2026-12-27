#!/bin/sh
# Builds the app's APK without Gradle (notes/framework/framework_plan.md, Sections 159.10, 159.23, 159.24 and 159.45):
# the Java classes with the JDK against the platform's android.jar, d8, aapt2 for the manifest and the pages as assets,
# the JNI bridge with the NDK's clang, the programs' libraries that build_android.sh built, zipalign, and apksigner.
#
#   sh android/build_apk.sh [--build] [--build-root DIR] [--app-id ID] [--keystore FILE] [--out FILE]
#                           [--version-name NAME] [--debuggable]
#
# --build runs build_android.sh first, with the same build root, so that one command builds the libraries and the APK.
# Without it, the libraries must be in the build folders already, and they must come from this tree: build_android.sh
# writes the source stamp of the tree it built beside them (packaging/android_source_stamp.sh), and this script stops
# when that stamp is not its own tree's, so that an APK never mixes two trees.
# --build-root is the folder under which the build folders lie, as build_android.sh takes it: the programs come from
# DIR/soundcard-engine-build/android-arm64-release and DIR/soundcard-gateway-build/android-arm64-release, and the APK
# is made in DIR/soundcard-app-build; DIR is $HOME by default.
# --debuggable marks the APK debuggable (aapt2's --debug-mode), so that adb may read the app's own files with
# `run-as <application id>`, the programs' logs and recordings included; a build for the trials only, never the default.
# --app-id is the application id that Android knows the app by: org.soundcardlab, the user's choice (Section 159.24),
# unless another is given. --keystore signs the APK with the key of that keystore, made as Android's own debug keystore
# is (alias androiddebugkey, password android); by default ~/.android/debug.keystore, Android's own place for it, which
# this script makes with the JDK's keytool where it is missing, as Android's own tools do. An APK signed with one key
# does not install over the app signed with another, so a new key means uninstalling the app first, its data with it.
# --out is the APK's path, by default DIR/soundcard-app-build/soundcardlab.apk. --version-name is the version the app
# shows: by default the tree's git commit (with "-modified" when the tree differs from it), or the source stamp where
# the tree is no repository.
#
# The pages come from frontend/web, with the licences that packaging/web_licenses.cmake copies into their licenses
# folder. The SDK is $ANDROID_HOME (by default ~/Android/Sdk), with the newest build tools of 36.x; the NDK is
# $ANDROID_NDK_HOME or else the newest under the SDK; a shell started by ssh for one command does not read ~/.bashrc,
# so both may need setting. Each tool the script needs is checked first, with the package that holds it.
set -eu

app_id=org.soundcardlab
keystore=""
out=""
debug_mode=""
build_first=0
build_root=$HOME
version_name=""
fail() { echo "build_apk.sh: $1" >&2; exit 1; }
while [ $# -gt 0 ]; do
    case "$1" in
        --build) build_first=1; shift ;;
        --build-root) [ $# -ge 2 ] && [ -n "$2" ] || fail "--build-root needs a folder"; build_root=$2; shift 2 ;;
        --app-id) app_id=${2:-}; shift 2 ;;
        --keystore) keystore=${2:-}; shift 2 ;;
        --out) out=${2:-}; shift 2 ;;
        --version-name) [ $# -ge 2 ] && [ -n "$2" ] || fail "--version-name needs a name"; version_name=$2; shift 2 ;;
        --debuggable) debug_mode=--debug-mode; shift ;;
        -h|--help) sed -n '2,/^set -eu$/p' "$0" | sed '$d' | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "build_apk.sh: unknown option $1 (--help lists them)" >&2; exit 2 ;;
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

# ---- the tools, each with the package that holds it -----------------------------------------------------------------
tool_check() {  # command, package
    command -v "$1" >/dev/null 2>&1 || fail "$1 was not found: install it (Ubuntu and Debian: sudo apt install -y $2)."
}
tool_check javac openjdk-17-jdk-headless
tool_check keytool openjdk-17-jdk-headless
tool_check zip zip
tool_check unzip unzip
tool_check cmake cmake
tool_check sha256sum coreutils

if [ "$build_first" = 1 ]; then
    echo "== the programs' libraries (build_android.sh)"
    sh "$root/build_android.sh" --build-root "$build_root" || fail "build_android.sh failed; the lines above say why."
fi
mkdir -p "$build_root" || fail "the build root $build_root cannot be made"
build_root=$(cd "$build_root" && pwd)

sdk=${ANDROID_HOME:-$HOME/Android/Sdk}
ndk=${ANDROID_NDK_HOME:-$(ls -d "$sdk"/ndk/* 2>/dev/null | sort -V | tail -n 1)}
# The versions of Section 159.10: API 28 the lowest, API 36 the target, with the newest build tools of that platform.
min_sdk=28
target_sdk=36
tools_version=$(ls -1 "$sdk/build-tools" 2>/dev/null | grep -E '^36\.' | sort -V | tail -n 1)
[ -n "$tools_version" ] || fail "no build tools 36.x under $sdk/build-tools: install them (sdkmanager \"build-tools;36.0.0\")."
tools=$sdk/build-tools/$tools_version
platform=$sdk/platforms/android-36/android.jar
clang=$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin/aarch64-linux-android$min_sdk-clang++
engine_build=$build_root/soundcard-engine-build/android-arm64-release
gateway_build=$build_root/soundcard-gateway-build/android-arm64-release
work=$build_root/soundcard-app-build
[ -n "$out" ] || out=$work/soundcardlab.apk

need() {
    [ -e "$1" ] || fail "$2 is missing: $1"
}
need "$platform" "the platform android-36 (sdkmanager \"platforms;android-36\")"
need "$tools/aapt2" "the build tools' aapt2"
need "$clang" "the NDK's clang for API $min_sdk"
need "$engine_build/libengine.so" "the engine's library (run build_android.sh first, or this script with --build)"
need "$gateway_build/libgateway.so" "the gateway's library (run build_android.sh first, or this script with --build)"
need "$gateway_build/librecorder.so" "the recorder's library (run build_android.sh first, or this script with --build)"
need "$root/frontend/web/index.html" "the pages"

# ---- the libraries from this tree -------------------------------------------------------------------------------------
stamp=$(sh "$root/packaging/android_source_stamp.sh" "$root") || fail "the source stamp could not be made"
for b in "$engine_build" "$gateway_build"; do
    built=$(cat "$b/source-stamp.txt" 2>/dev/null || true)
    [ "$built" = "$stamp" ] || fail "the libraries in $b come from another tree (their stamp ${built:-none}, this tree's $stamp): run build_android.sh, or this script with --build"
done

# ---- the version the app shows ----------------------------------------------------------------------------------------
if [ -z "$version_name" ]; then
    commit=$(git -C "$root" rev-parse --short=10 HEAD 2>/dev/null || true)
    if [ -n "$commit" ]; then
        version_name=$commit
        [ -z "$(git -C "$root" status --porcelain -- engine gateway android frontend packaging 2>/dev/null)" ] ||
            version_name=$commit-modified
    else
        version_name=src-$stamp
    fi
fi

# ---- the key ----------------------------------------------------------------------------------------------------------
if [ -n "$keystore" ]; then
    need "$keystore" "the keystore"
else
    keystore=$HOME/.android/debug.keystore
    if [ ! -f "$keystore" ]; then
        echo "== Android's debug keystore made in $keystore (none was there)"
        mkdir -p "$(dirname "$keystore")"
        keytool -genkeypair -keystore "$keystore" -storepass android -alias androiddebugkey -keypass android \
            -keyalg RSA -keysize 2048 -validity 10000 -dname "CN=Android Debug,O=Android,C=US" >/dev/null 2>&1 ||
            fail "keytool could not make $keystore"
        echo "   A new key: the APK does not install over the app signed with another key; uninstall that first."
    fi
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
# libz.so, which the APK does not carry (WITH_ZLIB, framework_plan.md, Section 159.44). FOR_ANDROID writes README.txt
# for the app: its parts, its runtime and the licence that applies without FFTW (Section 159.47).
cmake -DSRC="$root" -DDEST="$work/assets/web/licenses" -DWITH_PFFFT=ON -DWITH_HDF5=ON -DWITH_ZLIB=OFF -DFOR_ANDROID=ON \
    -P "$root/packaging/web_licenses.cmake"
"$tools/aapt2" link -o "$work/base.apk" -I "$platform" --manifest "$here/AndroidManifest.xml" \
    --min-sdk-version "$min_sdk" --target-sdk-version "$target_sdk" --version-code 1 --version-name "$version_name" \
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
"$tools/apksigner" sign --ks "$keystore" --ks-pass pass:android --key-pass pass:android \
    --ks-key-alias androiddebugkey --out "$out" "$work/aligned.apk"
"$tools/apksigner" verify "$out"
echo "done: $out ($(wc -c < "$out") bytes), application id $app_id, version $version_name, build tools $tools_version"
unzip -l "$out" | awk '/lib\/arm64-v8a\/|classes\.dex|AndroidManifest\.xml/ {print "   " $1, $4}'
