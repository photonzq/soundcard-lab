"""Fast-forwards main to the branch dark-theme in the shared checkout while another session's uncommitted edits stay in
its working files. A plain `git merge --ff-only` refuses when a file the branch changes has local edits; this script
does what the fast-forward does, with those edits kept:
  1. it checks that the index holds nothing staged, that main is the branch's merge base and still the commit given,
     and that no .git lock exists;
  2. for each file the branch changes that has no local edit, it checks out the branch's version (`git checkout
     <branch> -- <files>`);
  3. for each file the branch changes that has local edits, it merges three ways, `git merge-file -p` of the working
     file, main's version as the base and the branch's version, and writes the result only if there is no conflict;
  4. it moves main to the branch (`git update-ref`, guarded by main's old commit) and sets the index to the branch's
     tree without touching the working tree (`git read-tree`);
  5. it prints `git status --short`, so that only the other session's edits remain, and checks for each file of step 3
     that the lines the other session added are still in it.
It stops before step 4 if anything fails; the working files of step 3 are backed up beforehand by the caller.

Run:  python merge_into_main.py <repository root> <main's commit> <branch>
"""
import subprocess
import sys
from pathlib import Path

ROOT, OLD, BRANCH = Path(sys.argv[1]), sys.argv[2], sys.argv[3]


def git(*args, check=True, text=True):
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=text)
    if check and r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.strip() if text else r.stderr}")
    return r


def main():
    if git("diff", "--cached", "--quiet", check=False).returncode != 0:
        raise SystemExit("the index holds staged changes: stop")
    main_sha = git("rev-parse", "main").stdout.strip()
    branch_sha = git("rev-parse", BRANCH).stdout.strip()
    if not main_sha.startswith(OLD) or git("merge-base", "main", BRANCH).stdout.strip() != main_sha:
        raise SystemExit("main moved or is not the branch's merge base: stop")
    if list((ROOT / ".git").glob("*.lock")):
        raise SystemExit("a .git lock exists: stop")
    changed = [f for f in git("diff", "--name-only", f"{main_sha}..{branch_sha}").stdout.split("\n") if f]
    local = set(f for f in git("diff", "--name-only").stdout.split("\n") if f)
    clean = [f for f in changed if f not in local]
    edited = [f for f in changed if f in local]
    print(f"{len(changed)} files changed by the branch: {len(clean)} without local edits, {len(edited)} with: {edited}")

    added_before = {}
    for f in edited:
        diff = git("diff", main_sha, "--", f).stdout
        added_before[f] = [ln[1:] for ln in diff.split("\n") if ln.startswith("+") and not ln.startswith("+++")]

    merged = {}
    for f in edited:
        base = git("show", f"{main_sha}:{f}", text=False).stdout
        theirs = git("show", f"{branch_sha}:{f}", text=False).stdout
        tmp = ROOT / ".git" / "merge-tmp"
        tmp.mkdir(exist_ok=True)
        (tmp / "base").write_bytes(base)
        (tmp / "branch").write_bytes(theirs)
        work = (ROOT / f).read_bytes()
        # the stored versions have LF and the working file may have CRLF: merge all three in LF, so that line endings
        # alone make no conflict, and give the result the working file's endings below
        (tmp / "base").write_bytes(base.replace(b"\r\n", b"\n"))
        (tmp / "branch").write_bytes(theirs.replace(b"\r\n", b"\n"))
        (tmp / "work").write_bytes(work.replace(b"\r\n", b"\n"))
        r = subprocess.run(["git", "merge-file", "-p", str(tmp / "work"), str(tmp / "base"), str(tmp / "branch")],
                           capture_output=True)
        for p in tmp.iterdir():
            p.unlink()
        tmp.rmdir()
        if r.returncode != 0:
            raise SystemExit(f"{f}: the three-way merge has {r.returncode} conflict(s): stop, nothing moved")
        out = r.stdout
        if b"\r\n" in work:  # keep the working file's line endings
            out = out.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        merged[f] = out

    if clean:
        git("checkout", branch_sha, "--", *clean)
    for f, out in merged.items():
        (ROOT / f).write_bytes(out)
    git("update-ref", "refs/heads/main", branch_sha, main_sha)
    git("read-tree", branch_sha)
    print("main moved to", branch_sha[:8])
    print(git("status", "--short").stdout)
    for f in edited:
        now = git("diff", "HEAD", "--", f).stdout
        added_now = [ln[1:] for ln in now.split("\n") if ln.startswith("+") and not ln.startswith("+++")]
        lost = [ln for ln in added_before[f] if ln not in added_now]
        print(f"{f}: the other session's {len(added_before[f])} added lines, {len(lost)} lost")
        for ln in lost[:5]:
            print("   lost:", ln[:100])


if __name__ == "__main__":
    main()
