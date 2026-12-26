"""Plan Section 156.18, what the spectrogram does while its window is hidden (the user's question, read from the code):
section156_18.md put after 156.17 (before Section 157) and the archive's README rows, each made from HEAD's blob and
committed through a temporary index on top of main, main moved with the old HEAD as guard. Afterwards each is written
back to the working tree only if the working file still equals HEAD's blob as it was before the commit, so that another
session's uncommitted edit is never overwritten; otherwise it is left and reported.

    python commit_section156_18.py MESSAGE_FILE [--update]     (from the repository's root)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = "notes/framework/scripts_archive/webgl_speed"
OWN = [f"{HERE}/commit_section156_18.py", f"{HERE}/section156_18.md"]
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"

ROW_AFTER = "| `webgl_speed/commit_remove_row_api.py` |"
ROWS = [
    "| `webgl_speed/section156_18.md` | The text of plan Section 156.18, as `commit_section156_18.py` puts it into the"
    " plan. | Historical |",
    "| `webgl_speed/commit_section156_18.py` | Plan Section 156.18 and these rows, each made from HEAD's blob and"
    " committed through a temporary index; a working file is written back only if it still equals HEAD's blob. |"
    " Historical |",
]


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=inp)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def plan_edit(text):
    sec = Path(f"{HERE}/section156_18.md").read_bytes().decode("utf-8").replace("\r\n", "\n")
    if "\n### 156.18 " in text:
        sys.exit("plan: a 156.18 is there already")
    anchor = "\n## 157. "
    if text.count(anchor) != 1 or text.count("\n### 156.17 ") != 1:
        sys.exit("plan: Section 157 or 156.17 not found once")
    i = text.index(anchor)
    return text[:i].rstrip("\n") + "\n\n" + sec.rstrip("\n") + "\n" + text[i:]


def readme_edit(text):
    if "`webgl_speed/section156_18.md`" in text:
        sys.exit("README: the rows are there already")
    lines = text.split("\n")
    at = [i for i, l in enumerate(lines) if l.startswith(ROW_AFTER)]
    if len(at) != 1:
        sys.exit("README: the row-removal commit's row not found once")
    lines[at[0] + 1:at[0] + 1] = ROWS
    return "\n".join(lines)


def main():
    msg = Path(sys.argv[1]).read_text(encoding="utf-8")
    head = git("rev-parse", "HEAD").decode().strip()
    before = {f: git("show", f"{head}:{f}") for f in (PLAN, README)}
    blobs = {PLAN: plan_edit(before[PLAN].decode("utf-8")).encode("utf-8"),
             README: readme_edit(before[README].decode("utf-8")).encode("utf-8")}
    for f in OWN:
        data = Path(f).read_bytes().replace(b"\r\n", b"\n")
        if b"\0" in data:
            sys.exit(f"{f}: NUL bytes, a stale read")
        blobs[f] = data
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
    git("update-ref", "-m", "commit: plan Section 156.18", "refs/heads/main", c, head)
    for f in (PLAN, README):
        p = Path(f)
        work = p.read_bytes()
        if work.replace(b"\r\n", b"\n") != before[f]:
            print(f"{f}: the working file differs from HEAD's blob before the commit (another session's edit?): left "
                  "as it is; bring it to the new HEAD by hand")
            continue
        p.write_bytes(blobs[f].replace(b"\n", b"\r\n") if b"\r\n" in work else blobs[f])
    git("reset", "-q", "--", *blobs.keys())
    print("main ->", c[:8])


if __name__ == "__main__":
    main()
