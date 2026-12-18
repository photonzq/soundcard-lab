"""Commits the lock-in stream's 24 channels in lockin_end_to_end_check.py and interfaces.md, the suite script's check
list, Section 37.5's note and these scripts, each blob written from an ordinary read of the file (git's own read on
this Drive checkout can give stale bytes) and keeping the mode HEAD gives it; the scripts archive's index as HEAD's
plus this change's rows after the suite's (insert_rows), through a temporary index (TEMP_INDEX) built from HEAD; the
branch moves only if it is still at HEAD. Run from the repository root with the repository's own identity set; run as
`--readme-only` it only adds the rows to the index in the working tree."""
import os
import pathlib
import subprocess
import sys

D = "notes/framework/scripts_archive/linux_port/"
FILES = ["frontend/checks/lockin_end_to_end_check.py", "notes/framework/interfaces.md",
         "notes/framework/framework_plan.md"] + [D + n for n in [
             "e2e_suite_linux.sh", "fix_lockin_stream_24.py", "notes_lockin_stream_24.py", "commit_lockin_stream_24.py"]]
README = "notes/framework/scripts_archive/README.md"
ANCHOR = "| `linux_port/readme_e2e_suite_linux.py` |"
ROWS = [
    ("fix_lockin_stream_24.py", "`lockin_end_to_end_check.py` asks the lock-in stream's 24 channels and checks the PLLs' columns (NaN while off; PLL 1's frequency, lock and phase error once locked); `interfaces.md`'s lock-in message (kind 4) says 24 channels; `e2e_suite_linux.sh` takes checks to run. Run from the repository root.", "Historical"),
    ("notes_lockin_stream_24.py", "Plan Section 37.5: the lock-in check's failure and its fix, with the run on the same loop. Run from the repository root.", "Historical"),
    ("commit_lockin_stream_24.py", "Commits these files and rows (`--readme-only`: only the rows in the working tree). Run from the repository root.", "Historical"),
]
MSG = (b"Lock-in end-to-end check and interfaces.md kind 4: the stream's 24 channels, the PLLs' columns checked "
       b"(plan Section 37.5)\n")


def insert_rows(text):
    if "linux_port/fix_lockin_stream_24.py" in text:
        raise SystemExit("the rows are there already")
    lines = text.split("\n")
    at = [i for i, l in enumerate(lines) if l.startswith(ANCHOR)]
    if len(at) != 1:
        raise SystemExit("the anchor row not found once")
    rows = [f"| `linux_port/{n}` | {w} | {st} |" for n, w, st in ROWS]
    return "\n".join(lines[:at[0] + 1] + rows + lines[at[0] + 1:])


def git(*args, input=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode()}")
    return r.stdout.decode().strip()


def blob_of(data):
    assert b"\x00" not in data
    b = git("hash-object", "-w", "--stdin", input=data)
    assert subprocess.run(["git", "cat-file", "blob", b], capture_output=True).stdout == data
    return b


if "--readme-only" in sys.argv:
    p = pathlib.Path(README)
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    t = insert_rows(raw.decode("utf-8").replace("\r\n", "\n"))
    p.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print(len(ROWS), "rows")
    sys.exit(0)

old = git("rev-parse", "HEAD")
env = dict(os.environ, GIT_INDEX_FILE=os.environ["TEMP_INDEX"])
git("read-tree", old, env=env)
for path in FILES:
    data = pathlib.Path(path).read_bytes().replace(b"\r\n", b"\n")
    listed = git("ls-tree", old, "--", path)
    mode = listed.split()[0] if listed else "100644"
    git("update-index", "--add", "--cacheinfo", f"{mode},{blob_of(data)},{path}", env=env)
head = subprocess.run(["git", "show", f"{old}:{README}"], capture_output=True).stdout.decode("utf-8")
git("update-index", "--cacheinfo", f"100644,{blob_of(insert_rows(head.replace(chr(13) + chr(10), chr(10))).encode('utf-8'))},{README}",
    env=env)
tree = git("write-tree", env=env)
new = git("commit-tree", tree, "-p", old, input=MSG)
git("update-ref", "refs/heads/main", new, old)
print("commit", new, "on", old)
