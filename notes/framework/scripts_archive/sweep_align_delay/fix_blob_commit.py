"""Replace HEAD (2d34e852, unpushed) by the same commit with engine/apps/engine_main.cpp's blob written from an ordinary
read of the file (git's own read of it on this Drive checkout gave the old bytes padded with zeros). The tree, the
parent, the message and the identity stay as they were."""
import os
import pathlib
import subprocess

def git(*args, input=None, env=None):
    r = subprocess.run(["git", *args], input=input, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode()}")
    return r.stdout.decode().strip()

old = git("rev-parse", "HEAD")
assert old.startswith("2d34e852"), old
path = "engine/apps/engine_main.cpp"
data = pathlib.Path(path).read_bytes().replace(b"\r\n", b"\n")
assert b"\x00" not in data and b"applied index" in data and b"hs.kept_delta" in data
blob = git("hash-object", "-w", "--stdin", input=data)
assert subprocess.run(["git", "cat-file", "blob", blob], capture_output=True).stdout == data
tmp = os.environ["TEMP_INDEX"]
env = dict(os.environ, GIT_INDEX_FILE=tmp)
git("read-tree", old, env=env)
git("update-index", "--cacheinfo", f"100644,{blob},{path}", env=env)
tree = git("write-tree", env=env)
parent = git("rev-parse", "HEAD~1")
msg = subprocess.run(["git", "log", "-1", "--format=%B", old], capture_output=True).stdout
# the author's and committer's dates kept as they were
fmt = subprocess.run(["git", "log", "-1", "--format=%an%n%ae%n%aD%n%cn%n%ce%n%cD", old], capture_output=True).stdout.decode().split("\n")
env2 = dict(os.environ, GIT_AUTHOR_NAME=fmt[0], GIT_AUTHOR_EMAIL=fmt[1], GIT_AUTHOR_DATE=fmt[2],
            GIT_COMMITTER_NAME=fmt[3], GIT_COMMITTER_EMAIL=fmt[4], GIT_COMMITTER_DATE=fmt[5])
new = git("commit-tree", tree, "-p", parent, input=msg, env=env2)
git("update-ref", "refs/heads/main", new, old)
print("blob", blob, "new commit", new, "replaces", old)
