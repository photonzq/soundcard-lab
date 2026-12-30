"""Plan 178.7's paragraph on the C++ runtime extended, as the user asked whether libc++_shared.so comes with Android so
that the app could link against it (it does not: the APK would carry it), whether all the app's libraries sharing one
libc++_shared.so would be acceptable (measured against the runtime each library links in now), and whether a shared
runtime built by the app could keep only the symbols its libraries use (estimated from their union); cases C and D
added to 178.7's cases. The text is section178_7_runtime.md's, in parts marked "=== NAME", each rewrapped at 120
characters; the same text replaces the paragraph and the cases in section178_7.md. Committed through a private index
from HEAD's text; the working plan, section178_7.md and the README take the committed text where they held HEAD's.

  show        prints the new text of 178.7 from the runtime's paragraph on
  prepare     writes the tree on HEAD and prints it with the diff's files
  finish      commits it on the HEAD it was built from and moves main only from that HEAD

Run from the repository root.
"""
import os
import pathlib
import subprocess
import sys
import tempfile
import textwrap

HERE = pathlib.Path(__file__).resolve().parent
PLAN = "notes/framework/framework_plan.md"
AL = "notes/framework/scripts_archive/fft_library/"
MD = AL + "section178_7.md"
README = "notes/framework/scripts_archive/README.md"
FILES = [AL + n for n in ("commit_section178_7_runtime.py", "section178_7_runtime.md", "android_runtime_sizes.sh")]
STATE = pathlib.Path(".git") / "section178_7_runtime_head"
OLD_END = "This is left as it is, and recorded\n  for the user.\n"
OLD_CASES_END = "    the run path for the programs run from adb, and the changes to the APK and its checks above.\n"
OLD_LAST_START = "  B is worth its work if more than one FFT library"
ROWS = [
    "| `fft_library/android_runtime_sizes.sh` | How much of the C++ runtime each of the Android app's libraries "
    "carries linked in, from the NDK's `llvm-nm` (the archives' own code and data, and what `libc++_shared.so` "
    "exports), their union, `libc++_shared.so` stripped and compressed, and the recorder's locales and streams. Run on "
    "the Linux test computer. Arguments: the APK's symbols folder, the NDK folder. | Printed; plan 178.7 |",
    "| `fft_library/section178_7_runtime.md` | The parts of plan 178.7 that the runtime's commit wrote, as written. | "
    "Historical |",
    "| `fft_library/commit_section178_7_runtime.py` | Plan 178.7's paragraph on the C++ runtime extended "
    "(`libc++_shared.so` is not part of Android; one shared runtime, the NDK's or the app's own, measured against the "
    "runtimes linked in) and its cases C and D. Arguments: `show`, `prepare`, `finish`. Run from the "
    "repository's root. "
    "| Historical |",
]
MSG = """Plan 178.7: the C++ runtime on Android, the NDK's shared one or one of the app's own

The user asked whether libc++_shared.so comes with Android so that the app could link against it: it does not
(the NDK's guide: libc++ is not a system library, libc++_shared.so must be included in the app; no C++ library in
the NDK's list of system libraries; Android's linker refuses non-NDK platform libraries from API 24; the NDK's
libc++ names its classes in std::__ndk1). Then whether all the app's libraries could share one: linked in, the
runtime takes 79.3, 369.8, 367.5 and 58.4 kB of the engine's, the gateway's, the recorder's and the bridge's
libraries (874.9 kB, android_runtime_sizes.sh), against 1423.1 kB for libc++_shared.so stripped, about 548 kB more
(case C). Then whether a shared runtime built by the app could keep only the symbols used: their union is 369.6 kB
in 2376 symbols, at most 2103 exported (107.6 kB of names), so such a runtime would come to about 0.37 to 0.53 MB,
0.35 to 0.5 MB less than now, an estimate, made anew and checked in every build (case D). Most of the gateway's and
the recorder's runtime is locales and streams (about 259 and 69 kB in the recorder), from <fstream> and <sstream> in
six gateway sources. Nothing in the code changed.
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


def parts():
    """The marked parts of section178_7_runtime.md, each joined into one line of words."""
    out, name = {}, None
    for line in (HERE / "section178_7_runtime.md").read_text(encoding="utf-8").splitlines():
        if line.startswith("=== "):
            name = line[4:].strip()
            out[name] = []
        elif name is not None:
            out[name].append(line)
    return {k: " ".join(" ".join(v).split()) for k, v in out.items()}


def wrap(words, first, rest):
    return "\n".join(textwrap.wrap(words, 120, initial_indent=first, subsequent_indent=rest, break_long_words=False,
                                   break_on_hyphens=False)) + "\n"


def edit_178_7(text):
    p = parts()
    start = text.find("- **The C++ runtime, a question of its own.**")
    end = text.find("- **The cases for the user.**", start)
    if start < 0 or end < 0 or "std::__ndk1" in text[start:end]:
        raise SystemExit("178.7's runtime paragraph not found, or extended already")
    para = text[start:end]
    cut = para.find("The guide's alternative,")
    if cut < 0 or not para.endswith(OLD_END):
        raise SystemExit("the paragraph's last sentences are not as written")
    para = wrap(" ".join(para[2:cut].split()) + " " + p["NEW"], "- ", "  ")
    cases = text[end:]
    last = cases.find(OLD_LAST_START)
    if cases.count(OLD_CASES_END) != 1 or last < 0 or "\n### " in cases or "\n## " in cases:
        raise SystemExit("178.7's cases are not as written, or 178.7 is not the plan's end")
    cases = cases[:last].replace(OLD_CASES_END, OLD_CASES_END + wrap(p["CASE_C"], "  - ", "    ")
                                 + wrap(p["CASE_D"], "  - ", "    "), 1) + wrap(p["LAST"], "  ", "  ")
    return text[:start] + para + cases


def edit_readme(text):
    if "commit_section178_7_runtime.py" in text:
        raise SystemExit("the README already has the rows")
    lines = text.split("\n")
    last = max(i for i, line in enumerate(lines) if line.startswith("| `fft_library/"))
    return "\n".join(lines[:last + 1] + ROWS + lines[last + 1:])


EDITS = {PLAN: edit_178_7, MD: edit_178_7, README: edit_readme}


def wanted(head):
    head_text = lambda p: lf(git("cat-file", "-p", f"{head}:{p}")).decode("utf-8")
    want = {path: edit(head_text(path)).encode("utf-8") for path, edit in EDITS.items()}
    for path in FILES:
        want[path] = lf(pathlib.Path(path).read_bytes())
    return want


def blob(data):
    return git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()


def show():
    head = git("rev-parse", "HEAD").decode().strip()
    text = edit_178_7(lf(git("cat-file", "-p", f"{head}:{MD}")).decode("utf-8"))
    print(text[text.find("- **The C++ runtime"):])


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
    commands = {"show": show, "prepare": prepare, "finish": finish}
    if len(sys.argv) == 2 and sys.argv[1] in commands:
        commands[sys.argv[1]]()
    else:
        raise SystemExit(__doc__)
