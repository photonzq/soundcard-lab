#!/bin/sh
# How much of the C++ runtime each of the Android app's libraries carries, linked in statically (c++_static), against
# the NDK's libc++_shared.so that would replace it, as plan Section 178.7 reports it. A library's symbol counts as the
# runtime's when the NDK's libc++_static.a or libc++abi.a defines it as code or data of their own (not a weak template
# instantiation, which a program makes for itself and would keep), or when libc++_shared.so exports it (the templates
# it instantiates once for all, such as basic_string<char>, which a program then takes from it). The unwinder
# (libunwind) is counted apart. Sizes from the NDK's llvm-nm.
# Run on the Linux test computer.
#
#   sh android_runtime_sizes.sh <symbols folder of an APK> <NDK folder>
D=$1
NDK=$2
P=$NDK/toolchains/llvm/prebuilt/linux-x86_64
NM=$P/bin/llvm-nm
L=$P/sysroot/usr/lib/aarch64-linux-android
T=$(mktemp -d)
"$NM" --defined-only "$L/libc++_static.a" "$L/libc++abi.a" 2>/dev/null > "$T/archives.txt"
"$NM" -D --defined-only "$L/libc++_shared.so" > "$T/shared.txt"
for lib in libengine.so libgateway.so librecorder.so libscmbridge.so; do
    "$NM" --print-size --defined-only "$D/$lib" > "$T/$lib.txt"
done
python3 - "$T" <<'EOF'
import sys
t = sys.argv[1]
own = set()  # code and data the archives define as their own (not weak)
for line in open(f"{t}/archives.txt"):
    p = line.split()
    if len(p) == 3 and p[1] in "TtDdBbRr":
        own.add(p[2])
exported = {line.split()[-1] for line in open(f"{t}/shared.txt") if line.strip()}
total = 0
for lib in ("libengine.so", "libgateway.so", "librecorder.so", "libscmbridge.so"):
    runtime = unwinder = everything = 0
    for line in open(f"{t}/{lib}.txt"):
        p = line.split()
        if len(p) != 4:
            continue
        n, kind, name = int(p[1], 16), p[2], p[3]
        everything += n
        if name.startswith(("_Unwind", "unw_", "__unw_", "_ZN9libunwind")):
            unwinder += n
        elif (name in own and kind in "TtDdBbRr") or name in exported:
            runtime += n
    total += runtime
    print(f"{lib:18s} runtime {runtime / 1e3:7.1f} kB  unwinder {unwinder / 1e3:5.1f} kB  all symbols "
          f"{everything / 1e6:6.2f} MB")
print(f"runtime in the four libraries together: {total / 1e3:.1f} kB")
# What a runtime of the app's own would hold: the union of the four libraries' runtime symbols by name (the
# larger size where two differ), how many of them libc++_shared.so exports, and their mangled names' length.
union, names = {}, {}
for lib in ("libengine.so", "libgateway.so", "librecorder.so", "libscmbridge.so"):
    names[lib] = set()
    for line in open(f"{t}/{lib}.txt"):
        p = line.split()
        if len(p) != 4 or p[3].startswith(("_Unwind", "unw_", "__unw_", "_ZN9libunwind")):
            continue
        n, kind, name = int(p[1], 16), p[2], p[3]
        if (name in own and kind in "TtDdBbRr") or name in exported:
            union[name] = max(union.get(name, 0), n)
            names[lib].add(name)
ex = [n for n in union if n in exported]
print(f"union: {len(union)} names, {sum(union.values()) / 1e3:.1f} kB; exported by libc++_shared.so: {len(ex)} "
      f"names, {sum(len(n) + 1 for n in ex) / 1e3:.1f} kB of names; gateway and recorder share "
      f"{len(names['libgateway.so'] & names['librecorder.so'])} names")
EOF
"$P/bin/llvm-strip" --strip-all -o "$T/libc++_shared.so" "$L/libc++_shared.so"
echo "libc++_shared.so stripped: $(wc -c < "$T/libc++_shared.so") bytes," \
    "gzip -9: $(gzip -9 -c "$T/libc++_shared.so" | wc -c) bytes"
# The recorder's C++ symbols grouped by their demangled names, for what the locales and the streams take
"$NM" -C --print-size --defined-only "$D/librecorder.so" | python3 -c '
import collections, re, sys
g = collections.Counter()
for line in sys.stdin:
    p = line.split(None, 3)
    if len(p) < 4 or not re.search(r"std::|__cxa|__cxxabiv1|typeinfo|vtable for std", p[3]):
        continue
    name = p[3]
    if re.search(r"locale|ctype|codecvt|numpunct|moneypunct|money_|num_get|num_put|time_get|time_put|collate|"
                 r"messages", name):
        g["locale facets"] += int(p[1], 16)
    elif re.search(r"stream|streambuf|ios_base|basic_ios", name):
        g["streams"] += int(p[1], 16)
print("librecorder.so:", {k: round(v / 1e3, 1) for k, v in g.items()}, "kB")
'
rm -rf "$T"
