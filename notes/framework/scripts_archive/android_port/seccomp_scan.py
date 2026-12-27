"""Checks the native libraries of a built APK against the system calls that Android's seccomp filter forbids to apps
(framework_plan.md, Section 159.27). Every libc function that a library calls is one of its undefined dynamic symbols,
since an app links libc dynamically; the script lists those of each library under lib/arm64-v8a with the NDK's
llvm-nm on the Linux test computer and compares them with the names in AOSP bionic's two blocklists for apps:

  libc/SECCOMP_BLOCKLIST_APP.TXT and libc/SECCOMP_BLOCKLIST_COMMON.TXT, branch main,
  https://android.googlesource.com/platform/bionic/+/refs/heads/main/libc/
  (header of the first: "the resultant policy is applied only to zygote spawned processes").

An entry reads "[return type] function[|alias...][:system call](parameters) architectures", the syntax of bionic's
SYSCALLS.TXT; the function, its aliases and the system call all count as names. An entry applies to the APK's arm64
libraries when its architectures include "all", "lp64" or "arm64". A library that imports `syscall` may make calls that
no name shows; the script says so, and those calls are to be read in the sources.

Usage: python seccomp_scan.py <user@host> <APK on the host> <llvm-nm on the host> <empty work folder on the host>
"""
import base64
import subprocess
import sys
import urllib.request

BASE = "https://android.googlesource.com/platform/bionic/+/refs/heads/main/libc/"
LISTS = ["SECCOMP_BLOCKLIST_APP.TXT", "SECCOMP_BLOCKLIST_COMMON.TXT"]
ARM64 = {"all", "lp64", "arm64"}

host, apk, nm, work = sys.argv[1:5]


def entries(name):
    """The list's entries as (names, architectures, line number, line)."""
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
        names = [n for n in funcs.split("|") + [call.split(":")[0]] if n]
        archs = {a.strip() for a in rest.rpartition(")")[2].split(",") if a.strip()}
        out.append((names, archs, i, s))
    return out


SCRIPT = r'''
set -eu
apk=$1; nm=$2; work=$3
mkdir -p "$work"
cd "$work"
unzip -q -o "$apk" 'lib/arm64-v8a/*.so'
for f in lib/arm64-v8a/*.so; do
    echo "== $(basename "$f")"
    "$nm" -D --undefined-only "$f" | awk '{print $NF}'
done
cd /
rm -rf "$work"
'''

# As bytes, so that Windows does not turn the script's line ends into CRLF on the way to bash.
result = subprocess.run(["ssh", "-o", "BatchMode=yes", host, "bash", "-s", "--", apk, nm, work],
                        input=SCRIPT.encode("utf-8"), capture_output=True)
if result.returncode != 0:
    sys.exit("the listing on the host failed: " + result.stderr.decode("utf-8", "replace").strip())
imports = {}
lib = None
for line in result.stdout.decode("utf-8", "replace").splitlines():
    if line.startswith("== "):
        lib = line[3:]
        imports[lib] = set()
    elif lib and line.strip():
        imports[lib].add(line.strip().split("@")[0])  # a versioned symbol reads name@LIBC

blocked = []
for name in LISTS:
    for names, archs, i, s in entries(name):
        blocked.append((name, i, s, names, archs))
print(f"{len(blocked)} entries in the two lists; libraries: {', '.join(sorted(imports))}")
for lib in sorted(imports):
    found = [(n, i, s, archs) for n, i, s, names, archs in blocked if imports[lib] & set(names)]
    print(f"== {lib}: {len(imports[lib])} undefined symbols")
    for n, i, s, archs in found:
        where = "applies to arm64" if archs & ARM64 else "not on arm64"
        print(f"   {n} line {i}: {s}   ({where})")
    if not found:
        print("   none of the lists' names")
    if "syscall" in imports[lib]:
        print("   imports syscall: its calls are to be read in the sources")
