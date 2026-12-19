"""Commits the averaged reading's standard error (plan Sections 95.10 and 95.11): the gateway's calibration.cpp, the
page's calibration.js and calibration.html, the two checks, interfaces.md, the plan, the three flow diagrams, the
scripts of cal_read_window/ and the scripts archive's index, through a temporary index (TEMP_INDEX) built from HEAD.
Each blob is written from an ordinary read of the file (git's own read on this Drive checkout can give stale bytes),
text with LF line ends as the repository keeps them, the PNGs as they are, each keeping its mode; the branch moves only
if it is still at HEAD. Other files changed in the checkout (another session's) are left out. Run from the repository
root with the repository's own identity set."""
import os
import pathlib
import subprocess

A = "notes/framework/scripts_archive/"
D = A + "cal_read_window/"
TEXT = ["gateway/src/calibration.cpp", "gateway/checks/calibration_check.cpp", "frontend/web/calibration.js",
        "frontend/web/calibration.html", "frontend/checks/calibration_page_check.js", "notes/framework/interfaces.md",
        "notes/framework/framework_plan.md", A + "README.md"] + [D + n for n in [
            "fig_read_stderr.py", "section95_10.md", "insert_section95_10.py", "edit_page_stderr.py",
            "edit_checks_stderr.py", "fix_checks_stderr.py", "edit_interfaces_stderr.py", "section95_11.md", "section95_11_run.md",
            "insert_section95_11.py", "commit_stderr.py"]]
BINARY = ["notes/framework/figures/framework_read_se_%s.png" % k for k in ("measured", "noise", "both")]
MSG = (b"The Calibration page's averaged Read gives its standard error: s/(sqrt(N) mean) of the seconds' rms values "
       b"(plan Eq. 387), in ppm in the reply and the reading's title, std_error in the state, none for one second; "
       b"plan Sections 95.10 (designs, Figures 267-269) and 95.11 (as decided and built), interfaces.md 22.4\n")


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
