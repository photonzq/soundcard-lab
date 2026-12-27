"""Checks the native libraries of a built APK against the system calls that Android's seccomp filter forbids to apps
(framework_plan.md, Section 159.27, and the note that sharpened it), each library under lib/arm64-v8a, on the Linux
test computer with the NDK's tools. The forbidden calls are those of AOSP bionic's two blocklists for apps:

  libc/SECCOMP_BLOCKLIST_APP.TXT and libc/SECCOMP_BLOCKLIST_COMMON.TXT, branch main,
  https://android.googlesource.com/platform/bionic/+/refs/heads/main/libc/
  (header of the first: "the resultant policy is applied only to zygote spawned processes").

An entry reads "name(parameters) architectures" and names a system call; it applies to the APK's arm64 libraries when
its architectures include "all", "lp64" or "arm64". A library reaches a system call in two ways, and the script reads
both:

1. Through a libc function, which is one of the library's undefined dynamic symbols (llvm-nm -D), since an app links
   libc dynamically. bionic's libc/SYSCALLS.TXT gives, for each system call, the functions that make it, a line
   reading "function[|alias...][:system call](parameters) architectures" (the call named as the function where no
   colon names it). The script matches the imports against the functions that make a forbidden call on arm64, and,
   where SYSCALLS.TXT has no line for the call, against the call's own name. So libc's syslog, a logging function,
   does not match the forbidden syslog call, which bionic makes in klogctl ("klogctl:syslog" in SYSCALLS.TXT).
2. Through the raw entry point syscall(): the script disassembles the library with the NDK's llvm-objdump and, for each
   call to syscall, takes the number that the instructions before it in the same function put into w0 or x0 as a
   constant, names it from the NDK sysroot's asm-generic/unistd.h (the numbers of arm64), and says whether the call is
   allowed. The policy allows what SYSCALLS.TXT and the allowlists name, less the blocklists ("The final seccomp
   allowlist is SYSCALLS.TXT - SECCOMP_BLOCKLIST.TXT + SECCOMP_ALLOWLIST.TXT", the blocklist's header), so a call
   that none of them names is forbidden too. A call whose number is no such constant is listed as one to read in the
   sources.

A libc function written in C that makes a forbidden call under another name than the call's, outside SYSCALLS.TXT, is
not seen; the libraries' own sources are the place to look for those.

Usage: python seccomp_scan.py <user@host> <APK on the host> <the NDK's llvm-nm on the host> <work folder on the host>
(llvm-objdump is taken from llvm-nm's folder, the sysroot from that folder's ../sysroot.)
"""
import base64
import subprocess
import sys
import urllib.request

BASE = "https://android.googlesource.com/platform/bionic/+/refs/heads/main/libc/"
LISTS = ["SECCOMP_BLOCKLIST_APP.TXT", "SECCOMP_BLOCKLIST_COMMON.TXT"]
ALLOWLISTS = ["SECCOMP_ALLOWLIST_APP.TXT", "SECCOMP_ALLOWLIST_COMMON.TXT"]
ARM64 = {"all", "lp64", "arm64"}

host, apk, nm, work = sys.argv[1:5]


def entries(name):
    """The file's entries as (functions, system call, architectures, line number, line)."""
    with urllib.request.urlopen(BASE + name + "?format=TEXT", timeout=30) as r:  # Gitiles gives the file in base64
        text = base64.b64decode(r.read()).decode("utf-8")
    out = []
    for i, line in enumerate(text.splitlines(), 1):
        s = line.strip()
        if not s or s.startswith("#") or "(" not in s:
            continue
        head, _, rest = s.partition("(")
        token = head.split()[-1]
        funcs, _, call = token.partition(":")
        functions = [f for f in funcs.split("|") if f]
        call = call.split(":")[0] if call else functions[0]
        archs = {a.strip() for a in rest.rpartition(")")[2].split(",") if a.strip()}
        out.append((functions, call, archs, i, s))
    return out


SCRIPT = r'''
set -eu
apk=$1; nm=$2; work=$3
bin=$(dirname "$nm")
unistd="$bin/../sysroot/usr/include/asm-generic/unistd.h"
mkdir -p "$work"
cd "$work"
unzip -q -o "$apk" 'lib/arm64-v8a/*.so'
echo "== unistd"
grep -E '^#define __NR_[a-z0-9_]+ [0-9]+$' "$unistd" | awk '{print $2, $3}'
for f in lib/arm64-v8a/*.so; do
    echo "== lib $(basename "$f")"
    "$nm" -D --undefined-only "$f" | awk '{print $NF}'
    echo "== calls $(basename "$f")"
    # each call to syscall@plt with the constant last put into w0 or x0 in its function since the last call ("?": none)
    "$bin/llvm-objdump" -d --no-show-raw-insn -C "$f" | awk '
        /^[0-9a-f]+ <.*>:$/ { fn = $0; sub(/^[0-9a-f]+ </, "", fn); sub(/>:$/, "", fn); imm = ""; next }
        /[ \t]blr?[ \t]/ { if ($0 ~ /<syscall@plt>/) print "call", (imm == "" ? "?" : imm), fn; imm = ""; next }
        /[ \t]mov[ \t]+[wx]0, #/ { m = $0; sub(/.*[ \t]mov[ \t]+[wx]0, #/, "", m); sub(/[ \t].*/, "", m); imm = m }'
done
cd /
rm -rf "$work"
'''

# As bytes, so that Windows does not turn the script's line ends into CRLF on the way to bash.
result = subprocess.run(["ssh", "-o", "BatchMode=yes", host, "bash", "-s", "--", apk, nm, work],
                        input=SCRIPT.encode("utf-8"), capture_output=True)
if result.returncode != 0:
    sys.exit("the listing on the host failed: " + result.stderr.decode("utf-8", "replace").strip())
numbers, imports, calls = {}, {}, {}
section, lib = None, None
for line in result.stdout.decode("utf-8", "replace").splitlines():
    if line.startswith("== "):
        words = line.split()
        section, lib = words[1], (words[2] if len(words) > 2 else None)
        if section == "lib":
            imports[lib] = set()
        elif section == "calls":
            calls[lib] = []
        continue
    if not line.strip():
        continue
    if section == "unistd":
        name, number = line.split()
        numbers[int(number)] = name[len("__NR_"):]
    elif section == "lib":
        imports[lib].add(line.strip().split("@")[0])  # a versioned symbol reads name@LIBC
    elif section == "calls" and line.startswith("call "):
        _, imm, fn = line.split(" ", 2)
        calls[lib].append((None if imm == "?" else int(imm, 0), fn))

# The functions that make each system call on arm64, from SYSCALLS.TXT.
makers = {}
for functions, call, archs, _, _ in entries("SYSCALLS.TXT"):
    if archs & ARM64:
        makers.setdefault(call, set()).update(functions)
forbidden = []  # (list, line number, line, system call, functions that make it, whether SYSCALLS.TXT named them)
for name in LISTS:
    for _, call, archs, i, s in entries(name):
        if archs & ARM64:
            forbidden.append((name, i, s, call, makers.get(call, {call}), call in makers))
forbidden_calls = {f[3] for f in forbidden}
# What the policy allows on arm64: SYSCALLS.TXT's calls and the allowlists', less the blocklists'.
allowed_calls = set(makers)
for name in ALLOWLISTS:
    allowed_calls.update(call for _, call, archs, _, _ in entries(name) if archs & ARM64)
allowed_calls -= forbidden_calls
print(f"{len(forbidden)} entries of the two lists apply to arm64; SYSCALLS.TXT names the functions of "
      f"{sum(1 for f in forbidden if f[5])} of their calls; {len(numbers)} system call numbers from the NDK; "
      f"{len(allowed_calls)} calls allowed")
for lib in sorted(imports):
    print(f"== {lib}: {len(imports[lib])} undefined symbols")
    found = [f for f in forbidden if imports[lib] & f[4]]
    for name, i, s, call, functions, named in found:
        how = "a function that SYSCALLS.TXT names" if named else "the call's own name, SYSCALLS.TXT naming none"
        print(f"   FORBIDDEN {call}, through {', '.join(sorted(imports[lib] & functions))} ({how}): {name} line {i}")
    if not found:
        print("   no imported function makes a forbidden call")
    if "syscall" not in imports[lib]:
        continue
    seen = {}
    for number, fn in calls.get(lib, []):
        key = (number, fn)
        seen[key] = seen.get(key, 0) + 1
    for (number, fn), n in sorted(seen.items(), key=lambda kv: (kv[0][0] is None, kv[0][0] or 0, kv[0][1])):
        times = f"{n} calls" if n > 1 else "1 call"
        where = fn if len(fn) <= 70 else fn[:67] + "..."
        if number is None:
            print(f"   syscall(): {times} in {where} with no constant number: to read in the sources")
            continue
        name = numbers.get(number, "an unknown number")
        verdict = ("FORBIDDEN, on a blocklist" if name in forbidden_calls
                   else "allowed" if name in allowed_calls
                   else "FORBIDDEN, named neither by SYSCALLS.TXT nor by an allowlist")
        print(f"   syscall(): {times} of {name} ({number}) in {where}: {verdict}")
