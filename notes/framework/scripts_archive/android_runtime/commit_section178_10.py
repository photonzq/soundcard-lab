"""Plan Section 178.10, the Android build's default after 178.9's trial (commit a7b8993e, which
commit_android_shared.py made), with the licences considered, committed to main through a private index:
section178_10.md appended after 178.9 (refused while a 178.10 exists or when 178.9 is not the plan's last subsection),
this work's rows appended to scripts_archive/README.md, and the scripts from their working files; every committed blob
checked, the shared index given the new blobs for these paths alone, and the working plan and README written with the
committed text where they held HEAD's. The identity is the repository's own.

  prepare     writes the tree on HEAD and prints it with the diff's files
  finish      commits it on the HEAD it was built from and moves main only from that HEAD

Run from the repository root.
"""
import os
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
AL = "notes/framework/scripts_archive/android_runtime/"
SCRIPTS = [AL + n for n in ("android_shared_edits.txt", "make_llvm_licence.py", "commit_android_shared.py",
                            "default_run.sh", "section178_10.md", "commit_section178_10.py")]
FIGURES = []
STATE = pathlib.Path(".git") / "section178_10_head"
ROWS = """
## The Android build's default: the FFT library and the trimmed shared runtime, LLVM's licence in the app (`android_runtime/`, plan Section 178.10)

| Script | Purpose | Output |
|---|---|---|
| `android_runtime/android_shared_edits.txt` | The code's edits for the default, each an OLD block of HEAD's text and its NEW: the Android presets, `engine/CMakeLists.txt` and `gateway/CMakeLists.txt` (`SCM_FFT_LIBRARY`), `build_android.sh`, `android/build_apk.sh`, `engine/src/fft.h`, `packaging/web_licenses.cmake`, `licenses/README.txt` and `BUILDING.md`. | Read by `commit_android_shared.py` |
| `android_runtime/make_llvm_licence.py` | Writes `licenses/LLVM-runtimes-LICENSE.txt`: a header, then the LLVM project's `LICENSE.TXT` of libc++, libc++abi, libunwind and compiler-rt (release 21.1.0) unchanged. Arguments: the folder of the four texts, the repository's root. | `licenses/LLVM-runtimes-LICENSE.txt` |
| `android_runtime/commit_android_shared.py` | Commit a7b8993e: the edits file applied to HEAD's text, with `android/trim_cxx_runtime.sh` and the licence file added, through a private index. `prepare` commits without moving main, so that the commit can be built first; `finish` moves main. Run from the repository's root. | Historical |
| `android_runtime/default_run.sh` | On the Linux test computer, builds the APK of an export of the prepared commit (`build_apk.sh --build --debuggable`) in a build root of its own; nothing installed. Arguments: the work folder, the Android HOME, the keystore, the build number, the commit. | `<work>/logs`, the APK |
| `android_runtime/section178_10.md` | The text of plan Section 178.10 as appended. | Historical |
| `android_runtime/commit_section178_10.py` | Section 178.10, these rows and the scripts committed through a private index from HEAD's text. Arguments: `prepare`, `finish`. Run from the repository's root. | Historical |
"""
MSG = """Plan 178.10: the FFT library and the trimmed runtime by default on Android, LLVM's licence in the app

As built in a7b8993e: the APK of 2019+a7b8993e from an export of the commit has no compiler warnings, its libraries
take 131 of the NDK runtime's 2337 symbols and resolve every symbol, and come to 9,835,008 bytes stripped, the
trial's to the byte (12.318 MB before); the APK is 5.411 MB. The licences: the APK's libc++_shared.so is a copy of
LLVM's libc++ and libc++abi, which the LLVM exception (for runtime code embedded into one's own object code) does
not cover, so Apache 2.0's Section 4 applies, and the legacy NCSA and MIT licences ask for the notices in any case,
also for the builtins and libunwind that the NDK links into every library; the app now carries the four libraries'
LICENSE.TXT texts. libscmfft.so changes no licence. Programs run from adb's shell need libscmfft.so and the NDK's
whole libc++_shared.so beside them. Not installed on the phone; the user ran the trial APK.
"""


def git(*args, data=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], input=data, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args[:3])} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout


def lf(b):
    if b"\0" in b:
        raise SystemExit("a NUL byte: the file was read stale")
    return b.replace(b"\r\n", b"\n")


def edit_plan(text):
    if "\n### 178.10 " in text:
        raise SystemExit("the plan already has a 178.10")
    k = text.rfind("\n### ")
    if not text[k:].startswith("\n### 178.9 ") or text.find("\n## ", k) >= 0:
        raise SystemExit("178.9 is not the plan's last subsection: look where 178.10 belongs")
    sub = (HERE / "section178_10.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n") + "\n"
    return text.rstrip("\n") + "\n\n" + sub


def edit_readme(text):
    if "(`android_runtime/`, plan Section 178.10)" in text:
        raise SystemExit("the README already has these rows")
    return text.rstrip("\n") + "\n" + ROWS


EDITS = {PLAN: edit_plan, README: edit_readme}


def wanted(head):
    head_text = lambda p: lf(git("cat-file", "-p", f"{head}:{p}")).decode("utf-8")
    want = {path: edit(head_text(path)).encode("utf-8") for path, edit in EDITS.items()}
    for path in SCRIPTS:
        want[path] = lf(pathlib.Path(path).read_bytes())
    for path in FIGURES:
        want[path] = pathlib.Path(path).read_bytes()
    return want


def blob(data):
    return git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()


def prepare():
    head = git("rev-parse", "HEAD").decode().strip()
    want = wanted(head)
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(pathlib.Path(tmp) / "index"))
        git("read-tree", head, env=env)
        for path, data in want.items():
            git("update-index", "--add", "--cacheinfo", f"100644,{blob(data)},{path}", env=env)
        tree = git("write-tree", env=env).decode().strip()
    STATE.write_text(head + "\n" + tree + "\n")
    print("tree", tree, "on", head[:8])
    print(git("diff-tree", "-r", "--stat=150", head, tree).decode())


def finish():
    head, tree = STATE.read_text().split()
    now = git("rev-parse", "HEAD").decode().strip()
    if now != head:
        raise SystemExit(f"main moved from {head[:8]} to {now[:8]}: prepare again")
    want = wanted(head)
    new = git("commit-tree", tree, "-p", head, "-F", "-", data=MSG.encode()).decode().strip()
    for path, data in want.items():
        if git("cat-file", "-p", f"{new}:{path}") != data:
            raise SystemExit(f"committed blob of {path} differs from its text")
    git("update-ref", "refs/heads/main", new, head)
    for path, data in want.items():
        git("update-index", "--add", "--cacheinfo", f"100644,{blob(data)},{path}")
    for path in EDITS:  # the working file takes the committed text where it held HEAD's
        p = pathlib.Path(path)
        raw = p.read_bytes()
        if lf(raw) == lf(git("cat-file", "-p", f"{head}:{path}")):
            p.write_bytes(want[path].replace(b"\n", b"\r\n") if b"\r\n" in raw else want[path])
        else:
            print(f"{path} differs from HEAD's text in the working tree: left as it is")
    STATE.unlink()
    print("commit", new[:8])


if __name__ == "__main__":
    commands = {"prepare": prepare, "finish": finish}
    if len(sys.argv) == 2 and sys.argv[1] in commands:
        commands[sys.argv[1]]()
    else:
        raise SystemExit(__doc__)
