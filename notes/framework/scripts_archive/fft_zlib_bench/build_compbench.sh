#!/bin/sh
# Builds compbench (performance_review.md, "The FFT engines and zlib on the Linux computer") once per library on the
# Linux test computer, so that no two zlibs share a binary. B: the benchmark folder (inst/zng224 holds zlib-ng 2.2.4,
# built with cmake -DZLIB_COMPAT=OFF -DBUILD_SHARED_LIBS=OFF -DCMAKE_BUILD_TYPE=Release); G: a clone of the
# repository's gateway (for zero_runs.cpp); A: the Anaconda installation (zlib 1.3.2, zlib-ng 2.0.7, libdeflate 1.22,
# zstd 1.5.7, LZ4 1.9.4, brotli 1.2.0). The system's zlib 1.3 is /usr/include/zlib.h with its static library.
set -e
B=${B:-/mnt/artifacts/scm/fftbench}
G=${G:-$HOME/scm-linux/gateway}
A=${A:-$HOME/anaconda3}
O="-O3 -DNDEBUG -std=c++17"
S="compbench.cpp $G/src/zero_runs.cpp"
mkdir -p $B/bin
g++ $O -DUSE_NONE -I$G/src $S -o $B/bin/comp_zero_runs
g++ $O -DUSE_ZLIB -I$G/src $S /usr/lib/x86_64-linux-gnu/libz.a -o $B/bin/comp_zlib_system
g++ $O -DUSE_ZLIB -I$G/src -I$A/include $S $A/lib/libz.a -o $B/bin/comp_zlib_conda
g++ $O -DUSE_ZNG -I$G/src -I$A/include $S -L$A/lib -Wl,-rpath,$A/lib -lz-ng -o $B/bin/comp_zng207
g++ $O -DUSE_ZNG -I$G/src -I$B/inst/zng224/include $S $B/inst/zng224/lib/libz-ng.a -o $B/bin/comp_zng224
g++ $O -DUSE_LIBDEFLATE -I$G/src -I$A/include $S -L$A/lib -Wl,-rpath,$A/lib -ldeflate -o $B/bin/comp_libdeflate
g++ $O -DUSE_BROTLI -I$G/src $S -L$A/lib -Wl,-rpath,$A/lib -lbrotlienc -lbrotlidec -o $B/bin/comp_brotli
g++ $O -DUSE_ZSTD -I$G/src -I$A/include $S $A/lib/libzstd.a -o $B/bin/comp_zstd
g++ $O -DUSE_LZ4 -I$G/src -I$A/include $S -L$A/lib -Wl,-rpath,$A/lib -llz4 -o $B/bin/comp_lz4
echo built
