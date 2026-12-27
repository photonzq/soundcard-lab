"""Commits plan Section 161.6 (why a normal start logs "no engine running" once, and three ways to treat it), its two
scripts and their rows in the scripts index. Each shared file's blob is built from HEAD's text by plan_section_161_6.py
and accepted only when it equals the working file; the scripts' blobs come from the working files through git's own
conversion (hash-object --path), checked for NUL bytes. Main moves only from the HEAD read at the start; the shared
index then takes the new blobs for these paths alone. The identity is the repository's own (git config).

    python commit_section_161_6.py <repository root> <private index path>
"""
import os
import subprocess
import sys
import time

ROOT, PRIVATE = sys.argv[1], sys.argv[2]
A = "notes/framework/scripts_archive/instances/"
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
SCRIPTS = [A + "plan_section_161_6.py", A + "commit_section_161_6.py"]
MSG = ("Plan Section 161.6: a normal start logs \"no engine running (no engine directory)\" once, since the launcher "
       "starts the gateway when its engine holds the instance's lock, before the engine opens its devices and publishes "
       "its directory; the line is a fault only when \"engine found\" never follows. Three ways to treat it, for the "
       "user (leave it; the gateway calls a miss in its first 10 s a wait; the launcher waits for the directory). No "
       "numbered item")


def git(*args, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=ROOT, env=env, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def built(path, old, args):
    copy = os.path.join(os.path.dirname(os.path.abspath(PRIVATE)), "base_" + os.path.basename(path))
    open(copy, "wb").write(git("show", f"{old}:{path}"))
    subprocess.run([sys.executable, os.path.join(ROOT, A, "plan_section_161_6.py"),
                    *[a if a != "COPY" else copy for a in args]], check=True)
    mine = open(copy, encoding="utf-8").read().replace("\r\n", "\n")
    work = open(os.path.join(ROOT, path), encoding="utf-8", newline="").read().replace("\r\n", "\n")
    if mine != work:
        sys.exit(f"{path}: HEAD's text with this edit differs from the working file; nothing committed")
    print(f"{path}: {old[:8]}'s text with this edit equals the working file")
    return copy


def main():
    env = dict(os.environ, GIT_INDEX_FILE=PRIVATE)
    old = git("rev-parse", "HEAD").decode().strip()
    sources = {PLAN: built(PLAN, old, ["COPY"]), README: built(README, old, ["--readme", "COPY"])}
    sources.update({p: os.path.join(ROOT, p) for p in SCRIPTS})
    git("read-tree", old, env=env)
    blobs = {}
    for p, src in sources.items():
        blobs[p] = git("hash-object", "-w", "--path", p, src, env=env).decode().strip()
        if b"\0" in git("cat-file", "-p", blobs[p], env=env):
            sys.exit(f"{p}: NUL bytes in the blob")
        git("update-index", "--add", "--cacheinfo", f"100644,{blobs[p]},{p}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    new = git("commit-tree", tree, "-p", old, "-m", MSG, env=env).decode().strip()
    git("update-ref", "refs/heads/main", new, old)
    for p, b in blobs.items():
        for attempt in range(10):
            r = subprocess.run(["git", "--no-optional-locks", "update-index", "--add", "--cacheinfo",
                                f"100644,{b},{p}"], cwd=ROOT, capture_output=True)
            if r.returncode == 0:
                break
            time.sleep(3)
        else:
            sys.exit(f"main moved to {new[:8]}, but the shared index could not be written for {p}")
    print(f"main {old[:8]} -> {new[:8]}: {len(sources)} paths")


if __name__ == "__main__":
    main()
