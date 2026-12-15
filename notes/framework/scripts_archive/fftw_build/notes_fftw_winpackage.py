"""framework_plan.md Section 73: the Windows package built and checked (73.6), its item gone from 73.7, and this
script's archive row. Run from the repository's root; it refuses to run twice.
"""
from pathlib import Path

PLAN = Path("notes/framework/framework_plan.md")
README = Path("notes/framework/scripts_archive/README.md")

EDITS = [
("""no path of the dependency folder (searched for in them; the static libraries' member names do name it, but a linker does
not copy those). Table 149 gives their sizes.""",
"""no path of the dependency folder (searched for in them; the static libraries' member names do name it, but a linker does
not copy those). Table 149 gives their sizes. The Windows package (`packaging\\build_package_windows.cmd`, the
`package-windows` preset) built with both libraries and passed `packaging\\package_check_windows.py`, its three new
licence files included (`research_records/fftw_build/windows/package_check_windows.txt`); its archive's name carries
`dirty` because the checkout held another session's uncommitted figure, not a change of the programs' code."""),
("""- The Windows package (`packaging\\build_package_windows.cmd`, the `package-windows` preset) was not built.
""", ""),
]

ROW = """| `fftw_build/notes_fftw_winpackage.py` | Plan Section 73.6: the Windows package built and checked; its item removed from 73.7. | Historical |
"""


def main():
    plan = PLAN.read_text(encoding="utf-8")
    if "passed `packaging\\package_check_windows.py`" in plan:
        raise SystemExit("already done")
    for a, b in EDITS:
        assert plan.count(a) == 1, a[:60]
        plan = plan.replace(a, b)
    PLAN.write_bytes(plan.encode("utf-8"))
    readme = README.read_text(encoding="utf-8")
    anchor = "| `fftw_build/notes_fftw_windows.py` |"
    i = readme.index(anchor)
    j = readme.index("\n", i) + 1
    README.write_bytes((readme[:j] + ROW + readme[j:]).encode("utf-8"))
    print("Section 73 updated and 1 row added")


if __name__ == "__main__":
    main()
