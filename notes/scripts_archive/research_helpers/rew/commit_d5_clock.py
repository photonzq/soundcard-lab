"""Commits rew_findings.md's Section D.5 on how REW's clock adjustment works, its figure, the scripts and the index rows
through a temporary index (TEMP_INDEX) built from HEAD: text blobs from an ordinary read with LF line ends, the PNG as it
is, modes kept, the branch moved only if it is still at HEAD. Run from the repository root with the repository's own
identity set."""
import os
import pathlib
import subprocess

N = "notes/"
H = N + "scripts_archive/research_helpers/rew/"
TEXT = [N + "research_records/rew_findings.md", N + "scripts_archive/README.md", N + "scripts_archive/fig_rew_clock_drift.py",
        H + "d5_clock_mechanism.md", H + "insert_d5_clock.py", H + "commit_d5_clock.py"]
BINARY = [N + "figures/rew_clock_drift.png"]
MSG = (b"REW survey, Section D.5: how REW's clock adjustment is found and applied - the developer's statements (two "
       b"timing chirps, the loopback analysed, phase not magnitude, limits and dropouts) and my analysis of a log sweep "
       b"under a clock difference (Eqs. 1-4, Figure 1); sources S28-S31\n")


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
