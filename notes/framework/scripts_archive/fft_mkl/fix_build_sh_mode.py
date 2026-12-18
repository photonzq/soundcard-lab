"""build.sh executable again (mode 100755): the commit of the oneMKL option (2ab65fb1) wrote it as 100644, since its
commit script gave every file that mode, and the Linux checkout then refused ./build.sh. The same blob, mode 100755,
through a temporary index (TEMP_INDEX) built from HEAD; the branch moves only if it is still at HEAD. Run from the
repository root with the repository's own identity set."""
import os
import subprocess


def git(*args, input=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode()}")
    return r.stdout.decode().strip()


old = git("rev-parse", "HEAD")
mode, kind, blob = git("ls-tree", old, "--", "build.sh").split("\t")[0].split()
if mode == "100755":
    raise SystemExit("build.sh is executable already")
env = dict(os.environ, GIT_INDEX_FILE=os.environ["TEMP_INDEX"])
git("read-tree", old, env=env)
git("update-index", "--cacheinfo", f"100755,{blob},build.sh", env=env)
tree = git("write-tree", env=env)
new = git("commit-tree", tree, "-p", old, input=b"build.sh executable again (the oneMKL option's commit had dropped its mode)\n")
git("update-ref", "refs/heads/main", new, old)
print("commit", new, "on", old)
