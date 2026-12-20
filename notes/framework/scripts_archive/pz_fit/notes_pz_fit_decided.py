"""Plan Section 111.14, the curve fit as decided (from section111_14.md), placed after Section 111.13 at the end of
Section 111 with Table 284; Table 29's row and hp_dsa_comparison.md's two curve-fit rows pointed at the decided design;
the README's rows. Refuses unless the plan's highest section, equation, table and figure are 111, 464, 283 and 355.
Keeps section111.md equal to the plan's Section 111, its prose refilled to 120 characters as the rest. Files keep their
own line endings.

Run once:  python notes_pz_fit_decided.py      (with --dry-run: every change made in memory, nothing written)
"""
import re
import sys
from pathlib import Path

import rewrap_section111

HERE = Path(__file__).resolve().parent
NOTES = HERE.parent.parent
PLAN = NOTES / "framework_plan.md"
COMPARE = NOTES / "hp_dsa_comparison.md"
README = HERE.parent / "README.md"
SECTION = HERE / "section111.md"
DECIDED = HERE / "section111_14.md"
DRY = "--dry-run" in sys.argv

README_ROWS = (
    "| `pz_fit/section111_14.md` | The text of Section 111.14, the curve fit as decided, as placed. | Historical |\n"
    "| `pz_fit/notes_pz_fit_decided.py` | Places Section 111.14 with Table 284, points Table 29's row and the comparison "
    "note's curve-fit rows at it, these rows; keeps section111.md equal to the plan's Section 111. | Historical |\n"
    "| `pz_fit/commit_decided.py` | The commit of Section 111.14 through a temporary index, the shared files as the "
    "committed versions with these changes alone. | Historical |\n"
)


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


def main():
    plan, plan_crlf = read(PLAN)
    got = highest(plan)
    if got != (111, 464, 283, 355):
        sys.exit(f"the plan's highest section, equation, table and figure are {got}, not (111, 464, 283, 355)")
    if "### 111.14" in plan:
        sys.exit("Section 111.14 is already in the plan")
    start = plan.index("## 111. A curve fit of poles and zeros")
    if re.search(r"^## \d+\. ", plan[start + 10:], re.M):
        sys.exit("Section 111 is no longer the plan's last section")
    sec = plan[start:]
    decided = DECIDED.read_text(encoding="utf-8").strip("\n")
    sec = sec.rstrip("\n") + "\n\n" + decided + "\n"
    sec = rewrap_section111.rewrap_text(sec)
    if not sec.endswith("\n"):
        sec += "\n"
    if len(re.findall(r"^\*Table 284\.", sec, re.M)) != 1:
        sys.exit("Table 284's caption not found once")
    rows = re.findall(r"^\| D\d+\. .*\|$", sec[sec.index("*Table 284."):], re.M)
    if len(rows) != 13:
        sys.exit(f"Table 284 has {len(rows)} decision rows, not 13")
    plan = plan[:start] + sec
    plan = replace_once(plan, "the fit of a model to a measured response planned in Section 111 |",
                        "the fit of a model to a measured response planned and decided in Section 111 (111.14) |",
                        "Table 29's row")
    write(PLAN, plan, plan_crlf)
    print("framework_plan.md: Section 111.14 with Table 284, Table 29's row")
    if not DRY:
        SECTION.write_text(sec, encoding="utf-8")
        print("section111.md: Section 111 as it now stands")

    cmp_text, cmp_crlf = read(COMPARE)
    cmp_text = replace_once(cmp_text, "style is planned (framework_plan.md, Section 111) |",
                            "style is planned and decided: in the gateway, s only, 20 poles and 20 zeros "
                            "(framework_plan.md, Section 111.14) |", "the comparison row of the 3562A's curve fit")
    cmp_text = replace_once(cmp_text, "the fit is planned (framework_plan.md, Section 111) |",
                            "the fit is planned and decided (framework_plan.md, Section 111.14) |",
                            "the comparison row of the SR785's curve fit")
    write(COMPARE, cmp_text, cmp_crlf)
    print("hp_dsa_comparison.md: the curve-fit rows")

    rd, rd_crlf = read(README)
    anchor = "| `pz_fit/commit_round1.py` |"
    i = rd.index(anchor)
    j = rd.index("\n", i) + 1
    rd = rd[:j] + README_ROWS + rd[j:]
    write(README, rd, rd_crlf)
    print("README.md: the rows of this step")


if __name__ == "__main__":
    main()
