"""Sends HEAD with the working copies of the named paths only to the Linux test computer, so that another session's
uncommitted work in the same worktree stays out of the build (framework_plan.md, Section 159.27). The tree goes
through a temporary index (the worktree's own index stays untouched): HEAD, then the named paths as they are in the
worktree; git archive exports the build's paths (build_android.sh, engine, gateway, android, frontend, and for the
licences that build_apk.sh copies into the pages, packaging, licenses and LICENSE) with LF line
endings, which are unpacked into ~/scm-work/android-port/<folder>.new and copied over the folder by checksum, as
sync_tree_linux.sh does.

Usage: python send_own_paths_linux.py <user@host> <folder> <own path> [...]   (run from the worktree's root)
"""
import os
import subprocess
import sys
import tempfile

host, folder, own = sys.argv[1], sys.argv[2], sys.argv[3:]
if not own:
    sys.exit("name at least one path of one's own: nothing sent")
PATHS = ["build_android.sh", "engine", "gateway", "android", "frontend", "packaging", "licenses", "LICENSE"]


def git(*args, env=None):
    return subprocess.run(["git", *args], capture_output=True, check=True, env=env).stdout


fd, idx = tempfile.mkstemp()
os.close(fd)
try:
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    git("read-tree", "HEAD", env=env)
    git("add", "-A", "--", *own, env=env)
    tree = git("write-tree", env=env).decode().strip()
    changed = git("diff-tree", "-r", "--name-only", "HEAD", tree).decode().split()
finally:
    os.remove(idx)
print("tree", tree, "=", "HEAD plus", len(changed), "file(s):", " ".join(changed))

archive = subprocess.Popen(["git", "-c", "core.autocrlf=false", "-c", "core.eol=lf", "archive", "--format=tar", tree,
                            *PATHS], stdout=subprocess.PIPE)
remote = (f"set -e; w=$HOME/scm-work/android-port/{folder}; rm -rf \"$w.new\"; mkdir -p \"$w.new\" \"$w\"; "
          f"tar xf - -C \"$w.new\" 2>/dev/null; rsync -rc --delete \"$w.new/\" \"$w/\"; rm -rf \"$w.new\"; "
          f"echo \"synced into $w\"")
ssh = subprocess.run(["ssh", "-o", "BatchMode=yes", host, remote], stdin=archive.stdout)
archive.stdout.close()
sys.exit(archive.wait() or ssh.returncode)
