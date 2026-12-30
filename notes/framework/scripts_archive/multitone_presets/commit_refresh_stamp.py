"""refresh_package_windows.ps1 given the version of the commit it builds, as the user asked: the build number and the
hash of -Commit passed to the build as SCM_BUILD_NUMBER and SCM_COMMIT, which packaging/scm_version.cmake takes before
it asks git, so that a package names the commit built even when that commit is not main's head or main moves
meanwhile; and the zip of that name unpacked, not the newest zip of the shared build folder, which may be another
build's. Its row in scripts_archive/README.md says so, and this script's row follows it. Committed through a private
index from HEAD's text; the working files take the committed text where they held HEAD's. The identity is the
repository's own.

  show        prints the script as it would be committed
  prepare     writes the tree on HEAD and prints it with the diff's files
  finish      commits it on the HEAD it was built from and moves main only from that HEAD

Run from the repository root.
"""
import os
import pathlib
import subprocess
import sys
import tempfile

AL = "notes/framework/scripts_archive/multitone_presets/"
SCRIPT = AL + "refresh_package_windows.ps1"
README = "notes/framework/scripts_archive/README.md"
ME = AL + "commit_refresh_stamp.py"
EDITS_TXT = AL + "refresh_stamp_edits.txt"
STATE = pathlib.Path(".git") / "refresh_stamp_head"

def fragments():
    """The texts of refresh_stamp_edits.txt: each replacement of the script as OLD n and NEW n, then the README's row
    before and after and this script's row, each part from its marker line to the next."""
    parts, name = {}, None
    for line in (pathlib.Path(__file__).resolve().parent / "refresh_stamp_edits.txt").read_text(
            encoding="utf-8").splitlines():
        if line[:5] in ("<<<< ", ">>>> ", "==== "):
            name = line[5:].strip()
            parts[name] = []
        elif name is not None:
            parts[name].append(line)
    return {k: "\n".join(v) for k, v in parts.items()}


F = fragments()
SCRIPT_REPS = [(F[f"OLD {i}"] + "\n", F[f"NEW {i}"] + "\n") for i in range(1, 6)]
ROW_OLD, ROW_NEW, ROW_ME = F["ROW_OLD"], F["ROW_NEW"], F["ROW_ME"]
MSG = """Scripts archive: refresh_package_windows.ps1 names the commit it builds

As the user asked: the build number and the hash of -Commit go to the build as SCM_BUILD_NUMBER and SCM_COMMIT,
which packaging/scm_version.cmake takes before it asks git. Before, git was asked through GIT_DIR, whose HEAD is
main's head, so a refresh of another commit, or one during which main moved before the build configured, named the
wrong commit. The script also unpacks the zip of that name, soundcardlab-N-HASH-windows-x64.zip, instead of the
newest zip of the shared build folder, which may be another build's, and stops when it is missing. Its row in the
index says so. Nothing in the program changed.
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


def edit_script(text):
    for a, b in SCRIPT_REPS:
        if text.count(a) != 1:
            raise SystemExit(f"refresh_package_windows.ps1: {text.count(a)} matches for {a[:60]!r}")
        text = text.replace(a, b)
    return text


def edit_readme(text):
    if text.count(ROW_OLD) != 1 or "commit_refresh_stamp.py" in text:
        raise SystemExit("the README's row is not as written, or has been edited already")
    text = text.replace(ROW_OLD, ROW_NEW)
    lines = text.split("\n")
    at = next(i for i, line in enumerate(lines) if line.startswith("| `multitone_presets/refresh_package_windows.ps1`"))
    return "\n".join(lines[:at + 1] + [ROW_ME] + lines[at + 1:])


EDITS = {SCRIPT: edit_script, README: edit_readme}


def wanted(head):
    head_text = lambda p: lf(git("cat-file", "-p", f"{head}:{p}")).decode("utf-8")
    want = {path: edit(head_text(path)).encode("utf-8") for path, edit in EDITS.items()}
    for path in (ME, EDITS_TXT):
        want[path] = lf(pathlib.Path(path).read_bytes())
    return want


def blob(data):
    return git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()


def show():
    head = git("rev-parse", "HEAD").decode().strip()
    print(wanted(head)[SCRIPT].decode("utf-8"))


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
