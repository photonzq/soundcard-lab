"""The Android build's default after plan Section 178.9's trial (Section 178.10): the FFT layer as libscmfft.so and the
app's own trimmed libc++_shared.so in place of the static C++ runtime, with LLVM's licence among the app's licences.
Committed to main through a private index: every OLD block of android_shared_edits.txt replaced, exactly once, in
HEAD's text of its file, and two new files taken from the working tree (android/trim_cxx_runtime.sh,
licenses/LLVM-runtimes-LICENSE.txt, which make_llvm_licence.py writes). The identity is the repository's own.

  prepare     writes the tree on HEAD and commits it without moving main, so that the commit can be exported and
              built first; prints the commit and the diff's files
  finish      moves main to that commit, only from the HEAD it was built on; gives the shared index the new blobs for
              these paths alone and writes the working files with the committed text where they held HEAD's

Run from the repository root.
"""
import os
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
EDITS_FILE = HERE / "android_shared_edits.txt"
NEW_FILES = ["android/trim_cxx_runtime.sh", "licenses/LLVM-runtimes-LICENSE.txt"]
MODES = {"build_android.sh": "100755"}
STATE = pathlib.Path(".git") / "android_shared_head"
MSG = """Android: the FFT layer as libscmfft.so and a trimmed shared C++ runtime by default

The user tried plan 178.9's case B and D APK on the phone and asked to make it the default. The Android presets
build the engine's FFT layer as libscmfft.so (SCM_FFT_SHARED) and link the libraries against the shared C++ runtime
(ANDROID_STL c++_shared); the gateway, a CMake project of its own in that build, imports the engine's libscmfft.so
(SCM_FFT_LIBRARY, which build_android.sh gives). build_apk.sh packs libscmfft.so and links the APK's
libc++_shared.so from the NDK's static libc++ and libc++abi with only the symbols the libraries take
(android/trim_cxx_runtime.sh), then checks that every library's undefined symbols are defined by a library it
names. The trial measured the libraries stripped at 9.835 MB against 12.318 MB, the APK at 5.407 against 6.390 MB.

A libc++_shared.so in the APK is a copy of libc++ itself, which the LLVM exception, made for runtime code
embedded into one's own compiled code, does not cover: the app's licences now carry LLVM's licence texts for
libc++, libc++abi, libunwind and compiler-rt (licenses/LLVM-runtimes-LICENSE.txt, LLVM 21.1.0's LICENSE.TXT
files, which match the NDK's NOTICE.toolchain), and its README.txt names them. Desktop builds are unchanged.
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


def edits():
    """(path, old, new) in the file's order; a block is '==== FILE <path>', '<<<< OLD', its lines, '>>>> NEW', its
    lines, '==== END'."""
    out = []
    lines = lf(EDITS_FILE.read_bytes()).decode("utf-8").split("\n")
    i = 0
    while i < len(lines):
        if not lines[i].startswith("==== FILE "):
            if lines[i].strip():
                raise SystemExit(f"edits file, line {i + 1}: outside a block")
            i += 1
            continue
        path = lines[i][len("==== FILE "):].strip()
        if lines[i + 1] != "<<<< OLD":
            raise SystemExit(f"edits file, line {i + 2}: no OLD")
        j = lines.index(">>>> NEW", i + 2)
        k = lines.index("==== END", j + 1)
        out.append((path, "\n".join(lines[i + 2:j]) + "\n", "\n".join(lines[j + 1:k]) + "\n"))
        i = k + 1
    return out


def wanted(head):
    texts = {}
    for path, old, new in edits():
        if path not in texts:
            texts[path] = lf(git("cat-file", "-p", f"{head}:{path}")).decode("utf-8")
        n = texts[path].count(old)
        if n != 1:
            raise SystemExit(f"{path}: an OLD block occurs {n} times in HEAD's text:\n{old}")
        texts[path] = texts[path].replace(old, new)
    want = {path: text.encode("utf-8") for path, text in texts.items()}
    for path in NEW_FILES:
        if git("ls-tree", head, path).strip():
            raise SystemExit(f"{path} is already in HEAD")
        want[path] = lf(pathlib.Path(path).read_bytes())
    return want


def blob(data):
    return git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()


def mode(head, path):
    entry = git("ls-tree", head, path).decode().split()
    return entry[0] if entry else MODES.get(path, "100644")


def prepare():
    head = git("rev-parse", "HEAD").decode().strip()
    want = wanted(head)
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(pathlib.Path(tmp) / "index"))
        git("read-tree", head, env=env)
        for path, data in want.items():
            git("update-index", "--add", "--cacheinfo", f"{mode(head, path)},{blob(data)},{path}", env=env)
        tree = git("write-tree", env=env).decode().strip()
    new = git("commit-tree", tree, "-p", head, "-F", "-", data=MSG.encode()).decode().strip()
    for path, data in want.items():
        if git("cat-file", "-p", f"{new}:{path}") != data:
            raise SystemExit(f"committed blob of {path} differs from its text")
    STATE.write_text(head + "\n" + new + "\n")
    print("commit", new, "on", head[:8], "(main not moved)")
    print(git("diff-tree", "-r", "--stat=150", head, new).decode())


def finish():
    head, new = STATE.read_text().split()
    now = git("rev-parse", "HEAD").decode().strip()
    if now != head:
        raise SystemExit(f"main moved from {head[:8]} to {now[:8]}: prepare again")
    want = wanted(head)
    for path, data in want.items():
        if git("cat-file", "-p", f"{new}:{path}") != data:
            raise SystemExit(f"committed blob of {path} differs from its text now: prepare again")
    git("update-ref", "refs/heads/main", new, head)
    for path, data in want.items():
        git("update-index", "--add", "--cacheinfo", f"{mode(head, path)},{blob(data)},{path}")
    for path, data in want.items():  # the working file takes the committed text where it held HEAD's
        if path in NEW_FILES:
            continue
        p = pathlib.Path(path)
        raw = p.read_bytes()
        if lf(raw) == lf(git("cat-file", "-p", f"{head}:{path}")):
            p.write_bytes(data.replace(b"\n", b"\r\n") if b"\r\n" in raw else data)
        else:
            print(f"{path} differs from HEAD's text in the working tree: left as it is")
    STATE.unlink()
    print("main at", new[:8])


if __name__ == "__main__":
    commands = {"prepare": prepare, "finish": finish}
    if len(sys.argv) == 2 and sys.argv[1] in commands:
        commands[sys.argv[1]]()
    else:
        raise SystemExit(__doc__)
