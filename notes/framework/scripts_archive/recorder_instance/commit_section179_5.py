"""Plan Section 179.5, the recorder's --instance as built (the code commit made by commit_recorder_instance.py),
committed to main through a private index: section179_5.md appended after 179.4 (refused while a 179.5 exists or when
179.4 is not the plan's last subsection), this work's rows appended to scripts_archive/README.md, and the scripts from
their working files; every committed blob checked, the shared index given the new blobs for these paths alone, and
the working plan and README written with the committed text where they held HEAD's. The identity is the repository's
own.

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
AL = "notes/framework/scripts_archive/recorder_instance/"
SCRIPTS = [AL + n for n in ("instance_edits.txt", "commit_recorder_instance.py", "commit_message.txt",
                            "instance_run.sh", "section179_5.md", "commit_section179_5.py")]
FIGURES = []
STATE = pathlib.Path(".git") / "section179_5_head"
ROWS = """
## The recorder's --instance (`recorder_instance/`, plan Section 179.5)

| Script | Purpose | Output |
|---|---|---|
| `recorder_instance/instance_edits.txt` | The edits, each an OLD block of HEAD's text and its NEW: the recorder's `--instance` and the instance in its status (`gateway/recorder/recorder_main.cpp`), the gateway passing it and listing its own instance's recorders (`gateway/src/record.cpp`), `interfaces.md` and `recording_guide.md`. | Read by `commit_recorder_instance.py` |
| `recorder_instance/commit_recorder_instance.py` | The code commit of 179.5: the edits file applied to HEAD's text through a private index. `prepare` commits without moving main, so that the commit can be built first; `finish` moves main. Run from the repository's root. | Historical |
| `recorder_instance/commit_message.txt` | That commit's message, which `commit_recorder_instance.py` reads. | Historical |
| `recorder_instance/instance_run.sh` | On the Linux test computer, builds the Linux package of an export of the prepared commit, unpacks it without installing it, runs the recorder with bad, missing and given instances against no engine and against an engine of instance 2 without audio devices, then compiles the Android programs. Arguments: the work folder, the Android HOME, the build number, the commit. | `<work>/logs` |
| `recorder_instance/section179_5.md` | The text of plan Section 179.5 as appended. | Historical |
| `recorder_instance/commit_section179_5.py` | Section 179.5, these rows and the scripts committed through a private index from HEAD's text. Arguments: `prepare`, `finish`. Run from the repository's root. | Historical |
"""
MSG = """Plan 179.5: the recorder takes --instance, and each gateway lists its own instance's recorders

As built in the commit before. The recorder's --instance K sets the instance before it attaches and goes into its
status; the gateway passes it from instance 2 on and lists only its own instance's statuses, a status without the
field counting as instance 1; the status folder stays shared, since Linux's recorder --stop PID needs PID.json there.
Checked: on the Linux test computer the recorder refused bad values, found no engine for either instance with none
running, and with an engine of instance 2 without audio devices found it on --instance 2 and none on instance 1; the
Android programs compiled; MSVC's syntax check passed. The gateway's two changes were read, not run.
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
    if "\n### 179.5 " in text:
        raise SystemExit("the plan already has a 179.5")
    k = text.rfind("\n### ")
    if not text[k:].startswith("\n### 179.4 ") or text.find("\n## ", k) >= 0:
        raise SystemExit("179.4 is not the plan's last subsection: look where 179.5 belongs")
    sub = (HERE / "section179_5.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n") + "\n"
    return text.rstrip("\n") + "\n\n" + sub


def edit_readme(text):
    if "(`recorder_instance/`, plan Section 179.5)" in text:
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
