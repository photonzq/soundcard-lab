"""Commits the licences in the pages as the user chose them (framework_plan.md, Section 166.8): the top CMakeLists.txt,
the Settings dialog and the two package checks as edit_web_licences.py edits them, packaging/web_licenses.cmake, the
plan with 166.8 (append_166_8.py), the archive's index with this work's rows (readme_licences_built.py), and this work's
scripts and the section's copy in scripts_archive/licences/.

Each edited file's blob is built from HEAD's text by this work's own script, in a copy beside the private index, and
accepted only when it equals the working file, so that no other session's uncommitted edit goes in. Every new file's
blob comes from the working file through git's own conversion (hash-object --path), checked against an ordinary read
of the file and for NUL bytes (the Drive checkout can hand git stale content). Main moves only from the HEAD read
before the commit; the shared index then takes the new blobs for these paths alone. The identity is the repository's
own (git config). The same method as commit_licences_notes.py.

    python commit_web_licences.py <repository root> <private index path>
"""
import os
import shutil
import subprocess
import sys
import time

ROOT, PRIVATE = sys.argv[1], sys.argv[2]
A = "notes/framework/scripts_archive/licences/"
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
EDITED = ["CMakeLists.txt", "frontend/web/settings.js", "packaging/package_check_linux.py",
          "packaging/package_check_windows.py"]
NEW = ["packaging/web_licenses.cmake"] + [A + n for n in (
    "section166_8.md", "append_166_8.py", "edit_web_licences.py", "commit_web_licences.py", "readme_licences_built.py")]
MSG = ("The licences in the pages, as the user chose (plan Section 166.8): every build copies the texts its package "
       "carries, unchanged and under the names of licenses/ (.md as .txt), into web/licenses/ with a minimal index.html "
       "(packaging/web_licenses.cmake, written at configure time; one list for the packages and, as a script, for the "
       "Android app's build), the gateway serving them at /static/licenses/; the Settings dialog ends with a link to the "
       "index; the package checks expect it. No source pointer, at the user's word. Checked by the Linux package's "
       "configure step and the script with the Android set")


def git(*args, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=ROOT, env=env, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def same_as_working(path, copy, old):
    work = open(os.path.join(ROOT, path), encoding="utf-8", newline="").read().replace("\r\n", "\n")
    mine = open(copy, encoding="utf-8", newline="").read().replace("\r\n", "\n")
    if mine != work:
        sys.exit(f"{path}: {old[:8]}'s text with this work's edit is not the working file: another edit stands in it")
    print(f"{path}: {old[:8]}'s text with this work's edit equals the working file")


def built_files(old):
    """The edited files: HEAD's text in a copy of their folders, edit_web_licences.py run on it."""
    base = os.path.join(os.path.dirname(os.path.abspath(PRIVATE)), "base_tree")
    shutil.rmtree(base, ignore_errors=True)
    for p in EDITED:
        dst = os.path.join(base, p)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        open(dst, "wb").write(git("show", f"{old}:{p}"))
    subprocess.run([sys.executable, os.path.join(ROOT, A, "edit_web_licences.py"), base], check=True)
    out = {}
    for p in EDITED:
        out[p] = os.path.join(base, p)
        same_as_working(p, out[p], old)
    return out


def built_one(path, old, script):
    copy = os.path.join(os.path.dirname(os.path.abspath(PRIVATE)), "base_" + os.path.basename(path))
    open(copy, "wb").write(git("show", f"{old}:{path}"))
    subprocess.run([sys.executable, os.path.join(ROOT, A, script), copy], check=True)
    same_as_working(path, copy, old)
    return copy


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
    old = git("rev-parse", "HEAD").decode().strip()
    sources = {p: os.path.join(ROOT, p) for p in NEW}
    sources.update(built_files(old))
    sources[PLAN] = built_one(PLAN, old, "append_166_8.py")
    sources[README] = built_one(README, old, "readme_licences_built.py")
    git("read-tree", old, env=env)
    blobs = {}
    for p, src in sources.items():
        blobs[p] = blob_of(p, src, env)
        git("update-index", "--add", "--cacheinfo", f"100644,{blobs[p]},{p}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    new = git("commit-tree", tree, "-p", old, "-m", MSG, env=env).decode().strip()
    git("update-ref", "refs/heads/main", new, old)
    for p, b in blobs.items():
        for attempt in range(10):
            r = subprocess.run(["git", "--no-optional-locks", "update-index", "--add", "--cacheinfo", f"100644,{b},{p}"],
                               cwd=ROOT, capture_output=True)
            if r.returncode == 0:
                break
            time.sleep(3)
        else:
            left = " ".join(f"100644,{bb},{pp}" for pp, bb in blobs.items())
            sys.exit(f"main moved to {new[:8]}, but the shared index could not be written: "
                     f"{r.stderr.decode(errors='replace').strip()}; finish with git update-index --add --cacheinfo for "
                     f"each of: {left}")
    print(f"main {old[:8]} -> {new[:8]}: {len(sources)} paths")


if __name__ == "__main__":
    main()
