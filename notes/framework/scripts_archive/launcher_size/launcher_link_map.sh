#!/bin/sh
# Why the Linux launcher takes FFTW (framework_plan.md, Section 43.3, item 4): the launcher linked once more by the
# package build folder's own link command, with GNU ld's map (-Wl,-Map) into a temporary file and the program into
# /tmp, then the map's "Archive member included to satisfy reference by file (symbol)" entries for the engine's
# libraries and FFTW: each member and the file and symbol that made ld take it, demangled; and the number of FFTW
# members taken. Nothing in the build folder changes. Run on the Linux build machine.
# Usage: launcher_link_map.sh <package build folder>
set -eu
cd "$1"
MAP=$(mktemp)
OUT=$(mktemp)
cmd=$(ninja -t commands launcher | tail -1 | sed -e "s/^: && //" -e "s/ && :\$//" -e "s# -o launcher/soundcardlab # -o $OUT #")
eval "nice -n 10 $cmd -Wl,-Map=$MAP"
awk '/^Archive member included/{f=1;next} /^(Discarded|Allocating|Memory map)/{f=0} f' "$MAP" > "$MAP.members"
grep -A1 -E 'libengine_(platform|core)\.a\(' "$MAP.members" | grep -v '^--' | c++filt
echo "FFTW members taken: $(grep -c 'libfftw3.a(' "$MAP.members")"
rm -f "$MAP" "$MAP.members" "$OUT"
