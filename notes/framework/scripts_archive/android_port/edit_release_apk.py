"""The release APK as the user chose it (framework_plan.md, Sections 159.52 and 159.53): android/build_apk.sh gains
--release (never debuggable, the libraries stripped with llvm-strip --strip-all, signed with the same key and application
id as the trial builds, never with a key made on the spot) and --version-code (by default the number of commits of the
tree's history, for every build); every build strips the libraries it packs, a trial build of its debug information
only, and keeps the libraries as built beside the APK. BUILDING.md's Android section says so, explains version-code
downgrades at the install step, and drops the version code from what is not automatic yet.

Exact replacements, each found once; a file that holds the new text already is left as it is. Line ends kept.

    python edit_release_apk.py <repository root, or the path of a copy of build_apk.sh or BUILDING.md>
"""
import os
import sys

ROOT = sys.argv[1]

APK = [
    (r"""#                           [--version-name NAME] [--debuggable]
""",
     r"""#                           [--version-name NAME] [--version-code N] [--debuggable | --release]
"""),
    (r"""# `run-as <application id>`, the programs' logs and recordings included; a build for the trials only, never the default.
""",
     r"""# `run-as <application id>`, the programs' logs and recordings included; a build for the trials only, never the default.
# --release builds the APK for others (framework_plan.md, Section 159.53, the user's choices): never debuggable, the
# programs' libraries stripped of their debug information and symbol tables (llvm-strip --strip-all), and signed as the
# trial builds are, with the same key and application id, until the user chooses otherwise. Every build strips the
# libraries it packs, a trial build of their debug information only (--strip-debug), which keeps the function names in
# Android's crash reports; the libraries as built go beside the APK, into a folder named as OUT with .symbols in place
# of .apk, so that a crash's addresses can be named afterwards (ndk-stack, llvm-symbolizer).
# --version-code is the number by which Android orders two builds, installing an update only over a lower one: by
# default the number of commits of the tree's history (git rev-list --count HEAD), which every commit raises, for every
# build, since a trial build and a release share key and application id; a tree that is no repository needs it given
# for a release, and a trial build there takes 1.
"""),
    (r"""version_name=""
fail() {""",
     r"""version_name=""
version_code=""
release=0
fail() {"""),
    (r"""        --debuggable) debug_mode=--debug-mode; shift ;;
""",
     r"""        --version-code) [ $# -ge 2 ] && [ -n "$2" ] || fail "--version-code needs a number"; version_code=$2; shift 2 ;;
        --debuggable) debug_mode=--debug-mode; shift ;;
        --release) release=1; shift ;;
"""),
    (r"""here=$(cd "$(dirname "$0")" && pwd)
""",
     r"""if [ "$release" = 1 ] && [ -n "$debug_mode" ]; then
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
"""),
    (r"""clang=$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin/aarch64-linux-android$min_sdk-clang++
""",
     r"""clang=$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin/aarch64-linux-android$min_sdk-clang++
strip=$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-strip
"""),
    (r"""need "$clang" "the NDK's clang for API $min_sdk"
""",
     r"""need "$clang" "the NDK's clang for API $min_sdk"
need "$strip" "the NDK's llvm-strip"
"""),
    (r"""    else
        version_name=src-$stamp
    fi
fi
""",
     r"""    else
        version_name=src-$stamp
    fi
fi

# ---- the version code: the number of commits of the tree's history, which every commit raises -----------------------
if [ -z "$version_code" ]; then
    version_code=$(git -C "$root" rev-list --count HEAD 2>/dev/null || true)
    if [ -z "$version_code" ]; then
        [ "$release" = 0 ] || fail "--version-code is needed for a release from a tree that is no repository"
        version_code=1
    fi
fi
"""),
    (r"""    keystore=$HOME/.android/debug.keystore
    if [ ! -f "$keystore" ]; then
""",
     r"""    keystore=$HOME/.android/debug.keystore
    # a release is never signed with a key made just now, which could not update the app signed with the existing one
    [ -f "$keystore" ] || [ "$release" = 0 ] ||
        fail "no debug keystore in $keystore: a release takes the existing key (or --keystore), never a new one"
    if [ ! -f "$keystore" ]; then
"""),
    (r"""    --min-sdk-version "$min_sdk" --target-sdk-version "$target_sdk" --version-code 1 --version-name "$version_name" \
""",
     r"""    --min-sdk-version "$min_sdk" --target-sdk-version "$target_sdk" --version-code "$version_code" \
    --version-name "$version_name" \
"""),
    (r"""cp "$engine_build/libengine.so" "$gateway_build/libgateway.so" "$gateway_build/librecorder.so" \
    "$work/stage/lib/arm64-v8a/"
""",
     r"""cp "$engine_build/libengine.so" "$gateway_build/libgateway.so" "$gateway_build/librecorder.so" \
    "$work/stage/lib/arm64-v8a/"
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
"""),
    (r"""echo "done: $out ($(wc -c < "$out") bytes), application id $app_id, version $version_name, build tools $tools_version"
""",
     r"""if [ "$release" = 1 ]; then kind=release; elif [ -n "$debug_mode" ]; then kind="trial build, debuggable"; else
    kind="trial build"; fi
echo "done: $out ($(wc -c < "$out") bytes), $kind, application id $app_id, version $version_name, version code" \
     "$version_code, build tools $tools_version"
echo "   the libraries as built (for naming a crash's addresses): $symbols"
"""),
]

BUILDING = [
    ("""   sh android/build_apk.sh --debuggable
   ```

""",
     """   sh android/build_apk.sh --debuggable
   ```

   A release, the APK for others, is built the same way with `--release` in place of `--debuggable`:

   ```bash
   sh android/build_apk.sh --build --release
   ```

"""),
    ("""   the JNI bridge with the NDK's clang, adds the three libraries of step 2, and aligns and signs the APK. `--debuggable`
   marks the APK debuggable, so that `adb shell run-as org.soundcardlab` may read the app's own files, its logs and
   recordings, during trials; an APK for others is built without it. The app shows the tree's git commit as its version
   name, with "-modified" where the tree differs from it, or the source stamp where the tree is no repository;
   `--version-name` gives another. `--app-id` gives another application id than `org.soundcardlab`, `--keystore`
   another key, and `--out` another path for the APK.
""",
     """   the JNI bridge with the NDK's clang, adds the three libraries of step 2, strips them, and aligns and signs the APK.
   `--debuggable` marks the APK debuggable, so that `adb shell run-as org.soundcardlab` may read the app's own files,
   its logs and recordings, during trials. `--release` builds the APK for others: never debuggable, its libraries
   stripped of their debug information and symbol tables (`llvm-strip --strip-all`), and signed with the same key and
   application id as the trial builds, the user's choice until another key is chosen (Section 159.53 of the plan). A
   trial build strips the debug information only, which keeps the function names in Android's crash reports. Either
   way the libraries as built go beside the APK, into `soundcardlab.symbols/`, so that a crash's addresses can be named
   afterwards (`ndk-stack`, `llvm-symbolizer`). The version code, by which Android orders two builds and installs an
   update only over a lower one, is the number of commits of the tree's history (`git rev-list --count HEAD`) for every
   build; `--version-code` gives another, and a tree that is no repository needs it for a release. The app shows the
   tree's git commit as its version name, with "-modified" where the tree differs from it, or the source stamp where
   the tree is no repository; `--version-name` gives another. `--app-id` gives another application id than
   `org.soundcardlab`, `--keystore` another key, and `--out` another path for the APK.
"""),
    ("""adb install -r ~/soundcard-app-build/soundcardlab.apk
```

""",
     """adb install -r ~/soundcard-app-build/soundcardlab.apk
```

Android installs an APK only over one with the same or a lower version code. A build from a tree that is no
repository, such as an export copied to the build computer, takes version code 1 unless `--version-code` gives the
count of the commits it came from (`git rev-list --count HEAD` where the repository is), so give it there. An APK with
a lower code than the installed one fails with `INSTALL_FAILED_VERSION_DOWNGRADE`: `adb install -r -d` lets a build
made with `--debuggable` replace it, and otherwise the app has to be uninstalled first, its data with it.

"""),
    ("""The audit of Section 159.44 of the plan found six limits of the pipeline, which Section 159.45 removed. What is left:

- The APK's version code stays 1, so Android does not order two builds; `adb install -r` installs one over the other
  all the same.
""",
     """The audit of Section 159.44 of the plan found six limits of the pipeline, which Section 159.45 removed; Section 159.53
gave the APK a version code. What is left:

"""),
]


def edit(rel, pairs):
    path = os.path.join(ROOT, rel) if os.path.isdir(ROOT) else ROOT
    raw = open(path, "rb").read()
    crlf = b"\r\n" in raw
    text = raw.decode("utf-8").replace("\r\n", "\n")
    made = 0
    for old, new in pairs:
        if text.count(new) == 1 and text.count(old) == (1 if old in new else 0):
            continue
        if text.count(old) != 1:
            sys.exit(f"{rel}: the text to replace occurs {text.count(old)} times, not once: {old[:70]!r}")
        text = text.replace(old, new)
        made += 1
    if made:
        out = text.replace("\n", "\r\n") if crlf else text
        open(path + ".tmp", "wb").write(out.encode("utf-8"))
        os.replace(path + ".tmp", path)
    print(f"{rel}: {made} of {len(pairs)} edits made ({'CRLF' if crlf else 'LF'})")


if os.path.isdir(ROOT):
    edit("android/build_apk.sh", APK)
    edit("BUILDING.md", BUILDING)
elif ROOT.endswith("build_apk.sh"):  # one file, as a commit script passes it
    edit("android/build_apk.sh", APK)
elif ROOT.endswith("BUILDING.md"):
    edit("BUILDING.md", BUILDING)
else:
    sys.exit(f"{ROOT}: neither the repository's root nor build_apk.sh nor BUILDING.md")
