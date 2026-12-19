"""Commits plan Section 95.9 (framework_plan.md), Figure 266's PNG, the check's printed output, the scripts of
cal_read_window/, the scripts archive's index and the .gitignore line, through a temporary index (TEMP_INDEX) built from
HEAD. Each blob is written from an ordinary read of the file (git's own read on this Drive checkout can give stale
bytes), text with LF line ends, the PNG as it is, each keeping its mode; the branch moves only if it is still at HEAD.
First adds this script's row to the index of scripts. Run from the repository root with the repository's own identity
set."""
import os
import pathlib
import subprocess

A = "notes/framework/scripts_archive/"
D = A + "cal_read_window/"
TEXT = ["notes/framework/framework_plan.md", A + "README.md", ".gitignore",
        "notes/framework/research_records/cal_read_window/cal_read_window_output.txt"] + [D + n for n in [
            "cal_read_window.py", "section95_9.md", "insert_section95_9.py", "rewrap_section95_9.py",
            "commit_section95_9.py"]]
BINARY = ["notes/framework/figures/framework_cal_read_window.png"]
MSG = (b"Plan Section 95.9: the Calibration page's Read sums the tone's whole lobe, exact to 4e-15 wherever the tone "
       b"lies between bins, so a flat-top window (2.45e-4 at its peak bin) would not meet the required 1e-5; the noise "
       b"and the tone level that 1e-5 asks (Eqs. 379-386, Table 227, Figure 266)\n")

row = ("| `cal_read_window/rewrap_section95_9.py` | One line of Section 95.9 rewrapped to 120 characters, in the plan "
       "and in section95_9.md. Argument: the repository root. | Historical |\n")
readme = pathlib.Path(A + "README.md")
r = readme.read_text(encoding="utf-8")
if row not in r:
    anchor = "| `cal_read_window/commit_section95_9.py` |"
    assert r.count(anchor) == 1
    r = r.replace(anchor, row + anchor)
    readme.write_text(r, encoding="utf-8")


def git(*args, input=None, env=None):
    res = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if res.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {res.stderr.decode()}")
    return res.stdout.decode().strip()


old = git("rev-parse", "HEAD")
env = dict(os.environ, GIT_INDEX_FILE=os.environ["TEMP_INDEX"])
git("read-tree", old, env=env)
for path in TEXT + BINARY:
    data = pathlib.Path(path).read_bytes()
    if path in TEXT:
        data = data.replace(b"\r\n", b"\n")
        assert b"\x00" not in data, path
    b = git("hash-object", "-w", "--stdin", input=data)
    assert subprocess.run(["git", "cat-file", "blob", b], capture_output=True).stdout == data
    listed = git("ls-tree", old, "--", path)
    mode = listed.split()[0] if listed else "100644"
    git("update-index", "--add", "--cacheinfo", f"{mode},{b},{path}", env=env)
tree = git("write-tree", env=env)
new = git("commit-tree", tree, "-p", old, input=MSG)
git("update-ref", "refs/heads/main", new, old)
print("commit", new, "on", old)
