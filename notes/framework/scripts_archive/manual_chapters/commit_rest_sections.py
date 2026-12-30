"""The manual's REST sections of Chapters 5, 8 and 9 (`sec:main-page-rest`, `sec:lockin-page-rest`,
`sec:fra-page-rest`), the SI prefixes in the three chapters' text, Chapter 5's corrected reason for a source with no
output, the source map's rows and findings, and the scripts that made them, committed as
../si_prefix/commit_si_prefix.py commits: the shared files as HEAD's blobs plus this work's changed lines, reviewed
first and found again at the commit. Run from the repository's root:

    python commit_rest_sections.py review <manifest.json>
    python commit_rest_sections.py commit <manifest.json> <commit message file>
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "si_prefix"))
import commit_si_prefix as c  # noqa: E402

c.SHARED[:] = [
    "notes/manual/ch05_main_page.md", "notes/manual/ch08_lockin_page.md", "notes/manual/ch09_fra_page.md",
    "notes/manual/source_map.md", "notes/framework/scripts_archive/README.md",
]
c.OWN[:] = ["notes/framework/scripts_archive/manual_chapters/" + n for n in (
    "insert_rest_sections.py", "source_map_rest.py", "review_fixes_rest.py", "reflow_rest_sections.py",
    "commit_rest_sections.py")]
c.BINARY.clear()

if __name__ == "__main__":
    c.main()
