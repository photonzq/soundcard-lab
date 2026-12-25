"""Commits the correction of plan Section 155.5's case E (equivalent-time sampling: where the converter's filter is and
what it leaves) on main in one commit through a private index, as commit_scope_interp.py does. The plan and the
archive's index, which other sessions also edit, are built from HEAD's text by this work's scripts
(edit_case_e_155.py, readme_case_e_155.py); every block they changed or added must stand word for word in the working
file. Every other path's blob comes from the working file through git's own conversion (hash-object --path), checked
against an ordinary read of the file (line ends converted) and for NUL bytes. Main moves only from the HEAD read at the
start; the shared index then takes the new blobs for these paths alone. The identity is the repository's own (git
config).

Usage: python commit_case_e_155.py <repository root> <private index path>
"""
import difflib
import os
import subprocess
import sys

ROOT, PRIVATE = sys.argv[1], sys.argv[2]

A = "notes/framework/scripts_archive/scope_interp/"
PATHS = [
    "notes/framework/framework_plan.md",
    "notes/framework/scripts_archive/README.md",
    "notes/framework/scripts_archive/fig_scope_interp.py",
    "notes/framework/figures/framework_scopeint_ets.png",
] + [A + n for n in ("edit_case_e_155.py", "commit_case_e_155.py", "readme_case_e_155.py")]

MSG = ("Plan Section 155.5, case E made exact, after the user asked where the converter's decimation filter "
       'is and why it leaves equivalent-time sampling nothing to add: the filter is fixed digital hardware '
       "in the delta-sigma converter chip; the Scarlett 2i2's CS5381 samples at 6.144 MHz and keeps one "
       'value in 128, 64 or 32 at 48, 96 or 192 kHz, its filter flat to 0.47, 0.45 or 0.24 fs and 95, 92 or '
       '97 dB down from 0.58, 0.68 or 0.78 fs [S4, pp. 7 and 16]. A fixed sample clock is no obstacle; '
       "below fs/2 one trace already determines the signal, and above it only the filter's transition band "
       'is left, folded and attenuated by an amount the data sheet does not give. The generator trigger, '
       "timed from the tone's phase, could regain it for a tone whose period is not a whole number of "
       "frames; the earlier sentence that the generator's tones repeat the same fraction at every trigger "
       "was too strong. Figure 461 redrawn, its caption and Table 370's row E with it. No code changed")


def git(*args, env=None, data=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=ROOT, env=env, input=data, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


# Paths whose blob comes from HEAD's text and this work's scripts, not from the working file.
FROM_HEAD = {
    "notes/framework/framework_plan.md": ["edit_case_e_155.py"],
    "notes/framework/scripts_archive/README.md": ["readme_case_e_155.py"],
}


def built_from_head(path, old):
    """HEAD's text of path with this work's scripts run on it, in a copy beside the private index; refused unless every
    block that the scripts changed or added stands word for word in the working file."""
    head = git("show", f"{old}:{path}")
    copy = os.path.join(os.path.dirname(os.path.abspath(PRIVATE)), "head_" + os.path.basename(path).lstrip("."))
    open(copy, "wb").write(head)
    for script in FROM_HEAD[path]:
        subprocess.run([sys.executable, os.path.join(ROOT, A, script), copy], check=True)
    mine = open(copy, encoding="utf-8").read().replace("\r\n", "\n").split("\n")
    base = head.decode("utf-8").replace("\r\n", "\n").split("\n")
    work = open(os.path.join(ROOT, path), encoding="utf-8", newline="").read().replace("\r\n", "\n")
    added = 0
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, base, mine, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        if op == "delete":
            sys.exit(f"{path}: the scripts deleted HEAD's lines {i1 + 1} to {i2} without a replacement")
        block = "\n".join(mine[j1:j2])
        if block.strip() and block not in work:
            sys.exit(f"{path}: a changed block (line {j1 + 1}) is not in the working file as it stands")
        added += j2 - j1
    print(f"{path}: {added} lines changed or inserted in HEAD's text, each block also in the working file")
    return copy


def blob_of(path, env, old):
    src = built_from_head(path, old) if path in FROM_HEAD else os.path.join(ROOT, path)
    raw = open(src, "rb").read()
    blob = git("hash-object", "-w", "--path", path, src, env=env).decode().strip()
    stored = git("cat-file", "-p", blob, env=env)
    if stored not in (raw, raw.replace(b"\r\n", b"\n")):
        sys.exit(f"{path}: the blob differs from the file as read ({len(stored)} against {len(raw)} bytes)")
    if not path.endswith(".png") and b"\0" in stored:
        sys.exit(f"{path}: NUL bytes in the blob")
    return blob


def main():
    old = git("rev-parse", "HEAD").decode().strip()
    env = dict(os.environ, GIT_INDEX_FILE=PRIVATE)
    git("read-tree", old, env=env)
    blobs = {}
    for p in PATHS:
        blobs[p] = blob_of(p, env, old)
        git("update-index", "--add", "--cacheinfo", f"100644,{blobs[p]},{p}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    commit = git("commit-tree", tree, "-p", old, "-m", MSG, env=env).decode().strip()
    git("update-ref", "refs/heads/main", commit, old)
    for p, b in blobs.items():
        git("update-index", "--add", "--cacheinfo", f"100644,{b},{p}")
    print(f"main {old[:8]} -> {commit[:8]}: {len(PATHS)} paths")


if __name__ == "__main__":
    main()
