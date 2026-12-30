"""android-port brought even with main, as the user asked (framework_plan.md, Section 179.5's build): android-port held
one commit that main lacked, fede02e9 (the vendored QR Code generator's serialVersionUID), so it is merged into main,
main the first parent, and android-port's worktree then fast-forwards to that merge, so that both branches name it.

The merge's tree is git merge-tree's (refused on a conflict); the commit is made with commit-tree and the
repository's own identity, main moved by update-ref only from the main it was made on, the shared index given the
merge's blobs for the changed paths alone, and a working file written with the merged text only where it held main's
(a new file only where none is). The worktree's merge is `git merge --ff-only`, refused unless its tree is clean.

    python merge_android_port.py <main's commit> <android-port's commit> <android-port's worktree>

Run from the repository root.
"""
import pathlib
import subprocess
import sys

MSG = """Merge android-port into main: the QR Code generator's serialVersionUID

The user asked to bring android-port even with main. android-port held one commit that main lacked, fede02e9 (the
vendored QR Code generator's DataTooLongException declares serialVersionUID, so that javac -Xlint:all gives no
warning); it is merged here, and android-port is fast-forwarded to this merge, so that both branches name it.
"""


def git(*args, data=None, cwd=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], input=data, capture_output=True, cwd=cwd)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args[:3])} failed: {(r.stdout + r.stderr).decode(errors='replace')}")
    return r.stdout


def lf(b):
    if b"\0" in b:
        raise SystemExit("a NUL byte: the file was read stale")
    return b.replace(b"\r\n", b"\n")


def main():
    want_main, want_port, worktree = sys.argv[1], sys.argv[2], sys.argv[3]
    head = git("rev-parse", "main").decode().strip()
    port = git("rev-parse", "android-port").decode().strip()
    if not head.startswith(want_main) or not port.startswith(want_port):
        raise SystemExit(f"main is {head[:8]} and android-port {port[:8]}: not the commits named")
    if git("status", "--porcelain", cwd=worktree).strip():
        raise SystemExit("android-port's worktree has changes: stopped")
    tree = git("merge-tree", "--write-tree", "main", "android-port").decode().split()[0]
    new = git("commit-tree", tree, "-p", head, "-p", port, "-F", "-", data=MSG.encode()).decode().strip()
    changes = git("diff-tree", "-r", "--no-renames", head, new).decode().splitlines()
    git("update-ref", "refs/heads/main", new, head)
    for line in changes:  # ":<old mode> <new mode> <old blob> <new blob> <status>\t<path>"
        meta, path = line.split("\t", 1)
        _, mode, old_blob, new_blob, status = meta.split()
        if status == "D":
            raise SystemExit(f"{path}: the merge deletes it, which this script does not expect")
        git("update-index", "--add", "--cacheinfo", f"{mode},{new_blob},{path}")
        data = git("cat-file", "-p", new_blob)
        p = pathlib.Path(path)
        if status == "A":
            if p.exists():
                print(f"{path} exists in the working tree: left as it is")
            else:
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(data)
            continue
        raw = p.read_bytes()
        if lf(raw) == lf(git("cat-file", "-p", old_blob)):
            p.write_bytes(data.replace(b"\n", b"\r\n") if b"\r\n" in raw else data)
        else:
            print(f"{path} differs from main's text in the working tree: left as it is")
    print("main at", new[:8])
    print(git("merge", "--ff-only", new, cwd=worktree).decode().strip().splitlines()[0])
    print("android-port at", git("rev-parse", "--short=8", "android-port").decode().strip())


if __name__ == "__main__":
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    main()
