"""Plan Section 178.7, the FFT library on Android, committed through a private index: section178_7.md appended after
178.6 (refused while a 178.7 exists or when 178.6 is not the plan's last subsection), this work's rows appended after
the last fft_library row of scripts_archive/README.md, and the scripts from their working files; every committed blob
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
AL = "notes/framework/scripts_archive/fft_library/"
SCRIPTS = [AL + n for n in ("section178_7.md", "android_fft_sizes.sh", "commit_section178_7.py")]
STATE = pathlib.Path(".git") / "section178_7_head"
ROWS = [
    "| `fft_library/android_fft_sizes.sh` | The FFT code in the Android app's libraries (PFFFT, pocketfft, the layer), "
    "the JNI bridge's C++ runtime and unwinder, from the NDK's `llvm-nm`, and the NDK's `libc++_shared.so` stripped "
    "and "
    "compressed. Run on the Linux test computer. Arguments: the APK's symbols folder, the NDK folder. | Printed; plan "
    "178.7 |",
    "| `fft_library/section178_7.md` | The text of plan Section 178.7 as appended. | Historical |",
    "| `fft_library/commit_section178_7.py` | Section 178.7 and these rows committed through a private index from "
    "HEAD's "
    "text. Arguments: `prepare`, `finish`. Run from the repository's root. | Historical |",
]
MSG = """Plan 178.7: the FFT library on Android as well, possible and small in size

The user asked why 178.4 keeps the FFT layer linked in on Android, when a shared library there would let FFT
libraries under other licences be swapped in. 178.4's sentence was a judgment of size, not a limit: the app
already loads each program as a library, and Android's linker finds a needed library in the app's folder since
API 18. Measured in the APK of 1972+3e8ceef9 (llvm-nm): 230.5 and 230.7 kB of FFT code in the engine's and the
gateway's libraries (pocketfft 208.7, PFFFT 17.9, the layer 4 kB); a library would save about 147 kB unpacked
against the 83.5 kB of C++ runtime and unwinder that the bridge, built the same way, carries; about 1 % of the
libraries. The licence follows what the APK carries; the library changes only what is rebuilt to change it, and the
swap is made when the APK is packed, not on the phone. FFTW on the phone would also need its measurement in the
engine's service. What it takes: the gateway importing the engine's library across Android's two CMake builds,
${ORIGIN} run paths for the adb programs (API 24), the APK and its checks. The NDK's one-runtime rule against the
app's four statically linked runtimes (C functions alone cross; libc++_shared.so is 1.42 MB stripped) recorded as
a question of its own. Cases A (as now) and B for the user. Nothing in the code changed.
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
    if "\n### 178.7 " in text:
        raise SystemExit("the plan already has a 178.7")
    k = text.rfind("\n### ")
    if not text[k:].startswith("\n### 178.6 ") or text.find("\n## ", k) >= 0:
        raise SystemExit("178.6 is not the plan's last subsection: look where 178.7 belongs")
    sub = (HERE / "section178_7.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n") + "\n"
    return text.rstrip("\n") + "\n\n" + sub


def edit_readme(text):
    if "fft_library/section178_7.md" in text:
        raise SystemExit("the README already has these rows")
    lines = text.split("\n")
    last = max(i for i, line in enumerate(lines) if line.startswith("| `fft_library/"))
    return "\n".join(lines[:last + 1] + ROWS + lines[last + 1:])


EDITS = {PLAN: edit_plan, README: edit_readme}


def wanted(head):
    head_text = lambda p: lf(git("cat-file", "-p", f"{head}:{p}")).decode("utf-8")
    want = {path: edit(head_text(path)).encode("utf-8") for path, edit in EDITS.items()}
    for path in SCRIPTS:
        want[path] = lf(pathlib.Path(path).read_bytes())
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
    if len(sys.argv) == 2 and sys.argv[1] == "prepare":
        prepare()
    elif len(sys.argv) == 2 and sys.argv[1] == "finish":
        finish()
    else:
        raise SystemExit(__doc__)
