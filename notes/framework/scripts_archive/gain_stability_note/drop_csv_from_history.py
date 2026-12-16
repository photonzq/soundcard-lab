"""Rebuild the unpushed commits of main without one large CSV that a commit added and a later commit deleted.

The commits from FIRST (inclusive) to main are replayed with git's plumbing: each commit's tree, with PATH removed when
it holds it, is written through a temporary index; the commit is made again with `git commit-tree` with the same
author, committer, dates and message. In the messages, a full eight-character hash of a replayed commit is replaced by
the new commit's, so that references between the commits stay valid; seven-character labels (such as a package
version built at a commit) are left as recorded. Nothing in the working tree or the real index is touched, and no ref
moves: the script prints the old and new hashes and the checks, and moving main is a separate step
(`git update-ref refs/heads/main NEW OLD`), safe because the new tip's tree equals the old tip's.

    python drop_csv_from_history.py REPO FIRST PATH TMP_INDEX
"""
import os
import re
import subprocess
import sys


def git(repo, *args, env=None, inp=None):
    return subprocess.run(["git", "-C", repo, *args], input=inp, capture_output=True, check=True,
                          env=env).stdout


def main():
    repo, first, path, tmp_index = sys.argv[1:5]
    commits = git(repo, "rev-list", "--reverse", "--topo-order", f"{first}^..main").decode().split()
    print(f"{len(commits)} commits from {first[:8]} to main")
    mapping = {}
    new_of = {}
    for c in commits:
        raw = git(repo, "cat-file", "commit", c)
        head, msg = raw.split(b"\n\n", 1)
        hdr = {}
        parents = []
        for line in head.decode().split("\n"):
            k, v = line.split(" ", 1)
            if k == "parent":
                parents.append(v)
            elif k in ("tree", "author", "committer"):
                hdr[k] = v
            else:
                raise SystemExit(f"unexpected header {k} in {c}; stop")
        if len(parents) != 1:
            raise SystemExit(f"{c} has {len(parents)} parents; this script replays a straight line only")
        tree = hdr["tree"]
        has = git(repo, "ls-tree", tree, "--", path).strip() != b""
        if has:
            env = dict(os.environ, GIT_INDEX_FILE=tmp_index)
            git(repo, "read-tree", tree, env=env)
            git(repo, "update-index", "--force-remove", "--", path, env=env)
            new_tree = git(repo, "write-tree", env=env).decode().strip()
            os.remove(tmp_index)
        else:
            new_tree = tree
        # references to earlier replayed commits, by their full eight-character prefix
        text = msg.decode("utf-8")
        for old8, new8 in mapping.items():
            text = re.sub(rf"\b{old8}\b", new8, text)
        an, ae_rest = hdr["author"].split(" <", 1)
        ae, adate = ae_rest.split("> ", 1)
        cn, ce_rest = hdr["committer"].split(" <", 1)
        ce, cdate = ce_rest.split("> ", 1)
        env = dict(os.environ, GIT_AUTHOR_NAME=an, GIT_AUTHOR_EMAIL=ae, GIT_AUTHOR_DATE=adate,
                   GIT_COMMITTER_NAME=cn, GIT_COMMITTER_EMAIL=ce, GIT_COMMITTER_DATE=cdate)
        parent = new_of.get(parents[0], parents[0])
        new = git(repo, "commit-tree", new_tree, "-p", parent, "-F", "-", env=env,
                  inp=text.encode("utf-8")).decode().strip()
        new_of[c] = new
        mapping[c[:8]] = new[:8]
        print(f"  {c[:8]} -> {new[:8]}  tree {'without the CSV' if has else 'unchanged'}"
              f"{'; message references mapped' if text.encode('utf-8') != msg else ''}")
    old_tip, new_tip = commits[-1], new_of[commits[-1]]
    t_old = git(repo, "rev-parse", f"{old_tip}^{{tree}}").decode().strip()
    t_new = git(repo, "rev-parse", f"{new_tip}^{{tree}}").decode().strip()
    print(f"tip trees equal: {t_old == t_new}")
    bad = 0
    for c in commits:
        d = git(repo, "diff-tree", "-r", "--name-only", "--no-commit-id", c, new_of[c]).decode().split()
        if d not in ([], [path]):
            bad += 1
            print(f"  {c[:8]}: trees differ in {d}")
        o = git(repo, "log", "-1", "--format=%an|%ae|%ad|%cn|%ce|%cd", "--date=raw", c)
        nn = git(repo, "log", "-1", "--format=%an|%ae|%ad|%cn|%ce|%cd", "--date=raw", new_of[c])
        if o != nn:
            bad += 1
            print(f"  {c[:8]}: identity or dates differ")
    big = git(repo, "rev-list", "--objects", f"{first}^..{new_tip}").decode()
    blob = git(repo, "rev-parse", f"{first}:{path}").decode().strip()
    print(f"the CSV's blob {blob[:8]} reachable from the new tip: {blob in big}")
    print(f"checks: {'all passed' if bad == 0 and t_old == t_new and blob not in big else 'FAILED'}")
    print(f"OLD {old_tip}\nNEW {new_tip}")


if __name__ == "__main__":
    main()
