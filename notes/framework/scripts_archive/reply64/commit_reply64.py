"""The commit of the command reply widened from 32 to 64 bytes (command layout version 3; interfaces.md, Section 4),
through a private index. Each file is taken from the working tree (line ends made LF), whose changes were checked to be
this work's alone against main b6a3b724: the script refuses if main changed any of them since. The README is built from
HEAD's text with this work's rows added. Every committed blob is checked, and the shared index given the new blobs for
these paths alone.

  prepare      writes the tree on HEAD and prints it with the diff's files
  finish T     commits tree T on the HEAD it was built from and moves main only from that HEAD

Run from the repository root.
"""
import os
import pathlib
import subprocess
import sys
import tempfile

BASE = "b6a3b724"
AL = "notes/framework/scripts_archive/reply64/"
README = "notes/framework/scripts_archive/README.md"
FILES = [
    "engine/src/command_ring.h", "engine/apps/engine_main.cpp", "engine/src/fra_run.cpp", "engine/src/gen_commands.cpp",
    "engine/src/gen_filter.h", "engine/src/gen_mod.h", "engine/src/harmonics_command.h",
    "engine/src/input_controls_platform.h", "engine/src/lockin.cpp", "engine/src/meters.h", "engine/src/zoom.cpp",
    "engine/diagnostics/command_checks.cpp", "engine/diagnostics/dsp_checks.cpp", "engine/diagnostics/layout_dump.cpp",
    "gateway/src/engine_link.cpp", "frontend/scm_client/layout.py", "frontend/checks/device_loss_live_check.py",
    "notes/framework/interfaces.md",
    AL + "edit_reply_limit.py", AL + "edit_reply_limit_checks.py", AL + "edit_interfaces_reply.py",
    AL + "linux_clang_checks.sh", AL + "commit_reply64.py",
]
ROWS = """
## The engine's reply widened from 32 to 64 bytes (`reply64/`; interfaces.md, Section 4)

| Script | Purpose | Output |
|---|---|---|
| `reply64/edit_reply_limit.py` | The engine's comments, the FRA texts' compile-time bound and dsp_checks' bounds that gave a reply's room as 31 characters (32 bytes) set to 63 (64). Run from the repository's root, once. | The edited files |
| `reply64/edit_reply_limit_checks.py` | The remaining checks that hold particular refusals to a reply's room (command_checks, dsp_checks, device_loss_live_check.py) set to 63 characters. Run once, after the first. | The edited files |
| `reply64/edit_interfaces_reply.py` | interfaces.md: Section 4's record (320 bytes, the reply 64, a spare 32), the header's `layout_version` 3 (it still said 1), a paragraph on the change and its cost, and the four other places that gave 31 characters. | The edited note |
| `reply64/linux_clang_checks.sh` | The change built with clang on the Linux test computer while a copy of the program ran there: `build.sh --compiler clang --checks`, then every engine diagnostic, every gateway check program but `recorder_check` and `rec_trigger_check` (they publish under the real instance's name), `layout_check.py` and the page checks. Arguments: the work folder (the export in `src/`), the logs' folder, optionally a Python with NumPy. | The logs and a `status` file |
| `reply64/commit_reply64.py` | The commit through a private index. Arguments: `prepare`, `finish T`. Run from the repository's root. | Historical |
"""
MSG = ("Engine replies up to 63 characters: CommandRecord.reply widened from 32 to 64 bytes, the record from 256 to "
       "320 bytes (32 spare bytes keep each record on five whole cache lines), command layout version 3 in the engine "
       "and in Python's layout.py; the command mapping grows from 73 728 to 90 112 bytes, 16 KiB more for each "
       "engine, and a command copies 32 bytes more. Replies the engine cut at 31 characters now arrive whole "
       "(persistence could not be set (memory or slot), not every section was staged under this load number and "
       "others). The gateway, which keeps 64 bytes for each reply already, names both versions when it meets an "
       "engine of another build. The comments, the FRA texts' compile-time bound and the checks' bounds say 63 "
       "characters; layout_dump prints the spare field; command_checks checks the record's 320 bytes and the reply's "
       "place. interfaces.md Section 4: the record, the header's layout_version (which still said 1) and a paragraph "
       "on the change and its cost; four other places that gave 31 characters. Checks: on Windows (MSVC, scratch "
       "build folders) every engine diagnostic, gateway check program and page check passed, no warning from these "
       "files; on the Linux test computer with clang 18 the same, but recorder_check and rec_trigger_check (a copy of "
       "the program ran there), 0 warnings, and layout_check.py 296 comparisons with no problem\n")
STATE = pathlib.Path(".git") / "reply64_head"


def git(*args, data=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], input=data, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args[:3])} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout


def lf(b):
    if b"\0" in b:
        raise SystemExit("a NUL byte: the file was read stale")
    return b.replace(b"\r\n", b"\n")


def edit_readme(text):
    if "`reply64/edit_reply_limit.py`" in text:
        raise SystemExit("the README already has these rows")
    return text.rstrip("\n") + "\n" + ROWS


def wanted(head):
    changed = git("diff", "--name-only", BASE, head, "--", *FILES).decode().split()
    if changed:
        raise SystemExit(f"main changed these since {BASE}: {changed}; take their changes in first")
    want = {path: lf(pathlib.Path(path).read_bytes()) for path in FILES}
    want[README] = edit_readme(git("cat-file", "-p", f"{head}:{README}").decode("utf-8")).encode("utf-8")
    return want


def blob(data):
    return git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()


def mode_of(head, path):
    out = git("ls-tree", head, "--", path).decode().split()
    return out[0] if out else "100644"


def prepare():
    head = git("rev-parse", "HEAD").decode().strip()
    want = wanted(head)
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(pathlib.Path(tmp) / "index"))
        git("read-tree", head, env=env)
        for path, data in want.items():
            git("update-index", "--add", "--cacheinfo", f"{mode_of(head, path)},{blob(data)},{path}", env=env)
        tree = git("write-tree", env=env).decode().strip()
    STATE.write_text(head + "\n")
    print("tree", tree, "on", head[:8])
    print(git("diff-tree", "-r", "--stat=120", head, tree).decode())


def finish(tree):
    head = STATE.read_text().strip()
    now = git("rev-parse", "HEAD").decode().strip()
    if now != head:
        raise SystemExit(f"main moved from {head[:8]} to {now[:8]}: prepare again")
    if "@MSG@" in MSG:
        raise SystemExit("the message is not written yet")
    new = git("commit-tree", tree, "-p", head, "-F", "-", data=MSG.encode()).decode().strip()
    git("update-ref", "refs/heads/main", new, head)
    STATE.unlink()
    for path, data in wanted(head).items():
        if git("cat-file", "-p", f"{new}:{path}") != data:
            raise SystemExit(f"committed blob of {path} differs from its text")
        git("update-index", "--add", "--cacheinfo", f"{mode_of(new, path)},{blob(data)},{path}")
    print("commit", new[:8])


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "prepare":
        prepare()
    elif len(sys.argv) == 3 and sys.argv[1] == "finish":
        finish(sys.argv[2])
    else:
        raise SystemExit(__doc__)
