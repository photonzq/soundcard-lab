"""Sends the tree of the port's step 4 (the app, framework_plan.md, Section 159.23) to the Linux test computer for its
build, without another session's uncommitted work in the same worktree: HEAD, plus the app's own files (android/), the
gateway's main.cpp (whose only change is the app's stop), and the engine's engine_main.cpp as HEAD has it plus only the
block of the app's stop, taken from the working file. The tree goes through a temporary index (the worktree's own index
stays untouched), git archive exports it with LF line endings, and it is unpacked into ~/scm-work/android-port/<folder>
and copied over the folder by checksum, as sync_tree_linux.sh does.

Usage: python send_app_tree_linux.py <user@host> <folder> (run from the worktree's root)
"""
import os
import subprocess
import sys
import tempfile

host, folder = sys.argv[1], sys.argv[2]
PATHS = ["build_android.sh", "engine", "gateway", "android", "frontend"]
ENGINE_MAIN = "engine/apps/engine_main.cpp"
BLOCK_START = "#if defined(SCM_PROGRAM_LIBRARY)\n// The app's Stop"
ANCHOR = "// The program. Android's app loads the engine as a shared library"


def git(*args, env=None, data=None):
    return subprocess.run(["git", *args], input=data, capture_output=True, check=True, env=env).stdout


working = open(ENGINE_MAIN, "rb").read().decode("utf-8").replace("\r\n", "\n")
head = git("show", f"HEAD:{ENGINE_MAIN}").decode("utf-8")
block = working[working.index(BLOCK_START):working.index(ANCHOR)]
assert head.count(ANCHOR) == 1 and BLOCK_START not in head, "HEAD's engine_main.cpp is not as expected"
engine_main = head.replace(ANCHOR, block + ANCHOR)

fd, idx = tempfile.mkstemp()
os.close(fd)
try:
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    git("read-tree", "HEAD", env=env)
    git("add", "-A", "--", "android", "gateway/src/main.cpp", env=env)
    blob = git("hash-object", "-w", "--stdin", f"--path={ENGINE_MAIN}", data=engine_main.encode("utf-8")).decode().strip()
    git("update-index", "--cacheinfo", f"100644,{blob},{ENGINE_MAIN}", env=env)
    tree = git("write-tree", env=env).decode().strip()
finally:
    os.remove(idx)
print("tree", tree)

archive = subprocess.Popen(["git", "-c", "core.autocrlf=false", "-c", "core.eol=lf", "archive", "--format=tar", tree,
                            *PATHS], stdout=subprocess.PIPE)
remote = (f"set -e; w=$HOME/scm-work/android-port/{folder}; rm -rf \"$w.new\"; mkdir -p \"$w.new\" \"$w\"; "
          f"tar xf - -C \"$w.new\" 2>/dev/null; rsync -rc --delete \"$w.new/\" \"$w/\"; rm -rf \"$w.new\"; "
          f"echo \"synced into $w\"")
ssh = subprocess.run(["ssh", "-o", "BatchMode=yes", host, remote], stdin=archive.stdout)
archive.stdout.close()
sys.exit(archive.wait() or ssh.returncode)
