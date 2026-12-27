"""Commits plan Section 159.48 (the merge with main prepared) on android-port through a private index: the plan with
159.48 (insert_subsection159.py) and the archive's index with its rows (add_readme_rows.py), each built from HEAD's
text by those scripts in a scratch copy of their folders and taken only when it equals the working file (line ends
aside), so that no other session's uncommitted edit goes in; the new files of the section from the working tree, each
checked against an ordinary read and for NUL bytes, and none tracked yet. The new tree must differ from HEAD's in
these paths alone, and the branch moves only from the HEAD read at the start; the worktree's index then takes the new
blobs for these paths alone, and its SHA-1 trailer is checked. The identity is the repository's own (git config).

    python commit_section159_48.py <repository root> <private index path>
"""
import hashlib
import os
import shutil
import subprocess
import sys

ROOT, PRIVATE = sys.argv[1], sys.argv[2]
BRANCH = "android-port"
A = "notes/framework/scripts_archive/android_port/"
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
NEW = [A + n for n in ("section159_48.md", "merge_probe.py", "commit_section159_48.py", "readme_rows_159_48.txt")]
AFTER = "| `android_port/readme_rows_159_47.txt` |"
MSG = ("Plan Section 159.48: the merge of android-port into main prepared, as the user asked: a trial merge touching no "
       "checkout finds three conflicts (engine_main.cpp, where main moved plat_init ahead for Section 161 and the "
       "branch's Android hub stood after it; platform_checks.cpp; packaging/web_licenses.cmake, added on both sides, "
       "the branch's copy taken) with their proposed resolutions, and one break it cannot show: main's instance lock "
       "opens its file with shm_open, which bionic lacks (NDK r30 bits/posix_limits.h), so the merged tree does not "
       "build for Android; two ways for the user (L1 a lock file in TMPDIR, L2 no lock on Android). The rest merges "
       "by itself and was checked: command codes, the gateway's functions, 33 of 33 page checks on the merged pages, "
       "the plan's numbers and labels, interfaces.md. The builds to run before main moves and how the merge is made. "
       "merge_probe.py repeats the probe")


def git(*args, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=ROOT, env=env, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def text_of(path):
    return open(path, encoding="utf-8", newline="").read().replace("\r\n", "\n")


def built(old):
    """The plan and the index: HEAD's text in a scratch copy of the archive's folders, the two scripts run there."""
    base = os.path.join(os.path.dirname(os.path.abspath(PRIVATE)), "base_tree")
    shutil.rmtree(base, ignore_errors=True)
    for p in (PLAN, README):
        dst = os.path.join(base, p)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        open(dst, "wb").write(git("show", f"{old}:{p}"))
    os.makedirs(os.path.join(base, A), exist_ok=True)
    for n in ("insert_subsection159.py", "add_readme_rows.py", "section159_48.md", "readme_rows_159_48.txt"):
        shutil.copyfile(os.path.join(ROOT, A, n), os.path.join(base, A, n))
    subprocess.run([sys.executable, os.path.join(base, A, "insert_subsection159.py"), "section159_48.md", "-", "AD62"],
                   check=True)
    subprocess.run([sys.executable, os.path.join("android_port", "add_readme_rows.py"),
                    os.path.join("android_port", "readme_rows_159_48.txt"), AFTER],
                   cwd=os.path.join(base, "notes/framework/scripts_archive"), check=True)
    out = {}
    for p in (PLAN, README):
        out[p] = os.path.join(base, p)
        if text_of(out[p]) != text_of(os.path.join(ROOT, p)):
            sys.exit(f"{p}: {old[:8]}'s text with this section's insert is not the working file: another edit stands in it")
        print(f"{p}: {old[:8]}'s text with this section's insert equals the working file")
    return out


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
    env = dict(os.environ, GIT_INDEX_FILE=PRIVATE)
    if git("symbolic-ref", "HEAD").decode().strip() != f"refs/heads/{BRANCH}":
        sys.exit(f"HEAD is not {BRANCH}")
    old = git("rev-parse", "HEAD").decode().strip()
    for p in NEW:
        if git("ls-tree", old, "--", p).strip():
            sys.exit(f"{p} is tracked already")
    sources = {p: os.path.join(ROOT, p) for p in NEW}
    sources.update(built(old))
    git("read-tree", old, env=env)
    blobs = {}
    for p, src in sources.items():
        blobs[p] = blob_of(p, src, env)
        git("update-index", "--add", "--cacheinfo", f"100644,{blobs[p]},{p}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    changed = set(git("diff-tree", "-r", "--name-only", old, tree).decode().split())
    if changed != set(sources):
        sys.exit(f"the new tree differs from HEAD's in other paths too: {sorted(changed ^ set(sources))}")
    new = git("commit-tree", tree, "-p", old, "-m", MSG, env=env).decode().strip()
    git("update-ref", f"refs/heads/{BRANCH}", new, old)
    for p, b in blobs.items():
        git("update-index", "--add", "--cacheinfo", f"100644,{b},{p}")
    path = git("rev-parse", "--git-path", "index").decode().strip()
    data = open(path if os.path.isabs(path) else os.path.join(ROOT, path), "rb").read()
    ok = hashlib.sha1(data[:-20]).digest() == data[-20:]
    print(f"{BRANCH} {old[:8]} -> {new[:8]}: {len(sources)} paths; index trailer {'ok' if ok else 'NOT OK'}")


if __name__ == "__main__":
    main()
