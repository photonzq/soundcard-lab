#!/bin/sh
# The sizes before and after the gateway's streams were written with stdio (plan Section 178.8), on the Linux test
# computer: for each of <work>/before and <work>/after, exports of the two commits (core.eol=lf, without notes/), the
# Linux package (the preset package-linux into a build folder of its own) and the Android libraries
# (build_android.sh into a build root of its own, HOME pointed at <android-home>, whose soundcard-deps holds HDF5 for
# the phone); then each program's size, and the Android libraries' stripped sizes, gzip -9 sizes and the locales' and
# streams' share of their symbols. Nothing is installed. <work>/logs/status says where it stands.
#
#   sh stdio_sizes_nuc.sh <work> <android-home> <before number> <before commit> <after number> <after commit>
W=$1
AHOME=$2
REAL=$HOME
L=$W/logs
mkdir -p "$L"
NDK=$REAL/Android/Sdk/ndk/30.0.16248370
BIN=$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin
echo "start $(date -Is)" >> "$L/status"
build() {  # <side> <number> <commit>
    S=$1
    export SCM_BUILD_NUMBER=$2 SCM_COMMIT=$3
    cd "$W/$S/tree" || return 1
    rm -rf "$W/$S/build"
    { nice -n 10 cmake --preset package-linux -B "$W/$S/build" && nice -n 10 cmake --build "$W/$S/build" &&
      nice -n 10 cmake --build "$W/$S/build" --target package; } > "$L/$S-linux.log" 2>&1
    echo "$S linux exit $? $(date -Is)" >> "$L/status"
    HOME="$AHOME" ANDROID_HOME="$REAL/Android/Sdk" ANDROID_NDK_HOME="$NDK" \
        nice -n 10 sh build_android.sh --fresh --build-root "$W/$S/android-root" > "$L/$S-android.log" 2>&1
    echo "$S android exit $? $(date -Is)" >> "$L/status"
}
build before "$3" "$4"
build after "$5" "$6"
for S in before after; do
    echo "== $S" >> "$L/sizes.txt"
    A=$(ls "$W/$S/build"/soundcardlab-*-linux-*.tar.gz 2>/dev/null | head -1)
    [ -f "$A" ] && python3 "$W/package_file_sizes.py" "$A" >> "$L/sizes.txt"
    for lib in "$W/$S/android-root/soundcard-engine-build/android-arm64-release/libengine.so" \
               "$W/$S/android-root/soundcard-gateway-build/android-arm64-release/libgateway.so" \
               "$W/$S/android-root/soundcard-gateway-build/android-arm64-release/librecorder.so"; do
        [ -f "$lib" ] || continue
        "$BIN/llvm-strip" --strip-all -o "$W/stripped.so" "$lib"
        printf '%s stripped %s bytes, gzip -9 %s bytes; ' "$(basename "$lib")" "$(wc -c < "$W/stripped.so")" \
            "$(gzip -9 -c "$W/stripped.so" | wc -c)" >> "$L/sizes.txt"
        "$BIN/llvm-nm" -C --print-size --defined-only "$lib" | python3 -c '
import collections, re, sys
g = collections.Counter()
for line in sys.stdin:
    p = line.split(None, 3)
    if len(p) < 4 or not re.search(r"std::|__cxa|__cxxabiv1|typeinfo|vtable for std", p[3]):
        continue
    if re.search(r"locale|ctype|codecvt|numpunct|moneypunct|money_|num_get|num_put|time_get|time_put|collate|"
                 r"messages", p[3]):
        g["locale facets"] += int(p[1], 16)
    elif re.search(r"stream|streambuf|ios_base|basic_ios", p[3]):
        g["streams"] += int(p[1], 16)
print({k: round(v / 1e3, 1) for k, v in g.items()}, "kB")' >> "$L/sizes.txt"
    done
done
rm -f "$W/stripped.so"
echo "done $(date -Is)" >> "$L/status"
