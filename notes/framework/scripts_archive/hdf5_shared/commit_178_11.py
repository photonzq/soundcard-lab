"""Plan Section 178.11 (HDF5 as a shared library: no on any of the three systems; the Android build measured), committed
on main through a temporary index: the section below inserted at the end of Section 178 in HEAD's plan (refused
unless 178.10 is the last subsection before Section 179), this script whole and a README section for it at the
README's end; main moved with the old HEAD as guard; each working file written only where it equalled HEAD's blob; the
index entries reset.

    python commit_178_11.py MESSAGE_FILE        (from the repository's root)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

OWN = ["notes/framework/scripts_archive/hdf5_shared/commit_178_11.py"]
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
ROWS = """
## HDF5 as a shared library, considered (`hdf5_shared/`, plan Section 178.11)

| Script | What it does | Output |
|---|---|---|
| `hdf5_shared/commit_178_11.py` | Section 178.11 inserted at the end of Section 178 and committed on main through a \
temporary index. The Android measurement it reports was made by hand on the Linux test computer: `llvm-size -A` and \
`llvm-nm -S --size-sort --defined-only` of the unstripped `libgateway.so` that `build_apk.sh` keeps beside APK \
2029+742dca1a, the sizes of the symbols named `H5*`, `h5*` or `hdf5*` summed. | Historical |
"""
SECTION = """
### 178.11 HDF5 as a shared library, as the FFT library is: no gain on any of the three systems, since the gateway alone links it

The user asked whether HDF5 should go into a shared library (a `.so` or a DLL) as the FFT library now does
(Sections 178.6 and 178.7). HDF5 comes in as a static library that `packaging/build_deps_*` builds from its source
release, linked privately into `gateway_lib` (`GATEWAY_HDF5_STATIC`, `gateway/CMakeLists.txt`); `gateway_lib` also
goes into the recorder and the check programs, but only what a program calls is copied into it.

**Which programs carry it.** HDF5's diagnostic and API strings ("HDF5-DIAG", `H5Fcreate`) are in the gateway's file
alone, on all three systems: on Windows in `bin/gateway.exe` of the package 2030+b408bed2 (7.14 MB) and in none of
`engine.exe`, `recorder.exe` or `soundcardlab.exe`; on Android in `libgateway.so` of APK 2029+742dca1a (8.98 MB) and in
none of `libengine.so`, `librecorder.so`, `libscmfft.so`, `libscmbridge.so` or `libc++_shared.so`; on Linux in the
gateway, as Section 178.1 found from the linker's maps (2.48 MB of the Windows gateway's 9.40 MB at 1972+3e8ceef9,
Table 406). On Android the functions whose names begin with `H5`, `h5` or `hdf5` in the unstripped `libgateway.so`
that `build_apk.sh` keeps beside that APK add up to 2.73 MB of its 6.31 MB of sized symbols (`llvm-nm -S`), about as on
Windows; HDF5's few helpers named otherwise make this a lower bound.

**Why a shared library would not pay.** Section 178.2's rule holds: a shared library holds the whole library once,
where a static link copies into each program only the parts it calls, so it saves only where several programs link
the same library. FFTW was in three programs on the desktop, the FFT layer in the engine and the gateway on the phone;
HDF5 is in one program everywhere. A shared HDF5 would hold every part of HDF5 that it exports, those the gateway never
calls included, plus on Windows its own copy of the static C runtime (about the 0.21 MB Section 178.2 counts for a
shared FFTW), so the package and the APK would grow; Table 407 lists it as "not proposed" for that reason. It would
also add a file to load beside the gateway on each system, and on Windows, where every program and DLL carries its own
static runtime (`/MT`) and so its own heap, any memory HDF5 hands back would have to be freed through HDF5
(`H5free_memory`) rather than by the gateway; the gateway calls no HDF5 function that returns memory to free today,
but later code would have to keep to that.

**When it would.** A shared HDF5 would start to pay if a second program linked HDF5, for instance a recorder that
wrote HDF5 itself (it writes raw, WAV and RF64 now, the gateway converting to HDF5), or if a user should be able to
replace HDF5 in an unpacked desktop package without rebuilding, as `scmfft.dll` and `libscmfft.so` can be replaced.
Neither is asked for, so HDF5 stays linked into the gateway. Nothing was changed.
"""


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=inp)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def norm(b):
    return b.replace(b"\r\n", b"\n")


head = git("rev-parse", "HEAD").decode().strip()
blobs = {f: norm(Path(f).read_bytes()) for f in OWN}
base = {f: git("show", f"{head}:{f}") for f in (PLAN, README)}
plan = base[PLAN].decode("utf-8")
cut = plan.index("\n## 179. ")
last = plan.rfind("\n### 178.", 0, cut)
if not plan.startswith("\n### 178.10 ", last) or "### 178.11 " in plan:
    sys.exit("178.10 is not the last subsection of Section 178, or a 178.11 is there already")
blobs[PLAN] = (plan[:cut].rstrip("\n") + "\n" + SECTION + plan[cut:]).encode("utf-8")
readme = base[README].decode("utf-8")
if "`hdf5_shared/" in readme:
    sys.exit("README: the rows are there already")
blobs[README] = (readme.rstrip("\n") + "\n" + ROWS).encode("utf-8")

fd, idx = tempfile.mkstemp(prefix="scm-index-")
os.close(fd)
os.remove(idx)
env = dict(os.environ, GIT_INDEX_FILE=idx)
git("read-tree", head, env=env)
for f, data in blobs.items():
    mode = (git("ls-tree", head, "--", f).decode().split() or ["100644"])[0]
    sha = git("hash-object", "-w", "--stdin", f"--path={f}", inp=data).decode().strip()
    git("update-index", "--add", "--cacheinfo", f"{mode},{sha},{f}", env=env)
tree = git("write-tree", env=env).decode().strip()
c = git("commit-tree", tree, "-p", head, "-F", sys.argv[1]).decode().strip()
os.remove(idx)
if set(git("diff", "--name-only", head, c).decode().split()) != set(blobs):
    sys.exit("the commit's paths differ from the files meant")
git("update-ref", "-m", "commit: plan 178.11", "refs/heads/main", c, head)
for f, old in base.items():
    w = Path(f).read_bytes()
    if norm(w) == norm(old):
        t = Path(f + ".tmp-178-11")
        t.write_bytes(blobs[f].replace(b"\n", b"\r\n") if b"\r\n" in w else blobs[f])
        os.replace(t, f)
    elif norm(w) != blobs[f]:
        print(f"{f}: the working file held other edits: left as it is, the change is in the commit only")
lock = Path(".git/index.lock")
if lock.exists() and lock.stat().st_size == 0:
    lock.unlink()
subprocess.run(["git", "reset", "-q", "--", *blobs], capture_output=True)
bad = [f for f in blobs if git("cat-file", "blob", f"{c}:{f}") != blobs[f]]
print("main ->", c[:8], "| blobs:", "as meant" if not bad else bad)
