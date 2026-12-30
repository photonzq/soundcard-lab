#!/bin/sh
# The app's C++ runtime, trimmed to what its libraries use (notes/framework/framework_plan.md, Sections 178.9 and
# 178.10): libc++_shared.so linked from the NDK's static libc++ and libc++abi with only the symbols that the app's
# libraries take from the NDK's libc++_shared.so kept as roots (-u) and exported by a version script, the rest removed
# (--gc-sections). The libraries are linked against the NDK's libc++_shared.so (ANDROID_STL c++_shared in the Android
# presets) and keep their DT_NEEDED on that name, so that they load this one in its place; it is 288 kB stripped where
# the NDK's is 1.42 MB. Then a check: every symbol that a library leaves undefined (weak ones aside) must be defined by
# a library it names, found among the app's libraries or among the NDK's stubs of the system's libraries for the app's
# floor; else the script names what is missing and stops, and with it android/build_apk.sh.
#
#   sh trim_cxx_runtime.sh <the NDK's clang++ for the target> <the NDK folder> <the folder of the app's libraries> <API>
set -eu
CXX=$1
NDK=$2
LIBS=$3
API=$4
BIN=$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin
SYS=$NDK/toolchains/llvm/prebuilt/linux-x86_64/sysroot/usr/lib/aarch64-linux-android
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT

names() {  # a library's dynamic symbols as llvm-nm prints them (defined or undefined), without their versions
    "$BIN/llvm-nm" -D "$@" | awk '{print $NF}' | sed 's/@.*//'
}

names --defined-only "$SYS/libc++_shared.so" | sort -u > "$T/full"
: > "$T/undefined"
for f in "$LIBS"/*.so; do
    [ "$(basename "$f")" = libc++_shared.so ] && continue
    names --undefined-only "$f" >> "$T/undefined"
done
sort -u "$T/undefined" -o "$T/undefined"
comm -12 "$T/undefined" "$T/full" > "$T/needed"
echo "   the app's libraries take $(wc -l < "$T/needed") of the $(wc -l < "$T/full") symbols that the NDK's" \
     "libc++_shared.so exports"

sed 's/^/-u /' "$T/needed" > "$T/roots.rsp"
{ echo "{"; echo "  global:"; sed 's/^/    /; s/$/;/' "$T/needed"; echo "  local: *;"; echo "};"; } > "$T/exports.map"
: > "$T/empty.cpp"
"$CXX" -shared -fPIC -static-libstdc++ -o "$LIBS/libc++_shared.so" -Wl,-soname,libc++_shared.so \
    "-Wl,@$T/roots.rsp" "-Wl,--version-script=$T/exports.map" -Wl,--gc-sections -Wl,-z,max-page-size=16384 \
    -Wl,--no-undefined "$T/empty.cpp"
names --defined-only "$LIBS/libc++_shared.so" | sort -u > "$T/trimmed"
echo "   libc++_shared.so trimmed: $(wc -c < "$LIBS/libc++_shared.so") bytes," \
     "$(wc -l < "$T/trimmed") symbols exported ($(wc -c < "$SYS/libc++_shared.so") bytes, unstripped, the NDK's)"

fail=0
for f in "$LIBS"/*.so; do
    : > "$T/defined"
    for n in $("$BIN/llvm-readelf" -d "$f" | sed -n 's/.*(NEEDED).*\[\(.*\)\]/\1/p'); do
        if [ -f "$LIBS/$n" ]; then src=$LIBS/$n; else src=$SYS/$API/$n; fi
        if [ ! -f "$src" ]; then
            echo "   $(basename "$f") needs $n, which is neither among the app's libraries nor among the NDK's stubs"
            fail=1
            continue
        fi
        names --defined-only "$src" >> "$T/defined"
    done
    sort -u "$T/defined" -o "$T/defined"
    "$BIN/llvm-nm" -D --undefined-only "$f" | awk '$1 != "w" {print $NF}' | sed 's/@.*//' | sort -u > "$T/u"
    missing=$(comm -23 "$T/u" "$T/defined" | wc -l)
    if [ "$missing" -gt 0 ]; then
        echo "   $(basename "$f") leaves $missing symbols undefined, among them: $(comm -23 "$T/u" "$T/defined" |
             head -5 | tr '\n' ' ')"
        fail=1
    fi
done
if [ "$fail" != 0 ]; then
    echo "the trimmed runtime leaves a library's symbols undefined: stopped"
    exit 1
fi
echo "   every library's undefined symbols are defined by a library it names: the runtime, the app's or the system's"
