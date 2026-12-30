#!/bin/sh
# Plan Section 178.9's sizes: for each of two APK build folders (build_apk.sh's soundcard-app-build: the APK and its
# .symbols folder of the libraries as built), the APK's size, each library as packed in the APK (debug information
# stripped in a trial build) and compressed there, and each library stripped of everything (llvm-strip --strip-all, as
# a release packs it) and compressed by gzip -9; and the sums. Run on the Linux test computer.
#
#   sh trial_sizes.sh <NDK folder> <label> <app-build folder> [<label> <app-build folder> ...]
NDK=$1
shift
STRIP=$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-strip
T=$(mktemp -d)
while [ $# -ge 2 ]; do
    label=$1
    dir=$2
    shift 2
    apk=$dir/soundcardlab.apk
    echo "== $label: APK $(wc -c < "$apk") bytes"
    printf '   %-20s %10s %10s %12s %10s\n' library "in APK" compressed "strip-all" "gzip -9"
    unzip -lv "$apk" | awk '/lib\/arm64-v8a\// {n = split($8, a, "/"); print a[n], $1, $3}' | sort > "$T/apk.txt"
    total_apk=0; total_comp=0; total_strip=0; total_gz=0
    while read -r name size comp; do
        "$STRIP" --strip-all -o "$T/s.so" "$dir/soundcardlab.symbols/$name"
        s=$(wc -c < "$T/s.so")
        g=$(gzip -9 -c "$T/s.so" | wc -c)
        printf '   %-20s %10s %10s %12s %10s\n' "$name" "$size" "$comp" "$s" "$g"
        total_apk=$((total_apk + size)); total_comp=$((total_comp + comp))
        total_strip=$((total_strip + s)); total_gz=$((total_gz + g))
    done < "$T/apk.txt"
    printf '   %-20s %10s %10s %12s %10s\n' "all libraries" "$total_apk" "$total_comp" "$total_strip" "$total_gz"
done
rm -rf "$T"
