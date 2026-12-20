"""Writes the user's answer on the second starts' cost into plan Section 111.15: way (a), as decided, is kept, since the
order stays in the user's hands (Fixed Order fits exactly the numbers typed; a pole is deleted by hand in a free table,
with Eq. 464's gain correction when it lies far above the band). Changes the paragraph before the three ways and the
closing paragraph "What is left", refills Section 111's prose to 120 characters as the rest, keeps section111.md equal
to the plan's Section 111, and adds this script's row and its commit's to the archive's README. Files keep their line
endings; refuses unless each passage is found once.

Run:  python notes_pzfit_kept.py [--dry-run]
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import rewrap_section111  # noqa: E402

NOTES = HERE.parents[1]
PLAN = NOTES / "framework_plan.md"
README = HERE.parent / "README.md"
SECTION = HERE / "section111.md"
DRY = "--dry-run" in sys.argv

OLD_LEAD = "times as long, some 12 s. Three ways are open, and the build keeps the first, as Section 111.14 decided:"
NEW_LEAD = "times as long, some 12 s. Three ways were open, and the build keeps the first, as Section 111.14 decided:"
OLD_C = """- (c) the second start with a budget of 30 evaluations: the starts that converge need fewer (28 at 2/2 in Figure 356),
  and the second starts' share falls by about two thirds.
"""
NEW_C = OLD_C + """
The user kept (a), since the order stays in the user's hands. Fixed Order fits exactly the numbers of poles and zeros
typed, so one pole fewer than Max Order found is one number changed and Fit, with the reweighted fit, the refinement and
its second start as before. A pole can also be deleted by hand in a free table, with Eq. 464's correction of the gain
when it lies more than ten times above the band; the remaining roots are not fitted again then, and the table's drawn
response shows what the deletion changed.
"""
OLD_LEFT = ("The cost of the second starts waits for the user's\nchoice among (a), (b) and (c) above, and the warning's "
            "number, 8, for the user's word.")
NEW_LEFT = "The warning's number, 8, waits for the user's word."

README_ROWS = (
    "| `pz_fit/notes_pzfit_kept.py` | Writes the user's answer on the second starts' cost into Section 111.15: way (a) "
    "kept, as the order stays in the user's hands (Fixed Order; a pole deleted by hand in a free table); keeps "
    "section111.md equal to the plan's Section 111. | Historical |\n"
    "| `pz_fit/commit_pzfit_kept.py` | The commit of that answer through a temporary index, the shared files as the "
    "committed versions with these changes alone. | Historical |\n")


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


def main():
    plan, plan_crlf = read(PLAN)
    if "The user kept (a)" in plan:
        sys.exit("the answer is already in Section 111.15")
    plan = replace_once(plan, OLD_LEAD, NEW_LEAD, "the sentence before the three ways")
    plan = replace_once(plan, OLD_C, NEW_C, "the third way's item")
    plan = replace_once(plan, OLD_LEFT, NEW_LEFT, "the closing sentence of 'What is left'")
    start = plan.index("## 111. A curve fit of poles and zeros")
    sec = rewrap_section111.rewrap_text(plan[start:])
    if not sec.endswith("\n"):
        sec += "\n"
    plan = plan[:start] + sec
    write(PLAN, plan, plan_crlf)
    print("framework_plan.md: Section 111.15, the second starts' way kept and why")
    if not DRY:
        SECTION.write_text(sec, encoding="utf-8")
        print("section111.md: Section 111 as it now stands")
    readme, readme_crlf = read(README)
    anchor = "| `pz_fit/notes_pzfit_built.py` |"
    i = readme.index(anchor)
    j = readme.index("\n", i) + 1
    readme = readme[:j] + README_ROWS + readme[j:]
    write(README, readme, readme_crlf)
    print("scripts_archive/README.md: the rows")


if __name__ == "__main__":
    main()
