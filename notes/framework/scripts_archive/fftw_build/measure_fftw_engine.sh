#!/bin/sh
# Measurements of plan Section 73 on the Linux computer: the programs' sizes with FFTW and zlib-ng and without them, and
# the engine's spectrum segment (welchbench_fftw.cpp) with pocketfft, with FFTW's measured plans (a first run without
# wisdom, which measures each length, then three runs planned from the wisdom) and with FFTW's estimated plans.
# S: the scratch folder with the branch's clone (src), the dependency folder (home/soundcard-deps/install) and the
# build made with FFTW and zlib-ng (home/soundcard-*-build).
set -eu
S=${S:-/mnt/artifacts/scm/fftwz}
D=$S/home/soundcard-deps/install
R=$S/results
mkdir -p "$R" "$S/home2"
# the same programs without FFTW and zlib-ng (HDF5 as before), in a second home
(cd "$S/src" && HOME=$S/home2 ./build.sh --deps "$D" --fftw off --zlib-ng off > "$R/build_without.log" 2>&1)
for h in home home2; do
    for p in soundcard-engine-build/linux-release/engine soundcard-gateway-build/linux-release/gateway \
             soundcard-gateway-build/linux-release/recorder; do
        f="$S/$h/$p"; cp "$f" "$R/stripped"; strip "$R/stripped"
        echo "$h $(basename "$f") $(stat -c %s "$f") $(stat -c %s "$R/stripped")"
    done
done > "$R/sizes.txt"
rm -f "$R/stripped"
E=$S/src/engine
g++ -O3 -DNDEBUG -std=c++20 -I"$E/src" -I"$E/third_party/pocketfft" "$S/welchbench_fftw.cpp" "$E/src/spectrum.cpp" \
    "$E/src/fft.cpp" -o "$S/wb_pocketfft"
g++ -O3 -DNDEBUG -std=c++20 -DSCM_FFTW -I"$E/src" -I"$E/third_party/pocketfft" -I"$D/fftw/include" \
    "$S/welchbench_fftw.cpp" "$E/src/spectrum.cpp" "$E/src/fft.cpp" "$D/fftw/lib/libfftw3.a" -lm -o "$S/wb_fftw"
rm -f "$R/wisdom.txt"
for i in 1 2 3; do "$S/wb_pocketfft" off > "$R/welch_pocketfft_$i.txt"; done
"$S/wb_fftw" "$R/wisdom.txt" > "$R/welch_fftw_first.txt"
for i in 1 2 3; do "$S/wb_fftw" "$R/wisdom.txt" > "$R/welch_fftw_measured_$i.txt"; done
for i in 1 2 3; do "$S/wb_fftw" off > "$R/welch_fftw_estimated_$i.txt"; done
echo measured done
