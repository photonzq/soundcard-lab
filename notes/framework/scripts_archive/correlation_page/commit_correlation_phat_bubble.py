"""Commits the correlation page's Entries bubble written out (Inv. and PHAT, the phase transform, in detail) through a
temporary index (TEMP_INDEX): correlation.html rebuilt from HEAD's version by edit_corr_phat_bubble.py in a scratch
copy and compared with the working file, the archive index from HEAD's version with this change's rows (also written
into the working file), and the three scripts, so that what other sessions have changed in the same working files
stays out. Modes kept; the branch moves only if it is still at HEAD. Run from the repository root with the
repository's own identity set.

Usage: python commit_correlation_phat_bubble.py [--dry-run]"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

A = "notes/framework/scripts_archive/"
D = A + "correlation_page/"
README = A + "README.md"
PAGE = "frontend/web/correlation.html"
NEW = [D + "edit_corr_phat_bubble.py", D + "view_entries_bubble.py", D + "commit_correlation_phat_bubble.py"]
ANCHOR = ("| `correlation_page/commit_correlation_as_built.py` | The commit: the plan rebuilt from HEAD's version by that "
          "script, these rows and the two scripts, through a temporary index. | Historical |\n")
ROWS = (
    "| `correlation_page/edit_corr_phat_bubble.py` | The correlation page's Entries bubble written out: the entries "
    "offered, Inv., and PHAT, the phase transform, in detail (the averaged cross-spectrum divided by its magnitude, "
    "why its peak is narrow, what its height means, when to use it, why an autocorrelation has none), the formulas as "
    "MathML. Idempotent. Argument: the repository root. | Historical |\n"
    "| `correlation_page/view_entries_bubble.py` | correlation_render_check.py's server, Edge and made-up state, its "
    "page step replaced by one that opens the Entries bubble, takes screenshots and prints its size and whether it "
    "scrolls. Arguments: the repository root, --out, --port, --cdp-port. | Historical |\n"
    "| `correlation_page/commit_correlation_phat_bubble.py` | The commit: correlation.html rebuilt from HEAD by the "
    "edit script, these rows and the three scripts, through a temporary index. | Historical |\n")
MSG = (b"The correlation page's Entries bubble: PHAT, the phase transform, described in detail, as the user asked. "
       b"The plain correlation weighs every frequency by its power, so a coloured signal gives a broad peak; PHAT "
       b"divides the averaged cross-spectrum by its magnitude before the inverse transform, so a delay gives a narrow "
       b"peak whatever the colour. Its height is not a coefficient: a pure delay reads 1 once the records are many, "
       b"bins whose phase has not settled lower the peak and raise the floor. When to use it and when not, and why an "
       b"autocorrelation has none; Inv. explained too. The formulas as MathML\n")


def git(*args, input=None, env=None, text=True):
    res = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if res.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {res.stderr.decode()}")
    return res.stdout.decode().strip() if text else res.stdout


def with_rows(text):
    if "`correlation_page/commit_correlation_phat_bubble.py`" in text:
        return text
    if text.count(ANCHOR) != 1:
        raise SystemExit("the archive index's anchor is not there once")
    return text.replace(ANCHOR, ANCHOR + ROWS)


raw = pathlib.Path(README).read_bytes().decode("utf-8")
crlf = "\r\n" in raw
new_readme = with_rows(raw.replace("\r\n", "\n"))
pathlib.Path(README).write_bytes((new_readme.replace("\n", "\r\n") if crlf else new_readme).encode("utf-8"))

old = git("rev-parse", "HEAD")
blobs = {}
scratch = pathlib.Path(tempfile.mkdtemp(prefix="corr-phat-"))
try:
    dst = scratch / PAGE
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(git("show", f"{old}:{PAGE}", text=False))
    r = subprocess.run([sys.executable, D + "edit_corr_phat_bubble.py", str(scratch)], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"edit_corr_phat_bubble.py on HEAD's page failed: {r.stdout}{r.stderr}")
    data = dst.read_bytes().replace(b"\r\n", b"\n")
    work = pathlib.Path(PAGE).read_bytes().replace(b"\r\n", b"\n")
    print(("same as the working file: " if data == work else "DIFFERS from the working file: ") + PAGE)
    blobs[PAGE] = data
finally:
    shutil.rmtree(scratch, ignore_errors=True)
blobs[README] = with_rows(git("show", f"{old}:{README}", text=False).decode("utf-8")).encode("utf-8")
work = pathlib.Path(README).read_bytes().replace(b"\r\n", b"\n")
print(("same as the working file: " if blobs[README] == work else "DIFFERS from the working file: ") + README)
for path in NEW:
    blobs[path] = pathlib.Path(path).read_bytes().replace(b"\r\n", b"\n")
if "--dry-run" in sys.argv:
    raise SystemExit("dry run: nothing committed")

env = dict(os.environ, GIT_INDEX_FILE=os.environ["TEMP_INDEX"])
git("read-tree", old, env=env)
for path, data in blobs.items():
    assert b"\x00" not in data and b"\r" not in data, path
    b = git("hash-object", "-w", "--stdin", input=data)
    assert subprocess.run(["git", "cat-file", "blob", b], capture_output=True).stdout == data
    listed = git("ls-tree", old, "--", path)
    mode = listed.split()[0] if listed else "100644"
    git("update-index", "--add", "--cacheinfo", f"{mode},{b},{path}", env=env)
tree = git("write-tree", env=env)
new = git("commit-tree", tree, "-p", old, input=MSG)
git("update-ref", "refs/heads/main", new, old)
print("commit", new, "on", old)
