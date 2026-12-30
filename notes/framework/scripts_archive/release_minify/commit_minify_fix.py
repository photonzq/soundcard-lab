"""The fix of packaging/minify_web.cmake's script mode (plan Section 43.6), committed through a private index: the
cache folder's variable renamed from CACHE, which set() read as its own keyword when no -DCACHE was given, to
ESBUILD_CACHE, in the script and in android/build_apk.sh, and one message's line wrapped. Each file's working text as
LF; each changed file's diff from HEAD is printed first, so that only this fix's lines go with it. Every committed blob
is checked and the shared index given the new blobs for these paths alone. The identity is the repository's own.

  prepare     writes the tree on HEAD and prints it with the diff's files
  finish      commits it on the HEAD it was built from and moves main only from that HEAD

Run from the repository root.
"""
import os
import pathlib
import subprocess
import sys
import tempfile

PATHS = ["packaging/minify_web.cmake", "android/build_apk.sh",
         "notes/framework/scripts_archive/release_minify/commit_minify_fix.py"]
STATE = pathlib.Path(".git") / "minify_fix_head"
MSG = ("minify_web.cmake run as a script (cmake -P) without -DCACHE failed: set(CACHE ...) was read as set()'s own "
       "keyword, so the default cache, ~/soundcard-deps/esbuild, was never set. The variable is now ESBUILD_CACHE, "
       "in the script and in android/build_apk.sh; the packages' builds, which pass the cache to CMake as "
       "SCM_ESBUILD_CACHE, were not touched. Tested in script mode with the default cache on Windows and on Linux: "
       "52 scripts minified, 2409 KiB (2381 KiB with LF line ends) to 1160 KiB (plan Section 43.6)\n")


def git(*args, data=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], input=data, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args[:3])} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout


def lf(b):
    if b"\0" in b:
        raise SystemExit("a NUL byte: the file was read stale")
    return b.replace(b"\r\n", b"\n")


def blob(data):
    return git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()


def prepare():
    head = git("rev-parse", "HEAD").decode().strip()
    want = {p: lf(pathlib.Path(p).read_bytes()) for p in PATHS}
    for p in PATHS[:2]:
        print(git("diff", "--no-color", "-U0", head, "--", p).decode("utf-8", "replace"))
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
    want = {p: lf(pathlib.Path(p).read_bytes()) for p in PATHS}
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
