"""Commits plan Section 155's work (the scope's trace between and around its samples, and the Meters page's true peaks)
on main in one commit through a private index, so that the shared index and the other sessions' changes in the working
tree stay as they are. The plan, the archive's index and .gitignore, which other sessions also edit, are built from
HEAD's text by this work's own scripts (plan_155.py, readme_scope_interp.py, gitignore_scope_interp.py); each must
differ from HEAD's text by inserted lines only, and every inserted block must stand word for word in the working file.
Every other path's blob comes from the working file through git's own conversion (hash-object --path), checked against
an ordinary read of the file (line ends converted) and for NUL bytes. Main moves only from the HEAD read at the start;
the shared index then takes the new blobs for these paths alone. The identity is the repository's own (git config).
The same method as tone_continuity/commit_tone_continuity.py.

Usage: python commit_scope_interp.py <repository root> <private index path>
"""
import difflib
import os
import subprocess
import sys

ROOT, PRIVATE = sys.argv[1], sys.argv[2]

A = "notes/framework/scripts_archive/scope_interp/"
F = "notes/framework/figures/"
PATHS = [
    "notes/framework/framework_plan.md",
    "notes/framework/scripts_archive/README.md",
    ".gitignore",
    "notes/framework/scripts_archive/fig_scope_interp.py",
] + [F + "framework_scopeint_" + n + ".png" for n in ("now", "short", "moire", "underread", "page", "trace", "summary",
                                                      "ets")] + [
    F + "framework_meterpeak_" + n + ".png" for n in ("now", "parabola", "oversample", "range", "candidates")] + [
    A + n for n in ("scope_interp_numbers.py", "meter_peak_numbers.py", "section_155.md", "edit_section_155.py",
                    "split_equations_155.py", "edit_section_155b.py", "plan_155.py", "gitignore_scope_interp.py",
                    "commit_scope_interp.py", "readme_scope_interp.py")]

MSG = ("Plan Section 155: the scope's trace between and around its samples, and the Meters page's true peaks, as cases "
       "for the user. At short spans the page joins sparse samples by straight lines, which a 32-tap Kaiser-windowed "
       "sinc reads between them to within 0.019 dB up to 0.40 fs (Eq. 545, Table 368, Figure 455); at long spans the "
       "raw column extremes miss peaks between samples and beat into a moire, down to -6.02 dB near fs/3 at any column "
       "width (Eqs. 546 and 547, Table 366, Figure 456). ITU-R BS.1770-4's peak-meter appendix, added as [A21], gives "
       "the bound for points 1/L frame apart (Eq. 548); a parabola through the largest point cuts the miss at four "
       "points a frame from 0.554 to 0.049 dB at 0.45 fs (Eqs. 549 and 550, Table 367, Figure 457). The filters' "
       "costs (Table 368, Eq. 551 for two half-band steps) and the costs per trace and per second (Eqs. 552 and 553, "
       "Table 369); the scope's cases A to E (Table 370, Figures 454 and 458 to 461; equivalent-time sampling "
       "rejected); the Meters page's cases P-a to P-d, simulated with the filters themselves (Table 371, Figures 462 "
       "to 466), BS.1770-4's printed FIR reading -0.51 to +0.22 dB up to 0.40 fs and -3.06 dB at 0.45 fs, four points "
       "a frame and a parabola in two half-band steps -0.085 to +0.033 dB for 48 multiply-adds a frame (Table 372); "
       "the gear on the Meters page; nine questions. No code changed")


def git(*args, env=None, data=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=ROOT, env=env, input=data, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


# Paths whose blob comes from HEAD's text and this work's scripts, not from the working file.
FROM_HEAD = {
    "notes/framework/framework_plan.md": ["plan_155.py"],
    "notes/framework/scripts_archive/README.md": ["readme_scope_interp.py"],
    ".gitignore": ["gitignore_scope_interp.py"],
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
