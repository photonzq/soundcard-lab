"""Commits plan Section 168 with its code, texts and scripts on main, from the files' text as Python reads it, not as
git reads it: on this Drive checkout git can read a stale copy of a file (it hashed the scripts index to a blob that
matched neither the file's bytes nor their LF form). Each file is taken with LF line ends, as `* text=auto` stores it,
written as a blob, and set in a private index read from HEAD; the commit is made from that index with HEAD as its
parent, and main moves to it only if main is still at that HEAD. For the two files that other sessions also write (the
plan and the scripts index) it refuses unless the change from HEAD's text is insertions alone. Then it sets the same
blobs in the repository's own index, so that these paths show as unchanged.
Arguments: the repository root, the commit message's file, and the repository's identity as NAME and EMAIL.
"""
import difflib
import os
import subprocess
import sys

root, message_file, name, email = sys.argv[1:5]
PATHS = [
    "gateway/CMakeLists.txt",
    "gateway/civetweb_local/external_mg_cry_internal_impl.inl",
    "gateway/civetweb_local/external_log_access.inl",
    "gateway/src/server.cpp",
    "gateway/src/server.h",
    "gateway/src/files.cpp",
    "gateway/src/record_web.cpp",
    "gateway/checks/files_check.cpp",
    "gateway/README.md",
    "licenses/README.txt",
    "packaging/web_licenses.cmake",
    "notes/framework/framework_plan.md",
    "notes/framework/scripts_archive/README.md",
] + [f"notes/framework/scripts_archive/civetweb_minimal/{n}" for n in (
    "civetweb_guards.py", "edit_download_callers.py", "edit_files_check_ranges.py", "build_gateway_checks.ps1",
    "binary_scan.py", "edit_readmes.py", "section168.md", "append_section_168.py", "readme_civetweb_minimal.py",
    "commit_civetweb_minimal.py")]
SHARED = {"notes/framework/framework_plan.md", "notes/framework/scripts_archive/README.md"}


def git(*args, data=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=root, input=data, capture_output=True, env=env)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout


head = git("rev-parse", "HEAD").decode().strip()
index = os.path.join(root, ".git", "civetweb_minimal_index")
env = dict(os.environ, GIT_INDEX_FILE=index)
git("read-tree", head, env=env)
blobs = {}
for p in PATHS:
    raw = open(os.path.join(root, p), "rb").read()
    if b"\0" in raw:
        sys.exit(f"refused: {p} holds a NUL byte (a stale read?)")
    text = raw.replace(b"\r\n", b"\n")
    if p in SHARED:
        old = git("show", f"{head}:{p}").replace(b"\r\n", b"\n").decode().split("\n")
        new = text.decode().split("\n")
        for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
            if tag not in ("equal", "insert"):
                sys.exit(f"refused: {p} differs from HEAD by more than insertions ({tag} at line {i1 + 1})")
    blob = git("hash-object", "-w", "--no-filters", "--stdin", data=text).decode().strip()
    blobs[p] = blob
    git("update-index", "--add", "--cacheinfo", f"100644,{blob},{p}", env=env)
tree = git("write-tree", env=env).decode().strip()
cenv = dict(os.environ, GIT_AUTHOR_NAME=name, GIT_AUTHOR_EMAIL=email, GIT_COMMITTER_NAME=name,
            GIT_COMMITTER_EMAIL=email)
commit = git("commit-tree", tree, "-p", head, "-F", message_file, env=cenv).decode().strip()
git("update-ref", "-m", "commit: plan Section 168", "refs/heads/main", commit, head)
os.remove(index)
for p, blob in blobs.items():
    git("update-index", "--add", "--cacheinfo", f"100644,{blob},{p}")
print(commit)
