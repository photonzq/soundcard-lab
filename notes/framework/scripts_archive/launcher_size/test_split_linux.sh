#!/bin/sh
# The launcher's split from the engine's processing core and the unused sections dropped (framework_plan.md, Section
# 43.3, item 4), built and checked on the Linux build machine at low priority, each build in a folder of its own:
#   1. the split alone (a tree whose root CMakeLists.txt has no --gc-sections): the launcher only, its size stripped,
#      its symbols by library (launcher_symbols.py) and the link map's reasons for the engine members it takes
#      (launcher_link_map.sh), to see what the split saves by itself and what libstdc++ still gives the launcher;
#   2. the whole change: the package, the four programs' sizes stripped beside those of the package given, every
#      engine diagnostic and gateway check that needs no sound card, and packaging/package_check_linux.py on the
#      archive, which starts the launcher on the shared audio device.
# Usage: test_split_linux.sh <tree with the change> <tree with the split alone> <work folder> <package to compare>
set -u
FULL=$1
ONLY=$2
W=$3
OLD=$4
HERE=$(dirname "$0")
mkdir -p "$W"
echo "== 1. the split alone"
(cd "$ONLY" && nice -n 10 cmake --preset package-linux -B "$W/only" > "$W/only-configure.log" 2>&1 &&
    nice -n 10 cmake --build "$W/only" --target launcher > "$W/only-build.log" 2>&1) || echo "split-alone build FAILED"
cp "$W/only/launcher/soundcardlab" "$W/only-launcher.stripped" && strip "$W/only-launcher.stripped"
echo "launcher, split alone: $(stat -c %s "$W/only-launcher.stripped") bytes stripped"
python3 "$HERE/launcher_symbols.py" "$W/only" | sed -n '2,9p'
sh "$HERE/launcher_link_map.sh" "$W/only" | grep -E '^[^ ]|FFTW' | sed -E 's#/home/[^ ]*/##g'
echo "== 2. the whole change"
(cd "$FULL" && nice -n 10 cmake --preset package-linux -B "$W/full" > "$W/full-configure.log" 2>&1 &&
    nice -n 10 cmake --build "$W/full" > "$W/full-build.log" 2>&1 &&
    nice -n 10 cmake --build "$W/full" --target package > "$W/full-package.log" 2>&1 &&
    nice -n 10 cmake --build "$W/full" --target diagnostics gateway_checks > "$W/full-checks-build.log" 2>&1) ||
    echo "full build FAILED"
echo "compiler warnings: $(cat "$W"/full-*.log | grep -c 'warning:' || true)"
NEW=$(ls "$W"/full/soundcardlab-*-linux-x86_64.tar.gz | head -1)
echo "archive: $(basename "$NEW") $(stat -c %s "$NEW") bytes; before: $(basename "$OLD") $(stat -c %s "$OLD") bytes"
T=$(mktemp -d)
mkdir -p "$T/new" "$T/old"
tar xzf "$NEW" -C "$T/new" && tar xzf "$OLD" -C "$T/old"
for p in soundcardlab bin/engine bin/gateway bin/recorder bin/fft_wisdom; do
    printf "%-16s before %10s  after %10s bytes\n" "$p" "$(stat -c %s "$T"/old/*/"$p")" "$(stat -c %s "$T"/new/*/"$p")"
done
rm -rf "$T"
echo "-- the checks that need no sound card"
cd "$W/full"
FAILED=0
for c in $(find . -maxdepth 2 -type f -perm -u+x \( -name '*_checks' -o -name '*_check' \) | sort); do
    if "$c" > "$W/$(basename "$c").log" 2>&1; then echo "passed  $c"; else echo "FAILED  $c"; FAILED=$((FAILED + 1)); fi
done
echo "check programs failed: $FAILED"
echo "-- package_check_linux.py"
python3 "$FULL/packaging/package_check_linux.py" "$NEW" > "$W/package-check.log" 2>&1
echo "package check exit $?"
grep -ciE '^ *fail' "$W/package-check.log" | sed 's/^/lines starting with FAIL: /'
tail -3 "$W/package-check.log"
