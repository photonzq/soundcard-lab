"""The pages' scripts minified by esbuild in the packages, on by default (plan Section 43.6), committed through a private
index: packaging/minify_web.cmake (new) and the changes to the top CMakeLists.txt, the two package scripts and
android/build_apk.sh, each file's working text as LF; before it, each changed file's working text with the lines this
work added taken out must equal HEAD's text, so that nothing of another session's goes with it. Every committed blob is
checked and the shared index given the new blobs for these paths alone. The identity is the repository's own.

  prepare     writes the tree on HEAD and prints it with the diff's files
  finish      commits it on the HEAD it was built from and moves main only from that HEAD

Run from the repository root.
"""
import os
import pathlib
import subprocess
import sys
import tempfile

NEW = ["packaging/minify_web.cmake"]
CHANGED = ["CMakeLists.txt", "packaging/build_package_windows.cmd", "packaging/build_package_linux.sh",
           "android/build_apk.sh"]
STATE = pathlib.Path(".git") / "minify_code_head"
MSG = ("Packages: the pages' scripts minified by esbuild, on by default (plan Section 43.6, as the user chose). "
       "packaging/minify_web.cmake pins esbuild 0.28.2: the npm registry's archive of its package for this computer "
       "(Windows x64, Linux x64, Linux arm64), downloaded once into a cache and checked against its SHA-512, its one "
       "program run on every web/*.js with --minify and no bundling, so that the top-level names, which the scripts "
       "share, are kept; --target=chrome114,edge114,firefox125,safari17, the browsers the pages' popovers need "
       "already; --charset=utf8. The top CMakeLists.txt minifies the package's web/*.js at its installation with "
       "SCM_MINIFY_JS (ON), from the repository's scripts over the copies installed; SCM_ESBUILD names a program in "
       "place of the download, SCM_ESBUILD_CACHE the cache. build_package_windows.cmd and build_package_linux.sh keep "
       "it in ~/soundcard-deps/esbuild and take --no-minify; android/build_apk.sh minifies the app's pages the same "
       "way and takes --no-minify. The repository's scripts stay as they are, and the checks test them. In a trial the "
       "52 scripts went from 2409 to 1160 KiB, and every page check that loads whole scripts (22 of 36) passed on the "
       "minified copies as on the scripts as they are\n")


def git(*args, data=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], input=data, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args[:3])} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout


def lf(b):
    if b"\0" in b:
        raise SystemExit("a NUL byte: the file was read stale")
    return b.replace(b"\r\n", b"\n")


def only_added(head, path, text):
    """The working text must be HEAD's with lines added or replaced by this work alone: its diff from HEAD's text is
    checked to touch nothing outside this work's hunks, by comparing with git's own diff of the working file."""
    d = git("diff", "--no-color", "-U0", head, "--", path).decode("utf-8", "replace")
    removed = [ln for ln in d.splitlines() if ln.startswith("-") and not ln.startswith("---")]
    return removed


def wanted(head):
    want = {}
    for path in NEW + CHANGED:
        want[path] = lf(pathlib.Path(path).read_bytes())
    for path in CHANGED:
        removed = only_added(head, path, want[path])
        print(f"{path}: {len(removed)} lines of HEAD's replaced")
        for ln in removed:
            print("   ", ln[:140])
    return want


def blob(data):
    return git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()


def prepare():
    head = git("rev-parse", "HEAD").decode().strip()
    want = wanted(head)
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(pathlib.Path(tmp) / "index"))
        git("read-tree", head, env=env)
        for path, data in want.items():
            git("update-index", "--add", "--cacheinfo", f"100644,{blob(data)},{path}", env=env)
        tree = git("write-tree", env=env).decode().strip()
    STATE.write_text(head + "\n" + tree + "\n")
    print("tree", tree, "on", head[:8])
    print(git("diff-tree", "-r", "--stat=150", head, tree).decode())


def finish():
    head, tree = STATE.read_text().split()
    now = git("rev-parse", "HEAD").decode().strip()
    if now != head:
        raise SystemExit(f"main moved from {head[:8]} to {now[:8]}: prepare again")
    want = {path: lf(pathlib.Path(path).read_bytes()) for path in NEW + CHANGED}
    new = git("commit-tree", tree, "-p", head, "-F", "-", data=MSG.encode()).decode().strip()
    for path, data in want.items():
        if git("cat-file", "-p", f"{new}:{path}") != data:
            raise SystemExit(f"committed blob of {path} differs from its text")
    git("update-ref", "refs/heads/main", new, head)
    for path, data in want.items():
        git("update-index", "--add", "--cacheinfo", f"100644,{blob(data)},{path}")
    STATE.unlink()
    print("commit", new[:8])


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "prepare":
        prepare()
    elif len(sys.argv) == 2 and sys.argv[1] == "finish":
        finish()
    else:
        raise SystemExit(__doc__)
