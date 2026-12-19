#!/bin/bash
# Builds the engine (engine, diagnostics) and the gateway (gateway, recorder, every check) of a source tree on the Linux
# computer into build folders of their own, with the options build.sh gives the release (FFTW and zlib-ng from the
# dependency folder, HDF5 static), so that two trees (before and after a change) build alike without touching the
# user's own build folders. Usage: nuc_build.sh <source tree> <build root>
set -euo pipefail
src=$1
out=$2
deps=${SOUNDCARD_DEPS:-$HOME/soundcard-deps/install}
mkdir -p "$out"
cmake -S "$src/engine" -B "$out/engine" -G Ninja -DCMAKE_BUILD_TYPE=Release \
    -DENGINE_FFTW=ON -DFFTW3_ROOT="$deps/fftw" -DENGINE_MKL=OFF > "$out/engine-configure.log" 2>&1
cmake --build "$out/engine" --target engine diagnostics > "$out/engine-build.log" 2>&1
cmake -S "$src/gateway" -B "$out/gateway" -G Ninja -DCMAKE_BUILD_TYPE=Release \
    -DGATEWAY_HDF5=ON -DGATEWAY_HDF5_STATIC=ON -DGATEWAY_ZLIB_STATIC=ON -DHDF5_ROOT="$deps/hdf5" \
    -DZLIB_ROOT="$deps/zlib" -DGATEWAY_FFTW=ON -DFFTW3_ROOT="$deps/fftw" -DGATEWAY_ZLIBNG=ON \
    -Dzlib-ng_ROOT="$deps/zlib-ng" -DGATEWAY_MKL=OFF > "$out/gateway-configure.log" 2>&1
cmake --build "$out/gateway" --target gateway recorder gateway_checks > "$out/gateway-build.log" 2>&1
grep -c "warning:" "$out/engine-build.log" "$out/gateway-build.log" || true
echo "built $src into $out"
