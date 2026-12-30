#!/bin/sh
# Builds the app's APK without Gradle (notes/framework/framework_plan.md, Sections 159.10, 159.23, 159.24 and 159.45):
# the Java classes with the JDK against the platform's android.jar, d8, aapt2 for the manifest and the pages as assets,
# the JNI bridge with the NDK's clang, the programs' libraries and the FFT library that build_android.sh built, the C++
# runtime they share trimmed to what they use (trim_cxx_runtime.sh; Section 178.10), zipalign, and apksigner.
#
#   sh android/build_apk.sh [--build] [--build-root DIR] [--app-id ID] [--keystore FILE] [--out FILE]
#                           [--version-name NAME] [--version-code N] [--debuggable | --release] [--no-minify]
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
# --release builds the APK for others (framework_plan.md, Section 159.53, the user's choices): never debuggable, the
# programs' libraries stripped of their debug information and symbol tables (llvm-strip --strip-all), and signed as the
# trial builds are, with the same key and application id, until the user chooses otherwise. Every build strips the
# libraries it packs, a trial build of their debug information only (--strip-debug), which keeps the function names in
# Android's crash reports; the libraries as built go beside the APK, into a folder named as OUT with .symbols in place
# of .apk, so that a crash's addresses can be named afterwards (ndk-stack, llvm-symbolizer).
# --version-code is the number by which Android orders two builds, installing an update only over a lower one: by
# default the build number (framework_plan.md, Section 38.12), the environment's SCM_BUILD_NUMBER where it is set, else
# the number of commits of the tree's history (git rev-list --count HEAD), which every commit raises, for every build,
# since a trial build and a release share key and application id; a tree that is no repository needs it given (or
# SCM_BUILD_NUMBER) for a release, and a trial build there takes 1. The build number and the commit (SCM_COMMIT, else
# git's) go to build_android.sh in the environment, so that the gateway inside names the same build on the pages.
# --app-id is the application id that Android knows the app by: org.soundcardlab, the user's choice (Section 159.24),
# unless another is given. --keystore signs the APK with the key of that keystore, made as Android's own debug keystore
# is (alias androiddebugkey, password android); by default ~/.android/debug.keystore, Android's own place for it, which
# this script makes with the JDK's keytool where it is missing, as Android's own tools do. An APK signed with one key
# does not install over the app signed with another, so a new key means uninstalling the app first, its data with it.
# --out is the APK's path, by default DIR/soundcard-app-build/soundcardlab.apk. --version-name is the version the app
# shows: by default the build's version as the packages name it, the build number and the commit, "1919+04e9c2c7"
# (".dirty" after it for sources not committed), or "src-" and the source stamp where neither is known.
#
# --no-minify packs the pages' scripts as they are; by default esbuild minifies them, as in the computers' packages
# (packaging/minify_web.cmake, which downloads esbuild once into ~/soundcard-deps/esbuild and checks its SHA-512;
# framework_plan.md, Section 43.6).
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
version_code=""
release=0
minify=1
fail() { echo "build_apk.sh: $1" >&2; exit 1; }
while [ $# -gt 0 ]; do
    case "$1" in
        --build) build_first=1; shift ;;
        --build-root) [ $# -ge 2 ] && [ -n "$2" ] || fail "--build-root needs a folder"; build_root=$2; shift 2 ;;
        --app-id) app_id=${2:-}; shift 2 ;;
        --keystore) keystore=${2:-}; shift 2 ;;
        --out) out=${2:-}; shift 2 ;;
        --version-name) [ $# -ge 2 ] && [ -n "$2" ] || fail "--version-name needs a name"; version_name=$2; shift 2 ;;
        --version-code) [ $# -ge 2 ] && [ -n "$2" ] || fail "--version-code needs a number"; version_code=$2; shift 2 ;;
        --debuggable) debug_mode=--debug-mode; shift ;;
        --release) release=1; shift ;;
        --no-minify) minify=0; shift ;;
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

if [ "$release" = 1 ] && [ -n "$debug_mode" ]; then
    echo "build_apk.sh: --release and --debuggable exclude each other" >&2; exit 2
fi
case "$version_code" in
    "") ;;
    *[!0-9]* | 0*) echo "build_apk.sh: --version-code needs a whole number from 1 to 2100000000" >&2; exit 2 ;;
    *) if [ ${#version_code} -gt 10 ] || [ "$version_code" -gt 2100000000 ]; then
           echo "build_apk.sh: --version-code needs a whole number from 1 to 2100000000" >&2; exit 2
       fi ;;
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

# ---- the build number and the commit (framework_plan.md, Section 38.12) ----------------------------------------------
# --version-code, else SCM_BUILD_NUMBER, else git's count; SCM_COMMIT, else git's hash with ".dirty" for changes not
# committed to the program's sources (case B6: the list packaging/scm_version.cmake tests; not the notes, the checks,
# the documents at the root or files git does not track). Exported for build_android.sh.
number=${version_code:-${SCM_BUILD_NUMBER:-}}
[ -n "$number" ] || number=$(git -C "$root" rev-list --count HEAD 2>/dev/null || true)
commit=${SCM_COMMIT:-}
dirty=""
if [ -z "$commit" ]; then
    commit=$(git -C "$root" rev-parse --short=8 HEAD 2>/dev/null || true)
    [ -z "$commit" ] || [ -z "$(git -C "$root" --no-optional-locks status --porcelain --untracked-files=no -- \
        CMakeLists.txt CMakePresets.json LICENSE licenses packaging engine ':(exclude)engine/checks' gateway \
        ':(exclude)gateway/checks' launcher frontend/web frontend/examples android build_android.sh 2>/dev/null)" ] ||
        dirty=.dirty
fi
commit=$(printf '%s' "$commit" | cut -c1-8)
[ -z "$number" ] || export SCM_BUILD_NUMBER="$number"
[ -z "$commit" ] || export SCM_COMMIT="$commit"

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
strip=$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-strip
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
need "$strip" "the NDK's llvm-strip"
need "$engine_build/libengine.so" "the engine's library (run build_android.sh first, or this script with --build)"
need "$engine_build/libscmfft.so" "the FFT library (run build_android.sh first, or this script with --build)"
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
    if [ -n "$number" ] && [ -n "$commit" ]; then
        version_name=$number+$commit$dirty
    elif [ -n "$commit" ]; then
        version_name=unnumbered+$commit$dirty
    else
        version_name=src-$stamp
    fi
fi

# ---- the version code: the number of commits of the tree's history, which every commit raises -----------------------
if [ -z "$version_code" ]; then
    version_code=$number
    if [ -z "$version_code" ]; then
        [ "$release" = 0 ] || fail "--version-code is needed for a release from a tree that is no repository"
        version_code=1
    fi
fi

# ---- the key ----------------------------------------------------------------------------------------------------------
if [ -n "$keystore" ]; then
    need "$keystore" "the keystore"
else
    keystore=$HOME/.android/debug.keystore
    # a release is never signed with a key made just now, which could not update the app signed with the existing one
    [ -f "$keystore" ] || [ "$release" = 0 ] ||
        fail "no debug keystore in $keystore: a release takes the existing key (or --keystore), never a new one"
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
# Java 8's language level, which d8 turns into code for API 28; android.jar takes the JDK's own classes' place. The
# app's sources and, beside them, the QR Code generator's (third_party/qrcodegen, notes/framework/android_main_screen.md).
javac -source 8 -target 8 -bootclasspath "$platform" -encoding UTF-8 -Xlint:-options -d "$work/classes" \
    $(find "$here/src" "$here/third_party/qrcodegen" -name '*.java' | sort)
"$tools/d8" --release --min-api "$min_sdk" --lib "$platform" --output "$work/dex" \
    $(find "$work/classes" -name '*.class' | sort)

echo "== the manifest, launcher icon and pages"
"$tools/aapt2" compile --dir "$here/res" -o "$work/resources.zip"
cp -r "$root/frontend/web" "$work/assets/web"
# Steinberg's ASIO Compatible logo only in a build whose engine offers ASIO drivers, as the computers' packages do (top
# CMakeLists.txt), since Steinberg's usage guidelines bind the logo to ASIO-compatible products (framework_plan.md,
# Section 110.19); the Android engine has no ASIO, so the APK leaves the logo out (the user's choice).
rm -f "$work/assets/web/asio-compatible-logo.png"
# The scripts minified by esbuild over the copies, as the computers' packages are (top CMakeLists.txt, SCM_MINIFY_JS)
if [ "$minify" = 1 ]; then
    cmake "-DSRC=$root/frontend/web" "-DDST=$work/assets/web" "-DESBUILD_CACHE=$HOME/soundcard-deps/esbuild" \
        -P "$root/packaging/minify_web.cmake"
fi
# The licences of the program and of what it carries, copied unchanged into the pages' licenses folder with an index,
# which the Settings dialog links and the gateway serves at /static/licenses/ (framework_plan.md, Section 166.8, the
# user's choice). The Android build carries PFFFT: its presets turn ENGINE_PFFFT and GATEWAY_PFFFT on. It carries HDF5
# too: the gateway's Android preset links the static HDF5 that packaging/build_deps_android.sh cross-builds (GATEWAY_HDF5
# and GATEWAY_HDF5_STATIC, framework_plan.md, Section 159.43). zlib's text stays out: that HDF5 links Android's own
# libz.so, which the APK does not carry (WITH_ZLIB, framework_plan.md, Section 159.44). FOR_ANDROID writes README.txt
# for the app: its parts, its runtime and the licence that applies without FFTW (Section 159.47), with the licence of
# LLVM's runtime libraries: libc++_shared.so, and the unwinder and builtins that the NDK's compiler links into every
# library (licenses/LLVM-runtimes-LICENSE.txt, Section 178.10).
cmake -DSRC="$root" -DDEST="$work/assets/web/licenses" -DWITH_PFFFT=ON -DWITH_HDF5=ON -DWITH_ZLIB=OFF -DFOR_ANDROID=ON \
    -P "$root/packaging/web_licenses.cmake"
# The application id for the manifest and for the resource table alike: the Java code looks its icons up by name in
# the app's own package (getIdentifier(name, type, getPackageName())), which finds nothing while the table keeps the
# manifest's own package, scm.app (framework_plan.md, Section 159.58). The resources' ids stay as they are.
"$tools/aapt2" link -o "$work/base.apk" -I "$platform" --manifest "$here/AndroidManifest.xml" \
    --min-sdk-version "$min_sdk" --target-sdk-version "$target_sdk" --version-code "$version_code" \
    --version-name "$version_name" \
    --rename-manifest-package "$app_id" --rename-resources-package "$app_id" -A "$work/assets" $debug_mode \
    "$work/resources.zip"

echo "== the JNI bridge and the programs' libraries"
# the shared C++ runtime, libc++_shared.so, as the programs' libraries have it; pages of 16 KiB, which phones with
# 16 KiB memory pages need; gateway/src for app_recorder.h, the messages it shares with the gateway.
"$clang" -std=c++17 -O2 -fPIC -shared -Wall -Wextra -Wl,--no-undefined \
    -Wl,-z,max-page-size=16384 -I "$root/gateway/src" -o "$work/stage/lib/arm64-v8a/libscmbridge.so" \
    "$here/jni/scm_bridge.cpp" -ldl
cp "$engine_build/libengine.so" "$engine_build/libscmfft.so" "$gateway_build/libgateway.so" \
    "$gateway_build/librecorder.so" "$work/stage/lib/arm64-v8a/"
# The C++ runtime the libraries share, linked from the NDK's own with only what they use, and the check that every
# library finds every symbol it needs (trim_cxx_runtime.sh; Sections 178.9 and 178.10)
sh "$here/trim_cxx_runtime.sh" "$clang" "$ndk" "$work/stage/lib/arm64-v8a" "$min_sdk" ||
    fail "the app's C++ runtime could not be made, or leaves a library's symbol undefined (the lines above say which)"
# The libraries as built beside the APK, then the packed copies stripped: of their symbol tables too for a release, of
# their debug information only for a trial build. The dynamic symbols, which the bridge's dlsym and the crash report's
# dladdr read, stay in both.
symbols=${out%.apk}.symbols
rm -rf "$symbols"
mkdir -p "$symbols"
cp "$work/stage/lib/arm64-v8a/"*.so "$symbols/"
if [ "$release" = 1 ]; then strip_mode=--strip-all; else strip_mode=--strip-debug; fi
for lib in "$work/stage/lib/arm64-v8a/"*.so; do
    "$strip" "$strip_mode" "$lib" || fail "llvm-strip could not strip $lib"
done
cp "$work/dex/classes.dex" "$work/stage/"
(cd "$work/stage" && zip -q -r -D "$work/base.apk" classes.dex lib)  # -D: files only, no folder entries

echo "== aligned and signed"
"$tools/zipalign" -p -f 4 "$work/base.apk" "$work/aligned.apk"
mkdir -p "$(dirname "$out")"
"$tools/apksigner" sign --ks "$keystore" --ks-pass pass:android --key-pass pass:android \
    --ks-key-alias androiddebugkey --out "$out" "$work/aligned.apk"
"$tools/apksigner" verify "$out"
if [ "$release" = 1 ]; then kind=release; elif [ -n "$debug_mode" ]; then kind="trial build, debuggable"; else
    kind="trial build"; fi
echo "done: $out ($(wc -c < "$out") bytes), $kind, application id $app_id, version $version_name, version code" \
     "$version_code, build tools $tools_version"
echo "   the libraries as built (for naming a crash's addresses): $symbols"
unzip -l "$out" | awk '/lib\/arm64-v8a\/|classes\.dex|AndroidManifest\.xml/ {print "   " $1, $4}'
