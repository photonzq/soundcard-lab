"""Commits plan Section 101's work (the review of the cross-spectrum) on main in two commits, code and notes, through a
private index, so that the shared index and the other sessions' changes in the working tree stay as they are: each
blob from the working file through git's own conversion (hash-object --path), checked against an ordinary read of the
file (line ends converted) and for NUL bytes; the index is HEAD's plus these paths; main moves only from the HEAD read
at the start; the shared index then takes the new blobs for these paths alone. The identity is the repository's own
(git config). The plan and the archive's index, which other sessions also extend, are built instead from HEAD's text
by this work's own scripts (plan_101.py; readme_cross_review.py), the part they add checked to stand word for word in
the working file. The same method as cal_files/commit_cal_files.py.

Usage: python commit_cross_review.py <repository root> <private index path>
"""
import os
import subprocess
import sys

ROOT, PRIVATE = sys.argv[1], sys.argv[2]

CODE = [
    "engine/src/spectrum.h",
    "engine/src/spectrum.cpp",
    "engine/src/results_layout.h",
    "engine/diagnostics/spectrum_extras_checks.cpp",
    "engine/diagnostics/core_checks.cpp",
    "frontend/web/app.js",
    "frontend/web/index.html",
    "frontend/checks/page_logic_check.js",
]
A = "notes/framework/scripts_archive/cross_review/"
F = "notes/framework/figures/framework_xreview_"
NOTES = [
    "notes/framework/framework_plan.md",
    "notes/framework/interfaces.md",
    ".gitignore",
    "notes/framework/scripts_archive/README.md",
    "notes/framework/scripts_archive/fig_cross_review.py",
] + [F + n + ".png" for n in (
    "norm_rows", "norm_energy", "meq", "count_indep", "count_overlap", "phat", "phat_keep", "phat_plain", "phat_hann",
    "phat_hint")] + [A + n for n in (
    "overlap_numbers.py", "phat_numbers.py", "edit_spectrum_review.py", "edit_spectrum_corr_hann.py",
    "edit_extras_checks.py", "edit_extras_checks_hann.py", "edit_core_checks.py", "fix_long_lines.py",
    "edit_page_texts.py", "edit_bubble_corr_hann.py", "edit_interfaces_layout.py", "xspec_build.cmd",
    "cross_line_shots.py", "section_101.md", "reflow_section.py", "plan_101.py", "commit_cross_review.py",
    "readme_cross_review.py")]

MSG_CODE = ("Cross-spectrum after a review (plan Section 101): the plain correlation normalised by the two channels' "
            "frame energies averaged with the products' own weights, so that one signal on both channels reads 1 at "
            "lag 0 under Peak hold, the vector average and an odd FFT length too; the equivalent count counts "
            "overlapping frames by the square of the window's overlap correlation (100 frames of HFT144D at 96.875 % "
            "are worth 17.7 independent ones, not 100); the two correlation forms take frames of their own with Hann "
            "whatever the spectrum's window, and the phase transform is no longer divided by the window's "
            "correlation (the user's case C); the page's line and information say what the average is worth; "
            "spectrum_extras_checks 65 (34 new), core_checks' count 18.05, page checks")
MSG_NOTES = ("Plan Section 101: a review of the cross-spectrum set against the code and the user's choice - the "
             "correlation's normalisation (Eq. 400), the count with overlapping frames (Eqs. 401 to 404, Tables 239 "
             "and 240), the phase transform with and without the division by the window's correlation (Eq. 405, "
             "Tables 241 and 242, cases A to D, case C chosen and built), the settings and the real part's phase "
             "(Eq. 406), Figures 277 to 286; interfaces.md Sections 11.2 and 30.1; archive rows for cross_review/ "
             "and fig_cross_review.py; the numbers' JSON git-ignored")


def git(*args, env=None, data=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=ROOT, env=env, input=data, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


# Paths whose blob comes from HEAD's text and this work's scripts, not from the working file.
FROM_HEAD = {
    "notes/framework/framework_plan.md": ["plan_101.py"],
    "notes/framework/scripts_archive/README.md": ["readme_cross_review.py"],
}


def built_from_head(path, old):
    """HEAD's text of path with this work's scripts run on it, in a copy beside the private index; refused unless the
    part they add stands word for word in the working file."""
    head = git("show", f"{old}:{path}")
    copy = os.path.join(os.path.dirname(os.path.abspath(PRIVATE)), "head_" + os.path.basename(path))
    open(copy, "wb").write(head)
    for script in FROM_HEAD[path]:
        subprocess.run([sys.executable, os.path.join(ROOT, A, script), copy], check=True)
    mine = open(copy, encoding="utf-8").read().replace("\r\n", "\n")
    base = head.decode("utf-8").replace("\r\n", "\n").rstrip("\n")
    if not mine.startswith(base):
        sys.exit(f"{path}: the scripts changed HEAD's text, not only added to it")
    added = mine[len(base):].strip("\n")
    work = open(os.path.join(ROOT, path), encoding="utf-8", newline="").read().replace("\r\n", "\n")
    if added not in work:
        sys.exit(f"{path}: the part added is not in the working file as it stands")
    print(f"{path}: {len(added)} characters added to HEAD's text, the same in the working file")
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
    commit = old
    for paths, msg in ((CODE, MSG_CODE), (NOTES, MSG_NOTES)):
        for p in paths:
            blobs[p] = blob_of(p, env, old)
            git("update-index", "--add", "--cacheinfo", f"100644,{blobs[p]},{p}", env=env)
        tree = git("write-tree", env=env).decode().strip()
        commit = git("commit-tree", tree, "-p", commit, "-m", msg, env=env).decode().strip()
        print(f"commit {commit[:8]}: {len(paths)} paths")
    git("update-ref", "refs/heads/main", commit, old)
    for p, b in blobs.items():
        git("update-index", "--add", "--cacheinfo", f"100644,{b},{p}")
    print(f"main {old[:8]} -> {commit[:8]}")


if __name__ == "__main__":
    main()
