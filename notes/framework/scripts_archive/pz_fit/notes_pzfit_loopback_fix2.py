"""Table 285 rebuilt after notes_pzfit_loopback.py, whose first parse of the record counted one fit in every row (the
record's list of fits made holds commas); and the sentence on the second starts made general: every climb of Table 285
ends good, so none runs a second start under way (b). Keeps section111.md equal to the plan's Section 111 and adds
this row.

Run:  python notes_pzfit_loopback_fix2.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from notes_pzfit_loopback import edit_block, table285  # noqa: E402

HERE = Path(__file__).resolve().parent
FW = HERE.parents[1]
PLAN = FW / "framework_plan.md"
SECTION = HERE / "section111.md"
README = FW / "scripts_archive" / "README.md"
OLD = ("Its fits and outcome are those of (a), as are every other setting's in Table 285: E's, B's and C's climbs end "
       "good and so run no second start, and the rows of Fixed Order run it as before.")
NEW = ("Its fits and outcome are those of (a), as are every other setting's in Table 285: every climb there ends good "
       "and so runs no second start, and the rows of Fixed Order run it as before.")
ROW = ("| `pz_fit/notes_pzfit_loopback_fix2.py` | Table 285 rebuilt with the fits made counted in full (the first parse "
       "counted one per row), and the second starts' sentence made general; keeps section111.md equal to the plan's "
       "Section 111. | Historical |")


def main():
    t285, fits = table285()
    counts = [f["made"].count("(") for f in fits.values()]
    assert counts[0] == 6 and max(counts) == 22, counts
    text = PLAN.read_bytes().decode("utf-8")
    blocks = text.split("\n\n")
    hits = [i for i, b in enumerate(blocks) if b.startswith("| Response and setting | Outcome | Fits |")]
    assert len(hits) == 1
    blocks[hits[0]] = t285
    edit_block(blocks, "Then the user chose (b), since a fit of twenty poles", [(OLD, NEW)])
    text = "\n\n".join(blocks)
    PLAN.write_bytes(text.encode("utf-8"))
    sec = text[text.index("## 111. A curve fit"):]
    SECTION.write_bytes(sec.replace("\n", "\r\n").encode("utf-8"))
    rd = README.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in rd else "\n"
    lines = rd.split(nl)
    at = [i for i, ln in enumerate(lines) if ln.startswith("| `pz_fit/notes_pzfit_loopback_fix.py` |")]
    assert len(at) == 1 and not any(ln.startswith(ROW[:40]) for ln in lines)
    lines.insert(at[0] + 1, ROW)
    README.write_bytes(nl.join(lines).encode("utf-8"))
    print("fits made per row:", counts)


if __name__ == "__main__":
    main()
