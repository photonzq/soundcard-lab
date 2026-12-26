#!/bin/sh
# Builds the Linux package with the option SCM_DEBUG_FILES on from a source tree into a build folder of its own (not the
# package script's), at low priority: the package, the debug files beside it, and the gateway's crash_report_check,
# whose copy that crashes on purpose writes its report; then reads them (framework_plan.md, Section 43.3, item 5): the
# packaged programs stripped, each debug file's build ID against its program's, a function and line found by addr2line
# in engine.debug and in the crash report's frames, and no home folder in the debug information.
# Usage: test_debug_files_linux.sh <source tree> <build folder> <log folder>
set -eu
SRC=$1
OUT=$2
LOGS=$3
mkdir -p "$LOGS"
cd "$SRC"
nice -n 10 cmake --preset package-linux -B "$OUT" -DSCM_DEBUG_FILES=ON > "$LOGS/configure.log" 2>&1
nice -n 10 cmake --build "$OUT" > "$LOGS/build.log" 2>&1
nice -n 10 cmake --build "$OUT" --target package > "$LOGS/package.log" 2>&1
nice -n 10 cmake --build "$OUT" --target debug_files > "$LOGS/debug_files.log" 2>&1
nice -n 10 cmake --build "$OUT" --target crash_report_check > "$LOGS/crash_check_build.log" 2>&1
"$OUT/gateway/crash_report_check" crash > "$LOGS/crash_report.txt" 2>&1 || true
PKG=$(ls -d "$OUT"/_CPack_Packages/Linux/TGZ/soundcardlab-*-linux-* | head -1)
DBG=$(ls -d "$OUT"/soundcardlab-*-debug | head -1)
echo "== archives"; ls -l "$OUT"/soundcardlab-*.tar.gz
echo "== the debug archive"; tar tzf "$OUT"/soundcardlab-*-debug.tar.gz
echo "== programs (packaged size, stripped?, build ID; its debug file's size and build ID)"
for p in soundcardlab bin/engine bin/gateway bin/recorder bin/fft_wisdom; do
    [ -f "$PKG/$p" ] || continue
    printf "%-14s %9s %-12s %s | %9s %s\n" "$p" "$(stat -c %s "$PKG/$p")" \
        "$(file -b "$PKG/$p" | grep -o 'not stripped\|stripped' | head -1)" \
        "$(readelf -n "$PKG/$p" | sed -n 's/.*Build ID: //p')" \
        "$(stat -c %s "$DBG/$p.debug")" "$(readelf -n "$DBG/$p.debug" | sed -n 's/.*Build ID: //p')"
done
echo "== addr2line at main in bin/engine.debug"
addr=$(nm "$DBG/bin/engine.debug" | awk '$3 == "main" {print $1}' | head -1)
addr2line -f -C -i -e "$DBG/bin/engine.debug" "0x$addr"
echo "== the crash report's frames of crash_report_check, read by addr2line on the build tree's program"
sed -n 's/.*crash_report_check(+\(0x[0-9a-f]*\)).*/\1/p' "$LOGS/crash_report.txt" | head -4 | while read -r off; do
    printf "%s  " "$off"; addr2line -f -C -e "$OUT/gateway/crash_report_check" "$off" | paste -sd ' '
done
echo "== the folders named in engine.debug (comp_dir and file names beginning with /home)"
readelf --debug-dump=info "$DBG/bin/engine.debug" 2>/dev/null | grep -m3 'DW_AT_comp_dir' || true
echo "home folders named: $(readelf --debug-dump=info,line "$DBG/bin/engine.debug" 2>/dev/null | grep -c "$HOME" || true)"
