"""Plan Section 178.9, the trial on Android of the FFT layer as libscmfft.so, a trimmed shared C++ runtime, and the
static runtime hidden, with the four cases' sizes, committed to main through a private index: section178_9.md appended
after 178.8 (refused while a 178.9 exists or when 178.8 is not the plan's last subsection), this work's rows appended
to scripts_archive/README.md, and the scripts and Figure 522 from their working files; every committed blob checked,
the shared index given the new blobs for these paths alone, and the working plan and README written with the
committed text where they held HEAD's. Nothing of the trial is in the code. The identity is the repository's own.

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
SCRIPTS = [AL + n for n in ("trial_patch.py", "trial_run.sh", "trim_cxx_runtime.sh", "trial_sizes.sh",
                            "fig_android_runtime.py", "section178_9.md", "commit_section178_9.py")]
FIGURES = ["notes/framework/figures/framework_android_runtime.png"]
STATE = pathlib.Path(".git") / "section178_9_head"
ROWS = """
## The Android libraries: the FFT library, a trimmed shared runtime, the static runtime hidden (`android_runtime/`, plan Section 178.9)

| Script | Purpose | Output |
|---|---|---|
| `android_runtime/trial_patch.py` | Patches an export of the sources for the trial: on Android the FFT layer as `libscmfft.so` (the gateway importing it from the engine's build) and the NDK's shared runtime with `trim_cxx_runtime.sh` in `build_apk.sh`; mode `hidden-static` keeps the static runtime and hides it by `--exclude-libs` with `libscmfft.so`; mode `hidden-only` hides it and changes nothing else. Arguments: the export's root, the mode. | The patched export |
| `android_runtime/trim_cxx_runtime.sh` | Links a `libc++_shared.so` of the app's own from the NDK's static archives with only the symbols the app's libraries take, exported by a version script, then checks that every library's undefined symbols are defined by a library it names. Arguments: the NDK's clang++, the NDK folder, the libraries' folder, the API level. | The trimmed runtime among the libraries |
| `android_runtime/trial_run.sh` | On the Linux test computer, patches an export and builds the trial APK (`build_apk.sh --build --debuggable`) in a build root of its own; nothing installed. Arguments: the work folder, the Android HOME, the keystore, the build number, the commit, the mode. | `<work>/logs`, the APK |
| `android_runtime/trial_sizes.sh` | For APK build folders, each library as packed, stripped of everything and compressed, and the APK's size. Arguments: the NDK folder, then a label and an app-build folder per case. | Printed; Table 410 |
| `android_runtime/fig_android_runtime.py` | Figure 522, the four cases' libraries as stacked bars, from the sizes written in it. | `figures/framework_android_runtime.png` |
| `android_runtime/section178_9.md` | The text of plan Section 178.9 as appended. | Historical |
| `android_runtime/commit_section178_9.py` | Section 178.9, these rows, the scripts and Figure 522 committed through a private index from HEAD's text. Arguments: `prepare`, `finish`. Run from the repository's root. | Historical |
"""
MSG = """Plan 178.9: the static C++ runtime hidden on Android saves 2 MB, B and D 0.5 MB more

The user asked to try 178.7's cases B (libscmfft.so) and D (a trimmed shared C++ runtime of the app's own) on
Android and to measure. Trial APKs of 2014+c84f14e2 built on exports on the Linux test computer (nothing in the
code): the libraries take 131 of libc++_shared.so's 2337 symbols, and the runtime linked from the NDK's archives
with those as roots is 288 kB stripped, every library's symbols resolved. Today's libraries export the static
runtime (2314 libc++ symbols in the gateway, 1831 in the recorder), which keeps unused parts alive; hidden by
--exclude-libs (case E) the locale facets go entirely and the recorder falls from 1.70 to 0.83 MB. Libraries
stripped (Table 410, Figure 522): today 12.318 MB; E 10.336; B and E 10.082; B and D 9.835 (APK 6.390, 5.710,
5.546, 5.407 MB). Corrects 178.7's estimate and 178.8's reason for the locales staying. Not tried on the phone.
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
    if "\n### 178.9 " in text:
        raise SystemExit("the plan already has a 178.9")
    k = text.rfind("\n### ")
    if not text[k:].startswith("\n### 178.8 ") or text.find("\n## ", k) >= 0:
        raise SystemExit("178.8 is not the plan's last subsection: look where 178.9 belongs")
    sub = (HERE / "section178_9.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n") + "\n"
    return text.rstrip("\n") + "\n\n" + sub


def edit_readme(text):
    if "(`android_runtime/`, plan Section 178.9)" in text:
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
