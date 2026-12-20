"""Places plan Section 111.15, the curve fit as built (section111_15.md), at the end of Section 111, with Table 285's
rows made from the data: the outcome, fits, roots kept, cancellations and chi2/nu of each fit from the reference
(gateway/checks/data/pzfit_reference.json), the response difference and the gateway's time from the release check's
record (research_records/pz_fit/pzfit_check_release_windows.txt). Also adds reference [MP14] (EISPACK), points Table
29's row and hp_dsa_comparison.md's curve-fit rows at the section, adds these scripts' rows to the archive's README,
and keeps section111.md equal to the plan's Section 111, its prose refilled to 120 characters as the rest. Refuses
unless the plan's highest section, equation, table and figure are 111, 464, 284 and 355. Files keep their line
endings.

Run:  python notes_pzfit_built.py --linux "TEXT" [--dry-run]
      (TEXT ends the sentence on the checks' runs: the Linux test computer's results, ending with a full stop)
"""
import json
import math
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rewrap_section111  # noqa: E402

NOTES = HERE.parents[1]
REPO = HERE.parents[3]
PLAN = NOTES / "framework_plan.md"
COMPARE = NOTES / "hp_dsa_comparison.md"
README = HERE.parent / "README.md"
SECTION = HERE / "section111.md"
BUILT = HERE / "section111_15.md"
REFERENCE = REPO / "gateway" / "checks" / "data" / "pzfit_reference.json"
RECORD = NOTES / "research_records" / "pz_fit" / "pzfit_check_release_windows.txt"
DRY = "--dry-run" in sys.argv

MP14 = ("- [MP14] EISPACK, netlib (https://www.netlib.org/eispack/): `balanc.f` (dated August 1983), a translation of\n"
        "  B. N. Parlett and C. Reinsch's ALGOL procedure balance, Numerische Mathematik 13, 293-304 (1969), and the\n"
        "  Handbook for Automatic Computation, Vol. II, Linear Algebra, 315-326 (1971); `elmhes.f` (August 1983),\n"
        "  R. S. Martin and J. H. Wilkinson's elmhes, Numerische Mathematik 12, 349-368 (1968), Handbook 339-358;\n"
        "  `hqr.f` (September 1989, its loops' indices restored), R. S. Martin, G. Peters and J. H. Wilkinson's hqr,\n"
        "  Numerische Mathematik 14, 219-231 (1970), Handbook 359-371. In the public domain; read 20 December 2026.\n")

README_ROWS = (
    "| `pz_fit/section111_15.md` | The text of Section 111.15, the curve fit as built, as placed (Table 285's rows filled "
    "in by `notes_pzfit_built.py`). | Historical |\n"
    "| `pz_fit/fig_pzfit_built.py` | Plan Figures 356 and 357: response E's climb, the evaluations of each fit's "
    "refinements from the reweighted fit and from the largest peak (from `pzfit_nfev_census.json`), and the FRA page's "
    "curve-fit dialog cropped from `pzfit_dialog_render.py`'s end-to-end screenshot; the PDF of 356 to the ignored "
    "`research_records/pz_fit/local/`. | Plan |\n"
    "| `pz_fit/notes_pzfit_built.py` | Places Section 111.15 with Table 285's rows from the reference and the release "
    "check's record, reference [MP14], Table 29's row, the comparison note's curve-fit rows and these rows; keeps "
    "section111.md equal to the plan's Section 111. | Historical |\n")

NAMES = {"A, delay entered": "A"}  # the caption says the delay is entered on A unless the row says otherwise
WHY = {"good": "Good", "fixed": "Fixed Order", "bounds": "Closest within the bounds", "points": "Closest, points out"}


def read(path):
    raw = path.read_bytes()
    return raw.decode("utf-8").replace("\r\n", "\n"), b"\r\n" in raw


def write(path, text, crlf):
    if DRY:
        print(f"   (dry run) {path.name}: not written")
        return
    path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))


def replace_once(text, old, new, what):
    n = text.count(old)
    if n != 1:
        sys.exit(f"{what}: found {n} times, expected once")
    return text.replace(old, new)


def highest(text):
    secs = [int(x) for x in re.findall(r"^## (\d+)\.", text, re.M)]
    eqs = [int(x) for x in re.findall(r"\\tag\{(\d+)\}", text)]
    tabs = [int(x) for x in re.findall(r"^\*Table (\d+)\.", text, re.M)]
    figs = [int(x) for x in re.findall(r"^\*Figure (\d+)\.", text, re.M)]
    return max(secs), max(eqs), max(tabs), max(figs)


def sci(v):
    """$a \\times 10^{b}$ with two digits."""
    if v == 0:
        return "0"
    e = int(math.floor(math.log10(abs(v))))
    return rf"${v / 10 ** e:.1f} \times 10^{{{e}}}$"


def table_rows():
    ref = json.loads(REFERENCE.read_text(encoding="utf-8"))
    rec = RECORD.read_text(encoding="utf-8-sig")
    rows = []
    for e in ref["fits"]:
        name, x = e["name"], e["expect"]
        m = re.search(rf"^ok   fit, {re.escape(name)}, the fitted response against Python's, largest difference over "
                      rf"the noise: value (\S+),", rec, re.M)
        t = re.search(rf"^info fit, {re.escape(name)}: (\d+) ms \(Python (\d+) ms\)", rec, re.M)
        if not m or not t:
            sys.exit(f"the record has no response difference or time for {name}")
        diff = sci(float(m.group(1)))
        if not e["snr"]:
            diff += r" of $\lvert H \rvert / 1000$"
        chi = f"{x['chi2_nu']:.4f}" if x.get("chi2_nu") is not None else "–"
        rows.append(f"| {NAMES.get(name, name)} | {WHY.get(x['why'], x['why'])} | {len(x['steps'])} | "
                    f"{x['free_poles']} / {x['free_zeros']} | {x['cancelled']} | {chi} | {diff} | {t.group(1)} ms | "
                    f"{t.group(2)} ms |")
    return "\n".join(rows)


def main():
    if "--linux" not in sys.argv:
        sys.exit("give --linux TEXT")
    linux = sys.argv[sys.argv.index("--linux") + 1]
    plan, plan_crlf = read(PLAN)
    got = highest(plan)
    if got != (111, 464, 284, 355):
        sys.exit(f"the plan's highest section, equation, table and figure are {got}, not (111, 464, 284, 355)")
    if "### 111.15" in plan:
        sys.exit("Section 111.15 is already in the plan")
    start = plan.index("## 111. A curve fit of poles and zeros")
    if re.search(r"^## \d+\. ", plan[start + 10:], re.M):
        sys.exit("Section 111 is no longer the plan's last section")
    built = BUILT.read_text(encoding="utf-8").strip("\n")
    built = replace_once(built, "{TABLE285_ROWS}", table_rows(), "Table 285's rows")
    built = replace_once(built, "{LINUX}", linux, "the Linux sentence")
    sec = plan[start:].rstrip("\n") + "\n\n" + built + "\n"
    sec = rewrap_section111.rewrap_text(sec)
    if not sec.endswith("\n"):
        sec += "\n"
    for what, pat, n in (("Table 285", r"^\*Table 285\.", 1), ("Figure 356", r"^\*Figure 356\.", 1),
                         ("Figure 357", r"^\*Figure 357\.", 1), ("Eq. 465", r"\\tag\{465\}", 1),
                         ("Eq. 466", r"\\tag\{466\}", 1)):
        if len(re.findall(pat, sec, re.M)) != n:
            sys.exit(f"{what} not found once")
    plan = plan[:start] + sec
    mp13_end = "  https://www.ipstconf.org/papers/Proc_IPST2007/07IPST025.pdf\n"
    plan = replace_once(plan, mp13_end, mp13_end + MP14, "the end of [MP13]")
    plan = replace_once(plan, "| Built in part: a filter from its poles and zeros, entered or imported, with its response "
                        "and its map of roots, on the Filters page and in the generator (Sections 32.6 and 64); the fit "
                        "of a model to a measured response planned and decided in Section 111 (111.14) | "
                        "`gateway/src/coeff_import.cpp`, `frontend/web/polezero.js` |",
                        "| Built: a filter from its poles and zeros, entered or imported, with its response and its "
                        "map of roots, on the Filters page and in the generator (Sections 32.6 and 64), and the fit of "
                        "a model to a measured response on the FRA page, with its tables, forms and synthesis (Section "
                        "111.15) | `gateway/src/coeff_import.cpp`, `frontend/web/polezero.js`, "
                        "`gateway/src/pz_fit.cpp`, `frontend/web/fra_fit.js` |", "Table 29's row")
    write(PLAN, plan, plan_crlf)
    print("framework_plan.md: Section 111.15 with Table 285, Figures 356 and 357, Eqs. 465 and 466; [MP14]; "
          "Table 29's row")
    if not DRY:
        SECTION.write_text(sec, encoding="utf-8")
        print("section111.md: Section 111 as it now stands")

    cmp_text, cmp_crlf = read(COMPARE)
    cmp_text = replace_once(cmp_text, "| Missing | The filter editor designs from poles and zeros; a fit of a measured "
                            "response in the 35670A's and the SR785's style is planned and decided: in the gateway, s "
                            "only, 20 poles and 20 zeros (framework_plan.md, Section 111.14) |",
                            "| Partly | The filter editor designs from poles and zeros; the FRA page fits a measured "
                            "response in the 35670A's and the SR785's style, in the gateway, with 20 poles and 20 zeros "
                            "and synthesis in s only (framework_plan.md, Section 111.15) |",
                            "the comparison row of the 3562A's curve fit")
    cmp_text = replace_once(cmp_text, "| Missing | As Table 1: the filter editor synthesises from poles and zeros; the "
                            "fit is planned and decided (framework_plan.md, Section 111.14) |",
                            "| Built | The FRA page's curve fit: Max Order or Fixed Order with 20 poles and 20 zeros, "
                            "the three forms with the frequency scale, synthesis with gain and delay "
                            "(framework_plan.md, Section 111.15) |", "the comparison row of the SR785's curve fit")
    write(COMPARE, cmp_text, cmp_crlf)
    print("hp_dsa_comparison.md: the curve-fit rows")

    readme, readme_crlf = read(README)
    anchor = "| `pz_fit/pzfit_dialog_render.py` |"
    i = readme.index(anchor)
    j = readme.index("\n", i) + 1
    readme = readme[:j] + README_ROWS + readme[j:]
    readme = replace_once(readme, "For each fit of response E's climb, the refinements run, their evaluations, SciPy's "
                          "status and time: the second starts from the peak at the orders below twenty use up their "
                          "100 evaluations. | Check |",
                          "For each fit of response E's climb, the refinements run, their evaluations, SciPy's "
                          "status and time: the second starts from the peak at the orders below twenty use up their "
                          "100 evaluations; writes `research_records/pz_fit/pzfit_nfev_census.json` for Figure 356. "
                          "With `--case C` or `--case A66` the same for C's climb and for A in Fixed Order 6/6, where "
                          "the gateway's and the reference's scores part. | Check |", "the census's row")
    write(README, readme, readme_crlf)
    print("scripts_archive/README.md: the rows")


if __name__ == "__main__":
    main()
