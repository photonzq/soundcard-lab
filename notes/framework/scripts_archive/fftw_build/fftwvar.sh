#!/bin/sh
# Builds FFTW 3.3.10 with CMake (static, double, no threads, position-independent, Release) in four SIMD variants and
# records for each: the static library's size, the size it adds to a stripped program that plans and runs a real
# transform (against an empty program), and fftwvar's timings. B: the work folder; the archive is fetched into B/dl
# and its SHA-256 checked (the value in packaging/build_deps_*).
set -eu
B=${B:-/mnt/artifacts/scm/fftwvar}
mkdir -p "$B/dl" "$B/src" "$B/log"
cd "$B/dl"
[ -f fftw-3.3.10.tar.gz ] || wget -q -O fftw-3.3.10.tar.gz https://www.fftw.org/fftw-3.3.10.tar.gz
echo "56c932549852cddcfafdab3820b0200c7742675be92179e59e6215b340e26467  fftw-3.3.10.tar.gz" | sha256sum -c -
cd "$B/src"; [ -d fftw-3.3.10 ] || tar -xzf "$B/dl/fftw-3.3.10.tar.gz"
cd "$B"
printf 'int main(void) { return 0; }\n' > empty.c
gcc -O3 empty.c -o empty && strip empty
base=$(stat -c %s empty)
for v in none sse2 sse2_avx2 sse2_avx_avx2; do
    case $v in
        none) f="";;
        sse2) f="-DENABLE_SSE2=ON";;
        sse2_avx2) f="-DENABLE_SSE2=ON -DENABLE_AVX2=ON";;
        sse2_avx_avx2) f="-DENABLE_SSE2=ON -DENABLE_AVX=ON -DENABLE_AVX2=ON";;
    esac
    rm -rf "build-$v" "inst-$v"
    cmake -S src/fftw-3.3.10 -B "build-$v" -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_POSITION_INDEPENDENT_CODE=ON \
        -DBUILD_SHARED_LIBS=OFF -DBUILD_TESTS=OFF -DENABLE_THREADS=OFF -DENABLE_OPENMP=OFF -DENABLE_FLOAT=OFF $f \
        -DCMAKE_INSTALL_PREFIX="$B/inst-$v" > "log/cmake-$v.log" 2>&1
    cmake --build "build-$v" --target install > "log/build-$v.log" 2>&1
    lib="inst-$v/lib/libfftw3.a"
    g++ -O3 -std=c++17 -I"inst-$v/include" fftwvar.cpp "$lib" -lm -o "fftwvar-$v" && cp "fftwvar-$v" "fftwvar-$v.s" && strip "fftwvar-$v.s"
    echo "$v: library $(stat -c %s "$lib") bytes; stripped program $(stat -c %s "fftwvar-$v.s") bytes, empty program $base bytes"
done
