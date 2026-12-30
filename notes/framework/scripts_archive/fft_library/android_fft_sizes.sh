#!/bin/sh
# The FFT code in the Android app's libraries, as plan Section 178.7 reports it: for each library of an APK's symbols
# folder (the libraries as built, beside the APK: build_apk.sh's <out>.symbols), the sizes of its symbols from the NDK's
# llvm-nm, summed for PFFFT (names with pffft), pocketfft (names with pocketfft) and the layer of engine/src/fft.cpp
# (its fft_ functions and FftReal); and for the JNI bridge, its C++ runtime (std::, __cxa and libc++abi's names), its
# unwinder (_Unwind, libunwind) and its own code (Java_ and scm_ names). Also the NDK's libc++_shared.so, stripped
# into a temporary file and compressed by gzip -9. Run on the Linux test computer.
#
#   sh android_fft_sizes.sh <symbols folder> <NDK folder>
D=$1
NDK=$2
BIN=$NDK/toolchains/llvm/prebuilt/linux-x86_64/bin
T=$(mktemp -d)
for lib in libengine.so libgateway.so librecorder.so libscmbridge.so; do
    "$BIN/llvm-nm" --print-size --size-sort -C --defined-only "$D/$lib" > "$T/$lib.txt"
done
python3 - "$T" <<'EOF'
import re
import sys
t = sys.argv[1]
for lib in ("libengine.so", "libgateway.so", "librecorder.so"):
    g = {"PFFFT": 0, "pocketfft": 0, "layer": 0, "all": 0}
    for line in open(f"{t}/{lib}.txt"):
        p = line.split(None, 3)
        if len(p) < 4:
            continue
        n, name = int(p[1], 16), p[3]
        g["all"] += n
        if re.search(r"pffft|PFFFT", name):
            g["PFFFT"] += n
        elif "pocketfft" in name:
            g["pocketfft"] += n
        elif re.search(r"\bfft_(real|reald|planning|measure|forget|default|backend|interface)|FftReal|"
                       r"pffft_inverse_scratch", name):
            g["layer"] += n
    print(lib, {k: round(v / 1e3, 1) for k, v in g.items()}, "kB")
g = {"C++ runtime": 0, "unwinder": 0, "the bridge itself": 0, "all": 0}
for line in open(f"{t}/libscmbridge.so.txt"):
    p = line.split(None, 3)
    if len(p) < 4:
        continue
    n, name = int(p[1], 16), p[3]
    g["all"] += n
    if re.search(r"_Unwind|libunwind|unw_", name):
        g["unwinder"] += n
    elif re.search(r"std::|__cxa|__cxxabiv1|__gxx|operator new|operator delete|__dynamic_cast|typeinfo|"
                   r"vtable for std|__libcpp|__sso|__terminate|__cxx", name):
        g["C++ runtime"] += n
    elif re.search(r"Java_|scm_|bridge|Bridge|JNI|jni", name):
        g["the bridge itself"] += n
print("libscmbridge.so", {k: round(v / 1e3, 1) for k, v in g.items()}, "kB")
EOF
SHARED=$NDK/toolchains/llvm/prebuilt/linux-x86_64/sysroot/usr/lib/aarch64-linux-android/libc++_shared.so
"$BIN/llvm-strip" --strip-all -o "$T/libc++_shared.so" "$SHARED"
echo "libc++_shared.so stripped: $(wc -c < "$T/libc++_shared.so") bytes," \
    "gzip -9: $(gzip -9 -c "$T/libc++_shared.so" | wc -c) bytes"
rm -rf "$T"
