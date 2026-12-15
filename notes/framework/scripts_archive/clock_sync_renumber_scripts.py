"""Second pass of the renumbering for plan Sections 44.3 and 44.4 (clock_sync_renumber.py): the figure scripts that the
first pass did not reach, with the same shifts and the same rules. They are the fig_*.py scripts in the archive's
subfolders and lockin_gain_stability.py, which draws Figures 148 to 150 under another name. The drafts of plan sections
kept in the subfolders (section*.md) and the scripts that made earlier edits record the text as it was written, and
are left as they are.

Usage: python clock_sync_renumber_scripts.py <repository root> [--apply]
Without --apply it writes nothing and prints every change; with --apply it rewrites the files and prints the same list.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import clock_sync_renumber as first  # noqa: E402  (the shifts, the pattern and process())


def files(root):
    archive = root / "notes/framework/scripts_archive"
    out = sorted(p for p in archive.rglob("fig_*.py") if p.parent != archive)
    out.append(archive / "lockin_gain_stability.py")
    return [p for p in out if p.is_file()]


def main():
    root = Path(sys.argv[1]).resolve()
    apply = "--apply" in sys.argv
    report = []
    for p in files(root):
        first.process(root, p, apply, report)
    for rel, n, what, old, new in report:
        print(f"{rel}:{n}: {what}: {old!r} -> {new!r}")
    counts = {}
    for _, _, what, _, _ in report:
        counts[what] = counts.get(what, 0) + 1
    print("summary:", counts, "(applied)" if apply else "(dry run)")


if __name__ == "__main__":
    main()
