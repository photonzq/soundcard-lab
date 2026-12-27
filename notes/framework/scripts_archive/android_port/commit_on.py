"""Makes a commit on top of a given commit without moving any branch or touching any checkout, through a private
index: new files whole from the working tree, and each named file as the base commit's text with one's own script run
on it (the script takes the file's path as its only argument). Every blob is checked against an ordinary read of its
source and for NUL bytes, a new file must not be in the base yet, and each built file keeps the base's mode; the new
tree must differ from the base's in the named paths alone. Prints the new commit and writes it to commit_on.txt in the
scratch folder. The identity is the repository's own (git config).

    python commit_on.py <repository root> <scratch folder> <base commit> <message file> <spec> [<spec> ...]
      spec  new:<path>                 a file the base lacks, committed whole from the working tree
            built:<path>=<script>      the base's text of <path> with <script> (a path from the root) run on a copy
"""
import os
import shutil
import subprocess
import sys

ROOT, SCRATCH, BASE, MSGFILE, SPECS = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5:]


def git(*args, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=ROOT, env=env, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def blob_of(path, src, env):
    raw = open(src, "rb").read()
    blob = git("hash-object", "-w", "--path", path, src, env=env).decode().strip()
    stored = git("cat-file", "-p", blob, env=env)
    if stored not in (raw, raw.replace(b"\r\n", b"\n")):
        sys.exit(f"{path}: the blob differs from the file as read ({len(stored)} against {len(raw)} bytes)")
    if b"\0" in stored:
        sys.exit(f"{path}: NUL bytes in the blob")
    return blob


def main():
    os.makedirs(SCRATCH, exist_ok=True)
    env = dict(os.environ, GIT_INDEX_FILE=os.path.join(os.path.abspath(SCRATCH), "index_on"))
    base = git("rev-parse", BASE).decode().strip()
    built_dir = os.path.join(os.path.abspath(SCRATCH), "built_on")
    shutil.rmtree(built_dir, ignore_errors=True)
    os.makedirs(built_dir)
    sources, modes = {}, {}
    for n, spec in enumerate(SPECS):
        kind, _, rest = spec.partition(":")
        if kind == "new":
            if git("ls-tree", base, "--", rest).strip():
                sys.exit(f"{rest} is in the base already")
            sources[rest], modes[rest] = os.path.join(ROOT, rest), "100644"
        elif kind == "built":
            path, _, script = rest.partition("=")
            modes[path] = git("ls-tree", base, "--", path).decode().split()[0]
            copy = os.path.join(built_dir, f"{n}_{os.path.basename(path)}")
            open(copy, "wb").write(git("show", f"{base}:{path}"))
            subprocess.run([sys.executable, os.path.join(ROOT, script), copy], check=True)
            sources[path] = copy
        else:
            sys.exit(f"unknown spec {spec}")
    git("read-tree", base, env=env)
    for p, src in sources.items():
        git("update-index", "--add", "--cacheinfo", f"{modes[p]},{blob_of(p, src, env)},{p}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    changed = set(git("diff-tree", "-r", "--name-only", base, tree).decode().split())
    if changed != set(sources):
        sys.exit(f"the new tree differs from the base's in other paths too: {sorted(changed ^ set(sources))}")
    new = git("commit-tree", tree, "-p", base, "-F", os.path.abspath(MSGFILE), env=env).decode().strip()
    with open(os.path.join(SCRATCH, "commit_on.txt"), "w", encoding="utf-8") as fh:
        fh.write(new + "\n")
    print(f"commit {new[:8]} on {base[:8]}: {len(sources)} paths (no branch moved)")


if __name__ == "__main__":
    main()
