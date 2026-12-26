"""Plan Section 162's choices L1, P1 and G2 built (the user's): the spectrogram's levels as 16-bit integers of 0.01 dB
on the link, in the main page's ring and in the WebGL store. The code, its checks and interfaces.md as they are in the
working tree, with this script and the archive's README row, committed through a temporary index on top of main.

  prepare           make the commit object on HEAD and print its hash; main does not move, so that the object can be
                    built and checked first (on the Linux test computer and by the Windows package build)
  finish HASH       move main to that object, guarded by its parent being HEAD, write the README back if the working
                    file still equals HEAD's blob, and refresh the shared index's entries of the paths

A file is refused if HEAD's blob differs from BASE's, or if the working file holds NUL bytes (a stale read of Drive).

    python commit_sgram16.py prepare MESSAGE_FILE | finish HASH     (from the repository's root)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

BASE = "7caca43a"
HERE = "notes/framework/scripts_archive/sgram_precision"
CODE = ["gateway/src/gw.h", "gateway/src/gw_core.cpp", "gateway/src/main_page.cpp", "gateway/src/server.cpp",
        "gateway/checks/queue_check.cpp", "frontend/web/app.js", "frontend/web/sgramgl.js",
        "frontend/checks/page_logic_check.js", "notes/framework/interfaces.md"]
OWN = [f"{HERE}/commit_sgram16.py"]
README = "notes/framework/scripts_archive/README.md"
ROW_AFTER = "| `sgram_precision/fix_eq_order.py` |"
ROW = ("| `sgram_precision/commit_sgram16.py` | The 16-bit levels (plan Section 162, the user's L1, P1 and G2):"
       " the code, its checks, `interfaces.md` and this row committed through a temporary index; `prepare` makes the"
       " commit object to check first, `finish HASH` moves main to it. | Historical |")


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=inp)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def readme_edit(text):
    if "`sgram_precision/commit_sgram16.py`" in text:
        sys.exit("README: the row is there already")
    lines = text.split("\n")
    at = [k for k, l in enumerate(lines) if l.startswith(ROW_AFTER)]
    if len(at) != 1:
        sys.exit("README: the fix_eq_order row not found once")
    lines.insert(at[0] + 1, ROW)
    return "\n".join(lines)


def prepare(msg_file):
    msg = Path(msg_file).read_text(encoding="utf-8")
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
    blobs[README] = readme_edit(git("show", f"{head}:{README}").decode("utf-8")).encode("utf-8")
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
    print(git("diff", "--stat", head, c).decode())
    print("commit", c, "on", head[:8], "(main not moved)")


def finish(c):
    head = git("rev-parse", "HEAD").decode().strip()
    parent = git("rev-parse", f"{c}^").decode().strip()
    if parent != head:
        sys.exit(f"{c[:8]}'s parent {parent[:8]} is not HEAD {head[:8]}: main moved; prepare again")
    before = git("show", f"{head}:{README}")
    git("update-ref", "-m", "commit: 16-bit spectrogram levels (plan Section 162)", "refs/heads/main", c, head)
    p = Path(README)
    work = p.read_bytes()
    new = git("show", f"{c}:{README}")
    if work.replace(b"\r\n", b"\n") == before:
        p.write_bytes(new.replace(b"\n", b"\r\n") if b"\r\n" in work else new)
    elif work.replace(b"\r\n", b"\n") != new:
        print(f"{README}: the working file differs from HEAD's blob (another session's edit?): left as it is")
    r = subprocess.run(["git", "reset", "-q", "--", *CODE, *OWN, README], capture_output=True)
    print("index:", "refreshed" if r.returncode == 0 else r.stderr.decode(errors="replace").strip())
    for f in CODE + OWN:
        if Path(f).read_bytes().replace(b"\r\n", b"\n") != git("show", f"{c}:{f}"):
            print(f"{f}: the working file differs from the commit's blob")
    print("main ->", c[:8])


if __name__ == "__main__":
    if sys.argv[1] == "prepare":
        prepare(sys.argv[2])
    elif sys.argv[1] == "finish":
        finish(sys.argv[2])
    else:
        sys.exit(__doc__)
