"""Commits plan Section 154's work (the tones' knob steps and what phase-continuous steps would take) on main in one
commit through a private index, so that the shared index and the other sessions' changes in the working tree stay as
they are. The plan, the archive's index and .gitignore, which other sessions also edit, are built from HEAD's text by
this work's own scripts (plan_154.py, readme_tone_continuity.py, gitignore_tone_continuity.py); each must differ from
HEAD's text by inserted lines only, and every inserted block must stand word for word in the working file. Every other
path's blob comes from the working file through git's own conversion (hash-object --path), checked against an ordinary
read of the file (line ends converted) and for NUL bytes. Main moves only from the HEAD read at the start; the shared
index then takes the new blobs for these paths alone. The identity is the repository's own (git config). The same
method as cross_review/commit_cross_review.py.

Usage: python commit_tone_continuity.py <repository root> <private index path>
"""
import difflib
import os
import subprocess
import sys

ROOT, PRIVATE = sys.argv[1], sys.argv[2]

A = "notes/framework/scripts_archive/tone_continuity/"
F = "notes/framework/figures/framework_tonecont_"
PATHS = [
    "notes/framework/framework_plan.md",
    "notes/framework/scripts_archive/README.md",
    ".gitignore",
    "notes/framework/scripts_archive/fig_tone_continuity.py",
] + [F + n + ".png" for n in ("now", "knob", "dips", "free", "shown", "glide", "wait", "lockin")] + [A + n for n in (
    "tone_step_numbers.py", "section_154.md", "renumber_figures.py", "plan_154.py", "gitignore_tone_continuity.py",
    "commit_tone_continuity.py", "readme_tone_continuity.py")]

MSG = ("Plan Section 154: the tones' knob steps cross-fade into the tone's phase from frame 0 (interfaces.md, "
       "Section 8.6), so the level dips by chance at every step, 3.0 dB at the median and 20 dB or more at one step "
       "in sixteen (Eqs. 539 to 541, Table 361); the engine's phase-continuous retune exists, the lock-in's "
       "controller uses it, and everything that follows a tone copes with it (Eq. 542, Table 362). The designs as "
       "cases for the user: B, continuous steps with the phase field free until set again; B2, recommended, the field "
       "showing the tone's new phase from frame 0; C, a glide back to the set phase (Eq. 543, Table 363); D, a wait "
       "for the two grids to agree (Eq. 544, Table 364); and the add-on E, a lock-in referenced to the tone that runs "
       "on; what each takes (Table 365) and five questions; Figures 446 to 453. No code changed")


def git(*args, env=None, data=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=ROOT, env=env, input=data, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


# Paths whose blob comes from HEAD's text and this work's scripts, not from the working file.
FROM_HEAD = {
    "notes/framework/framework_plan.md": ["plan_154.py"],
    "notes/framework/scripts_archive/README.md": ["readme_tone_continuity.py"],
    ".gitignore": ["gitignore_tone_continuity.py"],
}


def built_from_head(path, old):
    """HEAD's text of path with this work's scripts run on it, in a copy beside the private index; refused unless the
    scripts only inserted lines and every inserted block stands word for word in the working file."""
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
        if op != "insert":
            sys.exit(f"{path}: the scripts changed HEAD's text ({op} at line {i1 + 1}), not only added to it")
        block = "\n".join(mine[j1:j2])
        if block.strip() and block not in work:
            sys.exit(f"{path}: an inserted block (line {j1 + 1}) is not in the working file as it stands")
        added += j2 - j1
    print(f"{path}: {added} lines inserted into HEAD's text, each block also in the working file")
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
