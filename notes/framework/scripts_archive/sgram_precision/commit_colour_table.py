"""The 2D drawing's table of every 16-bit code's colour (plan Section 162.7, the user's "Build the colour table"):
app.js and page_logic_check.js as they are in the working tree, this script, sgram16_bench.py (its --choices),
table_bench_summary.py and the archive's README rows, committed through a temporary index on top of main, main moved
with the old HEAD as guard. A code file is refused if HEAD's blob differs from BASE's or if it holds NUL bytes (a stale
read of Drive). The README is written back only if the working file still equals HEAD's blob before the commit.

    python commit_colour_table.py MESSAGE_FILE [--update]     (from the repository's root)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

BASE = "62dde517"
HERE = "notes/framework/scripts_archive/sgram_precision"
CODE = ["frontend/web/app.js", "frontend/checks/page_logic_check.js"]
OWN = [f"{HERE}/commit_colour_table.py", f"{HERE}/sgram16_bench.py", f"{HERE}/table_bench_summary.py"]
README = "notes/framework/scripts_archive/README.md"
ROW_AFTER = "| `sgram_precision/replace_unpushed_162_6.py` |"
ROWS = [
    "| `sgram_precision/table_bench_summary.py` | Plan Section 162.7's numbers: the 2D drawing before and after the"
    " table of every code's colour, from the runs of `sgram16_bench.py --coded --choices 2d`. |"
    " JSON in `research_records/waterfall_webgl/local/` |",
    "| `sgram_precision/commit_colour_table.py` | The 2D colour table (plan Section 162.7): `app.js`, its check, the"
    " benchmark's `--choices` and these rows, committed through a temporary index. | Historical |",
]


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=inp)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def readme_edit(text):
    if "`sgram_precision/commit_colour_table.py`" in text:
        sys.exit("README: the rows are there already")
    lines = text.split("\n")
    at = [k for k, l in enumerate(lines) if l.startswith(ROW_AFTER)]
    if len(at) != 1:
        sys.exit("README: the replace_unpushed_162_6 row not found once")
    lines[at[0] + 1:at[0] + 1] = ROWS
    return "\n".join(lines)


def main():
    msg = Path(sys.argv[1]).read_text(encoding="utf-8")
    head = git("rev-parse", "HEAD").decode().strip()
    for f in CODE:
        a = subprocess.run(["git", "rev-parse", f"{BASE}:{f}"], capture_output=True).stdout.strip()
        b = subprocess.run(["git", "rev-parse", f"{head}:{f}"], capture_output=True).stdout.strip()
        if a != b:
            sys.exit(f"{f}: changed on main since {BASE}; merge by hand")
    blobs = {}
    for f in CODE + OWN:
        data = Path(f).read_bytes().replace(b"\r\n", b"\n")
        if b"\0" in data:
            sys.exit(f"{f}: NUL bytes, a stale read")
        blobs[f] = data
    before = git("show", f"{head}:{README}")
    blobs[README] = readme_edit(before.decode("utf-8")).encode("utf-8")
    fd, idx = tempfile.mkstemp(prefix="scm-index-")
    os.close(fd)
    os.remove(idx)
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    git("read-tree", head, env=env)
    for f, data in blobs.items():
        mode = (git("ls-tree", head, "--", f).decode().split() or ["100644"])[0]
        sha = git("hash-object", "-w", "--stdin", f"--path={f}", inp=data).decode().strip()
        git("update-index", "--add", "--cacheinfo", f"{mode},{sha},{f}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    c = git("commit-tree", tree, "-p", head, "-F", "-", inp=msg.encode()).decode().strip()
    os.remove(idx)
    print("commit", c, "on", head[:8])
    print(git("diff", "--stat", head, c).decode())
    if "--update" not in sys.argv:
        return
    git("update-ref", "-m", "commit: the 2D colour table (plan Section 162.7)", "refs/heads/main", c, head)
    p = Path(README)
    work = p.read_bytes()
    if work.replace(b"\r\n", b"\n") == before:
        p.write_bytes(blobs[README].replace(b"\n", b"\r\n") if b"\r\n" in work else blobs[README])
    elif work.replace(b"\r\n", b"\n") != blobs[README]:
        print(f"{README}: the working file differs from HEAD's blob before the commit: left as it is")
    r = subprocess.run(["git", "reset", "-q", "--", *blobs.keys()], capture_output=True)
    print("index:", "refreshed" if r.returncode == 0 else r.stderr.decode(errors="replace").strip())
    print("main ->", c[:8])


if __name__ == "__main__":
    main()
