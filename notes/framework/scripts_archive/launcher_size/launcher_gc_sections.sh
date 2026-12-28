#!/bin/sh
# The Linux launcher built as the package builds it, but with every function and datum in a section of its own
# (-ffunction-sections -fdata-sections) and the linker dropping what nothing reaches (-Wl,--gc-sections), as MSVC's
# /Gy and /OPT:REF do for the Windows build: only the launcher target, from a source tree into a build folder of its
# own, at low priority; then its size stripped beside the package's, and the share FFTW still takes (launcher_symbols.py
# beside this script, given the build folder).
# Usage: launcher_gc_sections.sh <source tree> <build folder> <launcher_symbols.py>
set -eu
SRC=$1
OUT=$2
SYM=$3
cd "$SRC"
nice -n 10 cmake --preset package-linux -B "$OUT" -DSCM_DEBUG_FILES=OFF \
    "-DCMAKE_C_FLAGS=-ffunction-sections -fdata-sections" "-DCMAKE_CXX_FLAGS=-ffunction-sections -fdata-sections" \
    "-DCMAKE_EXE_LINKER_FLAGS=-Wl,--gc-sections" > "$OUT.configure.log" 2>&1
nice -n 10 cmake --build "$OUT" --target launcher > "$OUT.build.log" 2>&1
echo "warnings: $(grep -c warning "$OUT.build.log" || true)"
cp "$OUT/launcher/soundcardlab" "$OUT/soundcardlab.stripped"
strip "$OUT/soundcardlab.stripped"
echo "with --gc-sections: $(stat -c %s "$OUT/launcher/soundcardlab") bytes unstripped, $(stat -c %s "$OUT/soundcardlab.stripped") stripped"
python3 "$SYM" "$OUT" | head -9
