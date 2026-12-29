"""The fix of Minimize on the maximized plot, in two commits on top of main through temporary indexes, main moved with
the old HEAD as guard each time:

1. app.js and page_logic_check.js as edit_minimize_maximized.py makes them from HEAD's blobs (run on a copy in a
   temporary folder; a working file must equal that, or still be HEAD's blob, which is then written over);
2. ui_audit.md with audit_entry.md at its end, {COMMIT} replaced by the first commit's short hash, the scripts, and a
   block of README rows at the README's end.

The audit and the README are written back only if the working file still equals HEAD's blob before the commit.

    python commit_minimize_fix.py MESSAGE_FILE_1 MESSAGE_FILE_2 [--update]     (from the repository's root)
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = "notes/framework/scripts_archive/plot_window_controls"
CODE = ["frontend/web/app.js", "frontend/checks/page_logic_check.js"]
OWN = [f"{HERE}/edit_minimize_maximized.py", f"{HERE}/audit_entry.md", f"{HERE}/commit_minimize_fix.py"]
AUDIT = "notes/framework/ui_audit.md"
README = "notes/framework/scripts_archive/README.md"
README_BLOCK = """
## Minimize on the maximized plot (`plot_window_controls/`, ui_audit.md)

| Script | What it does | Output |
|---|---|---|
| `plot_window_controls/edit_minimize_maximized.py` | `setMinimized` in `app.js` restores the layout first when the \
plot minimized is the maximized one, and `page_logic_check.js` checks it. | Historical |
| `plot_window_controls/audit_entry.md` | The entry of ui_audit.md, as `commit_minimize_fix.py` puts it there. | \
Historical |
| `plot_window_controls/commit_minimize_fix.py` | The fix, then the entry, the scripts and these rows, committed through \
temporary indexes. | Historical |
"""


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=inp)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def norm(b):
    return b.replace(b"\r\n", b"\n")


def commit(head, blobs, msg):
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
    return c


def write_back(blobs, before):
    for f, old in before.items():
        p = Path(f)
        work = p.read_bytes()
        if norm(work) == blobs[f]:
            continue
        if norm(work) != norm(old):
            print(f"{f}: the working file differs from HEAD's blob before the commit: left as it is")
            continue
        p.write_bytes(blobs[f].replace(b"\n", b"\r\n") if b"\r\n" in work else blobs[f])


def main():
    msg1 = Path(sys.argv[1]).read_text(encoding="utf-8")
    msg2 = Path(sys.argv[2]).read_text(encoding="utf-8")
    update = "--update" in sys.argv
    head = git("rev-parse", "HEAD").decode().strip()
    # 1. the fix
    blobs, before = {}, {}
    tmp = Path(tempfile.mkdtemp(prefix="scm-minfix-"))
    try:
        for f in CODE:
            (tmp / f).parent.mkdir(parents=True, exist_ok=True)
            (tmp / f).write_bytes(git("show", f"{head}:{f}"))
        r = subprocess.run([sys.executable, f"{HERE}/edit_minimize_maximized.py", str(tmp)], capture_output=True)
        if r.returncode:
            sys.exit(r.stderr.decode(errors="replace") + r.stdout.decode(errors="replace"))
        for f in CODE:
            made = norm((tmp / f).read_bytes())
            work = norm(Path(f).read_bytes())
            if work != made and work != norm(git("show", f"{head}:{f}")):
                sys.exit(f"{f}: the working file is neither HEAD's blob nor HEAD's with this fix")
            blobs[f] = made
            before[f] = git("show", f"{head}:{f}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    c1 = commit(head, blobs, msg1)
    if update:
        git("update-ref", "-m", "commit: minimize of the maximized plot", "refs/heads/main", c1, head)
        write_back(blobs, before)
        subprocess.run(["git", "reset", "-q", "--", *blobs.keys()], capture_output=True)
        print("main ->", c1[:8])
    # 2. the audit's entry, the scripts, the README rows
    base = c1 if update else c1
    short = c1[:8]
    blobs2 = {f: norm(Path(f).read_bytes()) for f in OWN}
    before2 = {AUDIT: git("show", f"{base}:{AUDIT}"), README: git("show", f"{base}:{README}")}
    audit = before2[AUDIT].decode("utf-8")
    if "Minimizing the maximized plot left that plot alone" in audit:
        sys.exit("ui_audit.md: the entry is there already")
    entry = blobs2[f"{HERE}/audit_entry.md"].decode("utf-8").replace("{COMMIT}", short)
    blobs2[AUDIT] = (audit.rstrip("\n") + "\n\n" + entry.rstrip("\n") + "\n").encode("utf-8")
    readme = before2[README].decode("utf-8")
    if "`plot_window_controls/" in readme:
        sys.exit("README: the rows are there already")
    blobs2[README] = (readme.rstrip("\n") + "\n" + README_BLOCK).encode("utf-8")
    c2 = commit(base, blobs2, msg2.replace("{COMMIT}", short))
    if update:
        git("update-ref", "-m", "commit: the audit's entry", "refs/heads/main", c2, c1)
        write_back(blobs2, before2)
        subprocess.run(["git", "reset", "-q", "--", *blobs2.keys()], capture_output=True)
        print("main ->", c2[:8])


if __name__ == "__main__":
    main()
