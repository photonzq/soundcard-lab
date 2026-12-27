"""Commits plan Section 110.22, the pages without ASIO, on a branch through a private index: the five page and check
files as edit_pages_without_asio.py edits them, the plan with 110.22 (append_110_22.py), the archive's index with this
work's rows (readme_pages_without_asio.py), and this work's files in scripts_archive/asio_plan/.

Each edited file's blob is built from HEAD's text by this work's own script, in a copy beside the private index, and
taken only when it equals the working file (line ends aside), so that no other session's uncommitted edit goes in.
Every new file's blob comes from the working file through git's own conversion (hash-object --path), checked against
an ordinary read of the file and for NUL bytes (the Drive checkout can hand git stale content); a new file must not be
tracked yet. Each edited file keeps HEAD's mode. The new tree must differ from HEAD's in these paths alone, and the
branch moves only from the HEAD read at the start (update-ref with the old value). The checkout's index then takes the
new blobs for these paths alone, and its SHA-1 trailer is checked. The identity is the repository's own (git config).
The same method as licences/commit_web_licences.py.

    python commit_pages_without_asio.py <repository root> <private index path> <branch>
"""
import hashlib
import os
import shutil
import subprocess
import sys
import time

ROOT, PRIVATE, BRANCH = sys.argv[1], sys.argv[2], sys.argv[3]
A = "notes/framework/scripts_archive/asio_plan/"
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
EDITED = ["frontend/web/settings.js", "frontend/web/generator.html", "frontend/web/generator.js",
          "frontend/checks/page_logic_check.js", "frontend/checks/generator_page_check.js"]
NEW = [A + n for n in ("section110_22.md", "edit_pages_without_asio.py", "append_110_22.py",
                       "readme_pages_without_asio.py", "commit_pages_without_asio.py")]
MSG = ("The pages without ASIO (plan Section 110.22): the Settings dialog names Steinberg's logo file in data-src and "
       "copies it into src only when the logo first shows, since a browser fetches an image's src even when it is "
       "hidden, so the Linux package, the Android app and a Windows package without ASIO no longer answer it with a "
       "404; the generator page's Margin bubble shows its two sentences on ASIO only while the device lists hold an "
       "ASIO driver or the output runs on one; page_logic_check.js (2 new checks) and generator_page_check.js (7 new "
       "checks) check both and pass")


def git(*args, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=ROOT, env=env, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def text_of(path):
    return open(path, encoding="utf-8", newline="").read().replace("\r\n", "\n")


def same_as_working(path, copy, old):
    if text_of(copy) != text_of(os.path.join(ROOT, path)):
        sys.exit(f"{path}: {old[:8]}'s text with this work's edit is not the working file: another edit stands in it")
    print(f"{path}: {old[:8]}'s text with this work's edit equals the working file")


def built(old):
    """The edited files, the plan and the index: HEAD's text in a copy of their folders, this work's scripts run on it."""
    base = os.path.join(os.path.dirname(os.path.abspath(PRIVATE)), "base_tree")
    shutil.rmtree(base, ignore_errors=True)
    for p in EDITED + [PLAN, README]:
        dst = os.path.join(base, p)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        open(dst, "wb").write(git("show", f"{old}:{p}"))
    run = lambda script, *args: subprocess.run([sys.executable, os.path.join(ROOT, A, script), *args], check=True)
    run("edit_pages_without_asio.py", base)
    run("append_110_22.py", os.path.join(base, PLAN))
    run("readme_pages_without_asio.py", os.path.join(base, README))
    out = {}
    for p in EDITED + [PLAN, README]:
        out[p] = os.path.join(base, p)
        same_as_working(p, out[p], old)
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


def index_trailer_ok():
    path = git("rev-parse", "--git-path", "index").decode().strip()
    data = open(path if os.path.isabs(path) else os.path.join(ROOT, path), "rb").read()
    return hashlib.sha1(data[:-20]).digest() == data[-20:]


def main():
    env = dict(os.environ, GIT_INDEX_FILE=PRIVATE)
    if git("symbolic-ref", "HEAD").decode().strip() != f"refs/heads/{BRANCH}":
        sys.exit(f"HEAD is not {BRANCH}")
    old = git("rev-parse", "HEAD").decode().strip()
    for p in NEW:
        if git("ls-tree", old, "--", p).strip():
            sys.exit(f"{p} is tracked already")
    modes = {}
    for p in EDITED + [PLAN, README]:
        modes[p] = git("ls-tree", old, "--", p).decode().split()[0]
    sources = {p: os.path.join(ROOT, p) for p in NEW}
    sources.update(built(old))
    git("read-tree", old, env=env)
    blobs = {}
    for p, src in sources.items():
        blobs[p] = blob_of(p, src, env)
        git("update-index", "--add", "--cacheinfo", f"{modes.get(p, '100644')},{blobs[p]},{p}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    changed = set(git("diff-tree", "-r", "--name-only", old, tree).decode().split())
    if changed != set(sources):
        sys.exit(f"the new tree differs from HEAD's in other paths too: {sorted(changed ^ set(sources))}")
    new = git("commit-tree", tree, "-p", old, "-m", MSG, env=env).decode().strip()
    git("update-ref", f"refs/heads/{BRANCH}", new, old)
    for p, b in blobs.items():
        for attempt in range(10):
            r = subprocess.run(["git", "--no-optional-locks", "update-index", "--add", "--cacheinfo",
                                f"{modes.get(p, '100644')},{b},{p}"], cwd=ROOT, capture_output=True)
            if r.returncode == 0:
                break
            time.sleep(3)
        else:
            left = " ".join(f"{modes.get(pp, '100644')},{bb},{pp}" for pp, bb in blobs.items())
            sys.exit(f"{BRANCH} moved to {new[:8]}, but the checkout's index could not be written: "
                     f"{r.stderr.decode(errors='replace').strip()}; finish with git update-index --add --cacheinfo "
                     f"for each of: {left}")
    print(f"{BRANCH} {old[:8]} -> {new[:8]}: {len(sources)} paths; index trailer "
          f"{'ok' if index_trailer_ok() else 'NOT OK: tell the other sessions'}")


if __name__ == "__main__":
    main()
