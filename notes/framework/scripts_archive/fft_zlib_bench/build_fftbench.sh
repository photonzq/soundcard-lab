#!/bin/sh
# Builds fftbench (performance_review.md, "The FFT engines and zlib on the Linux computer") on the Linux test computer.
# B: the benchmark folder holding src/ (downloads) and inst/ (installed builds); E: a clone of the repository's engine.
#   FFTW 3.3.10  ./configure --enable-static --disable-shared --disable-fortran --enable-sse2 --enable-avx --enable-avx2
#                --enable-fma CFLAGS="-O3 -fomit-frame-pointer"; make; make install (prefix inst/fftw)
#   PFFFT        cmake -DCMAKE_BUILD_TYPE=Release -DPFFFT_USE_TYPE_FLOAT=OFF -DPFFFT_USE_TYPE_DOUBLE=ON, tests,
#                benchmarks and examples off (prefix inst/pffft); it picks its SIMD variant at run time
#   KissFFT      compiled here from kiss_fft.c and kiss_fftr.c with kiss_fft_scalar = double
#   MKL 2025.0   the runtime library of the Anaconda installation (libmkl_rt) and the mkl-include headers (inst/mkl)
#   pocketfft    the engine's fft.cpp and its header-only pocketfft, as the engine builds them (-O3)
set -e
B=${B:-/mnt/artifacts/scm/fftbench}
E=${E:-$HOME/scm-linux/engine}
A=${A:-$HOME/anaconda3}
K=$B/src/kissfft
mkdir -p $B/bin
gcc -O3 -Dkiss_fft_scalar=double -I$K -c $K/kiss_fft.c -o $B/bin/kiss_fft.o
gcc -O3 -Dkiss_fft_scalar=double -I$K -c $K/kiss_fftr.c -o $B/bin/kiss_fftr.o
g++ -O3 -std=c++17 -Dkiss_fft_scalar=double \
    -I$E/src -I$E/third_party/pocketfft -I$B/inst/fftw/include -I$B/inst/pffft/include -I$B/inst/mkl/include -I$K \
    fftbench.cpp $E/src/fft.cpp $B/bin/kiss_fft.o $B/bin/kiss_fftr.o \
    $B/inst/fftw/lib/libfftw3.a $B/inst/pffft/lib/libpffft.a \
    -L$A/lib -Wl,-rpath,$A/lib -lmkl_rt -lpthread -lm -o $B/bin/fftbench
echo built $B/bin/fftbench
