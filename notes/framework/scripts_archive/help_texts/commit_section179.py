"""Plan Section 179, the console programs' help made for each system and proofread (code 08f5fc59, which
commit_help_texts.py made), committed to main through a private index: section179.md appended after Section 178
(refused while a Section 179 exists or when 178.10 is not the plan's last subsection), this work's rows appended to
scripts_archive/README.md, and the scripts and Figure 523 from their working files; every committed blob checked, the
shared index given the new blobs for these paths alone, and the working plan and README written with the committed text
where they held HEAD's. The identity is the repository's own.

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
AL = "notes/framework/scripts_archive/help_texts/"
SCRIPTS = [AL + n for n in ("help_edits.txt", "commit_help_texts.py", "commit_message.txt", "help_run.sh",
                            "fig_help_by_system.py", "section179.md", "commit_section179.py")]
FIGURES = ["notes/framework/figures/framework_help_by_system.png"]
STATE = pathlib.Path(".git") / "section179_head"
ROWS = """
## The console programs' help made for each system and proofread (`help_texts/`, plan Section 179)

| Script | Purpose | Output |
|---|---|---|
| `help_texts/help_edits.txt` | The code's edits: each an OLD block of HEAD's text and its NEW, or a region from a FROM text up to an UPTO text and its NEW, in `engine/apps/engine_main.cpp`, `gateway/src/main.cpp`, `gateway/recorder/recorder_main.cpp` and `launcher/launcher.cpp`. | Read by `commit_help_texts.py` |
| `help_texts/commit_help_texts.py` | Commit 08f5fc59: the edits file applied to HEAD's text through a private index. `prepare` commits without moving main, so that the commit can be built first; `finish` moves main. Run from the repository's root. | Historical |
| `help_texts/commit_message.txt` | The message of commit 08f5fc59, which `commit_help_texts.py` reads. | Historical |
| `help_texts/help_run.sh` | On the Linux test computer, builds the Linux package of an export of the prepared commit, unpacks it without installing it, writes each program's `--help`, `-h` and an unknown option's output with their exit codes, then compiles the Android programs (`build_android.sh`) in a build root of its own. Arguments: the work folder, the Android HOME, the build number, the commit. | `<work>/logs` |
| `help_texts/fig_help_by_system.py` | Figure 523, the options whose help differs by system as a matrix against Windows, Linux and Android (Table 411). | `figures/framework_help_by_system.png` |
| `help_texts/section179.md` | The text of plan Section 179 as appended. | Historical |
| `help_texts/commit_section179.py` | Section 179, these rows, the scripts and Figure 523 committed through a private index from HEAD's text. Arguments: `prepare`, `finish`. Run from the repository's root. | Historical |
"""
MSG = """Plan 179: the console programs' help made for each system and proofread; the recorder serves instance 1 alone

As built in 08f5fc59. Section 179 lists what each help said that its system does not have and what was out of date
(the engine's device_lister, undescribed options, the recorder's --help that printed an error), how each help now
chooses its lines (the system it is built for, SCM_ASIO, fft_backend_measures at run time), Table 411 and Figure
523 of the options whose help differs by system, and the checks: the Linux package's help run on the Linux test
computer, the Android programs compiled and their help strings read from them, the Windows sources compiled in
MSVC's syntax check and the refreshed Windows package's help run. Found beside it: the recorder has no --instance
and attaches to instance 1's engine, so a recording from a second instance's page records the first instance;
the fix is described and left for the user.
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
    if "\n## 179. " in text:
        raise SystemExit("the plan already has a Section 179")
    k = text.rfind("\n### ")
    if not text[k:].startswith("\n### 178.10 ") or text.find("\n## ", k) >= 0:
        raise SystemExit("178.10 is not the plan's last subsection: look where Section 179 belongs")
    sub = (HERE / "section179.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n") + "\n"
    return text.rstrip("\n") + "\n\n" + sub


def edit_readme(text):
    if "(`help_texts/`, plan Section 179)" in text:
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
