#!/bin/sh
# Builds logbench.cpp (with logbench_fast.cpp under -ffast-math) on the Linux box with g++ and clang++, at the engine's
# own level (-O3, baseline x86-64: SSE2) and with AVX2 and FMA, and runs each on one core (taskset -c 3). The sources
# are copied to ~/scm-work/vector_log first. performance_review.md, the timing of the dB conversion.
#
#     scp logbench.cpp logbench_fast.cpp logbench.sh USER@HOST:~/scm-work/vector_log/
#     ssh USER@HOST 'cd ~/scm-work/vector_log && sh logbench.sh'
set -e
cd "$(dirname "$0")"
for cxx in g++ clang++; do
    for isa in "" "-mavx2 -mfma"; do
        echo "== $cxx -O3 $isa"
        $cxx -O3 $isa -std=c++17 -c logbench_fast.cpp -ffast-math -o fast.o
        $cxx -O3 $isa -std=c++17 logbench.cpp fast.o -o logbench
        # which logarithm each build calls: the vector ones of libmvec, or the scalar one
        objdump -d logbench | grep -oE "call.*<(_ZGV[a-zA-Z0-9]*_log10|log10)@plt>" | sed -E 's/.*<//; s/>//' | sort | uniq -c | tr "\n" " "
        echo
        taskset -c 3 ./logbench
    done
done
