"""Commits plan Section 159.56 (the AAudio review's findings and fixes) on android-port through a private index. Every
edited file is rebuilt from HEAD's text by this work's own scripts in a scratch copy of the tree and taken only when it
equals the working file (line ends aside), so that no other session's uncommitted edit goes in; the new files come from
the working tree, none tracked yet. The new tree must differ from HEAD's in these paths alone, and the branch moves only
from the HEAD read at the start; the worktree's index then takes the new blobs, its SHA-1 trailer checked. The identity
is the repository's own (git config).

    python commit_159_56.py <repository root> <scratch folder> <message file>
"""
import hashlib
import os
import shutil
import subprocess
import sys

ROOT, SCRATCH, MSGFILE = sys.argv[1], sys.argv[2], sys.argv[3]
BRANCH = "android-port"
A = "notes/framework/scripts_archive/android_port/"
EDITED = ["engine/src/aaudio_stream.cpp", "engine/src/android_reports.cpp", "engine/src/android_reports.h",
          "engine/src/ingest.cpp", "engine/src/ingest.h", "engine/src/output.cpp", "engine/src/output.h",
          "engine/apps/engine_main.cpp", "engine/diagnostics/dsp_checks.cpp", "gateway/src/preset.cpp",
          "android/jni/scm_bridge.cpp", "android/src/scm/app/Bridge.java", "android/src/scm/app/SystemReports.java",
          "frontend/web/app.js", "frontend/checks/page_logic_check.js", "notes/framework/interfaces.md",
          "notes/framework/android_aaudio_review.md", "notes/framework/framework_plan.md",
          "notes/framework/scripts_archive/README.md"]
NEW = [A + n for n in ("section159_56.md", "review_verdicts.md", "edit_aaudio_review.py",
                       "edit_aaudio_review_stream.py", "edit_aaudio_review_page.py", "edit_volume_tag.py",
                       "edit_settle_reference.py", "append_review_verdicts.py", "insert_159_56.py", "readme_159_56.py",
                       "commit_159_56.py")]
ROOT_SCRIPTS = ["edit_aaudio_review.py", "edit_aaudio_review_stream.py", "edit_aaudio_review_page.py",
                "edit_volume_tag.py", "edit_settle_reference.py"]
FILE_SCRIPTS = [("append_review_verdicts.py", "notes/framework/android_aaudio_review.md"),
                ("insert_159_56.py", "notes/framework/framework_plan.md"),
                ("readme_159_56.py", "notes/framework/scripts_archive/README.md")]


def git(*args, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=ROOT, env=env, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def text_of(path):
    return open(path, encoding="utf-8", newline="").read().replace("\r\n", "\n")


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
    env = dict(os.environ, GIT_INDEX_FILE=os.path.join(os.path.abspath(SCRATCH), "index"))
    if git("symbolic-ref", "HEAD").decode().strip() != f"refs/heads/{BRANCH}":
        sys.exit(f"HEAD is not {BRANCH}")
    old = git("rev-parse", "HEAD").decode().strip()
    for p in NEW:
        if git("ls-tree", old, "--", p).strip():
            sys.exit(f"{p} is tracked already")
    base = os.path.join(os.path.abspath(SCRATCH), "tree")
    shutil.rmtree(base, ignore_errors=True)
    for p in EDITED:
        dst = os.path.join(base, p)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        open(dst, "wb").write(git("show", f"{old}:{p}"))
    os.makedirs(os.path.join(base, A), exist_ok=True)
    for n in ROOT_SCRIPTS + [f for f, _ in FILE_SCRIPTS] + ["section159_56.md", "review_verdicts.md"]:
        shutil.copyfile(os.path.join(ROOT, A, n), os.path.join(base, A, n))
    for n in ROOT_SCRIPTS:
        subprocess.run([sys.executable, os.path.join(base, A, n), base], check=True)
    for n, p in FILE_SCRIPTS:
        subprocess.run([sys.executable, os.path.join(base, A, n), os.path.join(base, p)], check=True)
    modes = {}
    for p in EDITED:
        if text_of(os.path.join(base, p)) != text_of(os.path.join(ROOT, p)):
            sys.exit(f"{p}: {old[:8]}'s text with this work's scripts is not the working file: another edit stands in it")
        modes[p] = git("ls-tree", old, "--", p).decode().split()[0]
    print(f"{len(EDITED)} edited files: {old[:8]}'s text with this work's scripts equals each working file")
    sources = {p: os.path.join(base, p) for p in EDITED}
    sources.update({p: os.path.join(ROOT, p) for p in NEW})
    modes.update({p: "100644" for p in NEW})
    git("read-tree", old, env=env)
    blobs = {}
    for p, src in sources.items():
        blobs[p] = blob_of(p, src, env)
        git("update-index", "--add", "--cacheinfo", f"{modes[p]},{blobs[p]},{p}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    changed = set(git("diff-tree", "-r", "--name-only", old, tree).decode().split())
    if changed != set(sources):
        sys.exit(f"the new tree differs from HEAD's in other paths too: {sorted(changed ^ set(sources))}")
    new = git("commit-tree", tree, "-p", old, "-F", os.path.abspath(MSGFILE), env=env).decode().strip()
    git("update-ref", f"refs/heads/{BRANCH}", new, old)
    for p, b in blobs.items():
        git("update-index", "--add", "--cacheinfo", f"{modes[p]},{b},{p}")
    path = git("rev-parse", "--git-path", "index").decode().strip()
    data = open(path if os.path.isabs(path) else os.path.join(ROOT, path), "rb").read()
    ok = hashlib.sha1(data[:-20]).digest() == data[-20:]
    print(f"{BRANCH} {old[:8]} -> {new[:8]}: {len(sources)} paths; index trailer {'ok' if ok else 'NOT OK'}")


if __name__ == "__main__":
    main()
