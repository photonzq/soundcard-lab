"""Commits the parity refresh of parity_refresh_zoom_mod_fit.py: framework_plan.md and parity_data.py rebuilt from
HEAD's versions by that script in a scratch copy (so that other sessions' edits in the same files stay out), the archive
index with one row added after parity_rest_pll_rpm.py's (also written into the working file), Figure 17's PNG as drawn
by fig_parity_distortion.parity_matrix() in the working tree, and the two scripts; through a temporary index
(TEMP_INDEX), each rebuilt file compared with the working file. The branch moves only if it is still at HEAD. Run from
the repository root with the repository's own identity set.

Usage: python commit_parity_refresh_zoom_mod_fit.py [--dry-run]"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

A = "notes/framework/scripts_archive/"
REBUILT = ["notes/framework/framework_plan.md", A + "parity_data.py"]
README = A + "README.md"
NEW = [A + "parity_refresh_zoom_mod_fit.py", A + "commit_parity_refresh_zoom_mod_fit.py",
       "notes/framework/figures/framework_feature_parity.png"]
ROW = ("| `parity_refresh_zoom_mod_fit.py` | Plan Section 20, a fourth pass, and Section 25's comparison: the zoom spectrum "
       "(Section 99), the generator's AM, PM and FM (Sections 100, 105 and 119), the stepped sine's automatic resolution "
       "built in part (Section 108, now B: 62 built, 5 to build), the curve fit with its scripts for MATLAB and Python "
       "(Sections 111, 116 and 121), the STI from a recording and the bases of the uncertainty row (Sections 95.11 and "
       "103); Figure 17 drawn again by `fig_parity_distortion.parity_matrix()`. Argument: the repository root. | "
       "Historical |\n"
       "| `commit_parity_refresh_zoom_mod_fit.py` | Its commit: the plan and `parity_data.py` rebuilt from HEAD's "
       "versions by that script, this row, Figure 17's PNG, through a temporary index. | Historical |\n")
AFTER = "| `parity_rest_pll_rpm.py` |"
MSG = (b"Plan Section 20, the feature parity, brought up to Sections 99 to 121: the zoom spectrum, the generator's AM, "
       b"PM and FM, the stepped sine's automatic resolution (now built in part: 62 of 67 built, 5 to build), the curve "
       b"fit with its scripts for MATLAB and Python, the STI from a recording, the uncertainty row's bases; Table 29's "
       b"rows, Figure 17 (drawn again) and its caption, the counts and the next items; Section 25's comparison with HP's "
       b"analysers (62 offered, 46 of them by the analysers, every feature they fully offer now offered here)\n")


def git(*args, input=None, env=None, text=True):
    res = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if res.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {res.stderr.decode()}")
    return res.stdout.decode().strip() if text else res.stdout


def with_row(text):
    if "`parity_refresh_zoom_mod_fit.py`" in text:
        return text
    lines = text.split("\n")
    k = [i for i, l in enumerate(lines) if l.startswith(AFTER)]
    if len(k) != 1:
        raise SystemExit(f"{AFTER} found {len(k)} times in the index")
    return "\n".join(lines[:k[0] + 1] + ROW.rstrip("\n").split("\n") + lines[k[0] + 1:])


# the working index gains the row too, in its own line endings
raw = pathlib.Path(README).read_bytes().decode("utf-8")
crlf = "\r\n" in raw
new = with_row(raw.replace("\r\n", "\n"))
pathlib.Path(README).write_bytes((new.replace("\n", "\r\n") if crlf else new).encode("utf-8"))

old = git("rev-parse", "HEAD")
blobs = {}
scratch = pathlib.Path(tempfile.mkdtemp(prefix="parity-"))
try:
    for path in REBUILT:
        dst = scratch / path
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(git("show", f"{old}:{path}", text=False))
    r = subprocess.run([sys.executable, A + "parity_refresh_zoom_mod_fit.py", str(scratch)], capture_output=True,
                       text=True)
    if r.returncode != 0:
        raise SystemExit(f"the refresh on HEAD's files failed: {r.stdout}{r.stderr}")
    for path in REBUILT:
        blobs[path] = (scratch / path).read_bytes().replace(b"\r\n", b"\n")
finally:
    shutil.rmtree(scratch, ignore_errors=True)
blobs[README] = with_row(git("show", f"{old}:{README}", text=False).decode("utf-8")).encode("utf-8")
for path in REBUILT + [README]:
    work = pathlib.Path(path).read_bytes().replace(b"\r\n", b"\n")
    print(("same as the working file: " if blobs[path] == work else "DIFFERS from the working file: ") + path)
for path in NEW:
    data = pathlib.Path(path).read_bytes()
    blobs[path] = data if path.endswith(".png") else data.replace(b"\r\n", b"\n")
if "--dry-run" in sys.argv:
    raise SystemExit("dry run: nothing committed")

env = dict(os.environ, GIT_INDEX_FILE=os.environ["TEMP_INDEX"])
git("read-tree", old, env=env)
for path, data in blobs.items():
    if not path.endswith(".png"):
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
