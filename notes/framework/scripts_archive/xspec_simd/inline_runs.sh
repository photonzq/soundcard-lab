#!/bin/sh
# The commands run by hand on the Linux test computer for plan Section 182 (the cross-spectrum's accumulation in
# vector instructions), kept here as they ran, each behind a mode; the host is given on the command line only, never
# written into the repository. Each prints what Table 415 takes from it.
#   gcc_before <user@host>      GCC's code of engine/src/xspectrum.cpp as it was before 6d6066c8 (the clone ~/scm-linux
#                               at 1938ebfd, where the file is as on main then), compiled with -O3 -DNDEBUG as the
#                               preset linux-release does, with -g so that the assembly's .loc lines give each
#                               instruction's source line; the instructions of lines 119 to 130 (the loop) counted by
#                               mnemonic. Printed: addpd 3, addsd 6, mulpd 5, mulsd 10, shufpd 2, subpd 3, subsd 2,
#                               unpckhpd 6, unpcklpd 4 (and the loop counter's addl 4, addq 2); no vfmadd.
#   clang_before <user@host>    The same for Android with the NDK's clang (30.0.16248370, clang 21), target
#                               aarch64-linux-android28, -O3 -DNDEBUG as the preset android-arm64-release does, no
#                               -ffp-contract option (the preset gives none to xspectrum.cpp). Printed: fmadd 8, fmla
#                               (vector) 14, fmul 4, fmul (vector) 10, fsub 2, fsub (vector) 5.
#   gcc_kernels <user@host>     The Linux build of 6d6066c8 (linux_checks_run.sh linux): the instructions of
#                               xspec_scalar, xspec_sse2 and xspec_avx in simd_checks, counted by mnemonic. Printed:
#                               xspec_scalar addpd 3, addsd 6, mulpd 5, mulsd 10, shufpd 2, subpd 3, subsd 2, unpckhpd
#                               6, unpcklpd 3; xspec_sse2 addpd 10, addsd 14, mulpd 20, mulsd 24, subpd 6, subsd 10,
#                               unpckhpd 4, unpcklpd 3; xspec_avx vaddpd 13, vaddsd 6, vinsertf128 7, vmulpd 25,
#                               vmulsd 10, vperm2f128 6, vsubpd 9, vsubsd 2, vunpckhpd 10, vunpcklpd 6; no vfmadd.
#   flags <user@host>           The compile flags of xspectrum.cpp and vector_kernels.cpp in the two builds of
#                               linux_checks_run.sh (their build.ninja): -O3 -DNDEBUG in both, -ffp-contract=off for
#                               vector_kernels.cpp alone.
set -eu
mode=$1
host=$2
case $mode in
gcc_before)
    ssh -o BatchMode=yes -o ConnectTimeout=15 "$host" 'cd ~/scm-linux && g++ --version | head -1; g++ -std=c++20 -O3 -DNDEBUG -g -S -o /tmp/xs_gcc.s -I engine/src engine/src/xspectrum.cpp && awk "/\\.loc [0-9]+ /{line=\$3+0} /^\\t(v?mul|v?add|v?sub|vfmadd|vfmsub|vfnmadd|vfnmsub|unpck|shufpd|movlhps|movhlps)/{ if (line>=119 && line<=130) c[\$1]++ } END{for (k in c) print k, c[k]}" /tmp/xs_gcc.s | sort; rm -f /tmp/xs_gcc.s'
    ;;
clang_before)
    ssh -o BatchMode=yes -o ConnectTimeout=15 "$host" 'cd ~/scm-linux && CXX=~/Android/Sdk/ndk/30.0.16248370/toolchains/llvm/prebuilt/linux-x86_64/bin/clang++; $CXX --version | head -1; $CXX --target=aarch64-linux-android28 -std=c++20 -O3 -DNDEBUG -g -S -o /tmp/xs_a64.s -I engine/src engine/src/xspectrum.cpp && awk "/\\.loc\\t1 /{split(\$0,a,\" \"); line=a[3]+0} /^\\t(fmadd|fmsub|fnmadd|fnmsub|fmla|fmls|fmul|fadd|fsub)/{ if (line>=119 && line<=130) {op=\$1; if (index(\$2,\"v\")==1 || index(\$0,\".2d\")) op=op\" (vector)\"; c[op]++} } END{for (k in c) print k, c[k]}" /tmp/xs_a64.s | sort; rm -f /tmp/xs_a64.s'
    ;;
gcc_kernels)
    ssh -o BatchMode=yes -o ConnectTimeout=15 "$host" 'cd ~/scm-work/xspec-simd/build-linux && objdump -d --no-show-raw-insn -C simd_checks > /tmp/xs_k.dis && for f in xspec_scalar xspec_sse2 xspec_avx; do echo "$f:"; awk -v fn="$f" "/^[0-9a-f]+ <.*>:\$/ {inside = (index(\$0, fn \"(\") > 0)} inside && NF >= 2 {print \$2}" /tmp/xs_k.dis | grep -E "^(v?mul|v?add|v?sub|vfn?m(add|sub)|v?unpck|vperm2f128|vinsertf128|vextractf128|v?shufpd)" | sort | uniq -c | tr "\n" " "; echo; done; rm -f /tmp/xs_k.dis'
    ;;
flags)
    ssh -o BatchMode=yes -o ConnectTimeout=15 "$host" 'cd ~/scm-work/xspec-simd && for b in build-android build-linux; do echo "== $b"; grep -n -A6 "^build .*xspectrum\.cpp\.o:" $b/build.ninja | grep -E "FLAGS|DEFINES" | cut -c1-400; grep -n -A6 "^build .*vector_kernels\.cpp\.o:" $b/build.ninja | grep -E "FLAGS" | cut -c1-400; done'
    ;;
*)
    echo "usage: inline_runs.sh gcc_before|clang_before|gcc_kernels|flags <user@host>" >&2
    exit 2
    ;;
esac
