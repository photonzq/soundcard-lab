"""Plan Section 105, the modulation as built, and the corrections the build found (framework_plan.md):

- appends section105.md (reflowed to 120 characters) at the plan's end as Section 105, after Section 104 (with
  --allow-gap also after Section 103, Section 104 being then due before it), its placeholders {E1} to {E4}, {T1}, {T2}
  and {F1} replaced by the next free equation, table and figure numbers: above the largest in the plan, in the copies
  named with --also (another checkout's plan, whose uncommitted sections must not be collided with), and at least those
  given with --eq-from, --table-from and --figure-from; and a sentence at the end of Section 100.11 that points to it, so
  that the plan's numbers run in reading order;
- the integrator's delay: $L/2 - 1$ frames, not $L/2$, in Section 100.10's text, Table 237's delay column and caption,
  Table 238 and Section 100.11, item 6 (Eq. {E1}); in modulation_design_numbers.py, part 9, and its output in
  research_records/modulation/modulation_design_numbers.txt;
- Section 100.9's code: 88 as built, the zoom spectrum having taken 85 to 87;
- Section 100.5's cost of a harmonic: about 3.4 ns per frame as measured on the Linux test computer
  (performance_review.md, C14), not about two;
- copies the picture of Figure {F1} (generator_render_check.py's generator_4_modulation_dialog.png, given with
  --figure) to figures/framework_mod_page_built.png;
- the rows of scripts_archive/README.md for the build's scripts, and splitter/README.md's row for splitter_check.py.

Each edit replaces a passage that must occur exactly once; the script stops before writing anything if one does not, or
if a chosen number is already used. Paragraphs it changes are reflowed with reflow_section100.py's rules. Line endings
are kept as each file has them.

Run:  python notes_modulation_built.py <repository root> --figure <png> [--also <another framework_plan.md>]
      [--eq-from N] [--table-from N] [--figure-from N]   (the least numbers to take: other sessions' claims that are
      in no file yet) [--allow-gap]
"""
import argparse
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import reflow_section100 as rf  # noqa: E402


def read(path):
    raw = path.read_bytes().decode("utf-8")
    return raw.replace("\r\n", "\n"), "\r\n" in raw


def write(path, text, crlf):
    path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))


def once(text, old, new, where):
    n = text.count(old)
    if n != 1:
        raise SystemExit(f"{where}: expected one occurrence, found {n}: {old[:100]!r}")
    return text.replace(old, new)


def block_around(text, anchor, where):
    """The paragraph or list item holding anchor: (start, end) of its lines, for a reflow of it alone."""
    i = text.find(anchor)
    if i < 0 or text.count(anchor) != 1:
        raise SystemExit(f"{where}: expected one occurrence of {anchor[:80]!r}")
    lines = text.split("\n")
    pos, k = 0, 0
    while pos + len(lines[k]) + 1 <= i:
        pos += len(lines[k]) + 1
        k += 1
    a = k
    while a > 0 and lines[a - 1].strip() and not re.match(r"\d+\. ", lines[a]) and not lines[a - 1].startswith(("|", "#", "$$")):
        a -= 1
    b = k
    while b + 1 < len(lines) and lines[b + 1].strip() and not re.match(r"\d+\. ", lines[b + 1]) and \
            not lines[b + 1].startswith(("|", "#", "$$")):
        b += 1
    return a, b


def edit_paragraph(text, anchor, pairs, where):
    """Replace each (old, new) of pairs within the paragraph or list item that holds anchor, joined into one line, and
    reflow it."""
    a, b = block_around(text, anchor, where)
    lines = text.split("\n")
    m = re.match(r"(\d+\. )", lines[a])
    if m:
        joined = m.group(1) + " ".join(x.strip() for x in [lines[a][len(m.group(1)):]] + lines[a + 1:b + 1])
    else:
        joined = " ".join(x.strip() for x in lines[a:b + 1])
    for old, new in pairs:
        joined = once(joined, old, new, where)
    flowed = rf.reflow(joined)
    if flowed.split() != joined.split():
        raise SystemExit(f"{where}: the reflow changed the words")
    return "\n".join(lines[:a] + flowed.split("\n") + lines[b + 1:])


def largest(texts, pattern):
    return max((int(x) for t in texts for x in re.findall(pattern, t)), default=0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--figure", required=True, help="the render check's generator_4_modulation_dialog.png")
    ap.add_argument("--also", action="append", default=[], help="another copy of framework_plan.md to stay clear of")
    ap.add_argument("--eq-from", type=int, default=0, help="the least equation number to take")
    ap.add_argument("--table-from", type=int, default=0, help="the least table number to take")
    ap.add_argument("--figure-from", type=int, default=0, help="the least figure number to take")
    ap.add_argument("--allow-gap", action="store_true", help="append after Section 103 too, 104 to come before it")
    args = ap.parse_args()
    root = Path(args.root)
    fw = root / "notes" / "framework"
    plan_path = fw / "framework_plan.md"
    plan, plan_crlf = read(plan_path)
    others = [read(Path(p))[0] for p in args.also]
    texts = [plan] + others

    # ---- the numbers ----------------------------------------------------------------------------------------------------
    e0 = max(largest(texts, r"\\tag\{(\d+)\}"), args.eq_from - 1)
    t0 = max(largest(texts, r"\*Table (\d+)\."), largest(texts, r"Tables? (\d+)"), args.table_from - 1)
    f0 = max(largest(texts, r"Figure (\d+)"), largest(texts, r"!\[Figure (\d+)\]"), args.figure_from - 1)
    nums = {"{E1}": e0 + 1, "{E2}": e0 + 2, "{E3}": e0 + 3, "{E4}": e0 + 4, "{T1}": t0 + 1, "{T2}": t0 + 2,
            "{F1}": f0 + 1}
    for t in texts:
        for key, n in nums.items():
            pat = {"E": rf"\\tag\{{{n}\}}", "T": rf"\*Table {n}\.", "F": rf"!\[Figure {n}\]"}[key[1]]
            if re.search(pat, t):
                raise SystemExit(f"{key} = {n} is already used")
    print("numbers:", ", ".join(f"{k} {v}" for k, v in nums.items()))

    def fill(s):
        for key, n in nums.items():
            s = s.replace(key, str(n))
        return s

    # ---- Section 105 at the plan's end, and a sentence at the end of Section 100.11 that points to it ------------------
    section, _ = read(HERE / "section105.md")
    section = fill(rf.reflow(section.rstrip("\n")))
    long = [ln for ln in section.split("\n") if len(ln) > 120 and not ln.startswith("|")]
    if long:
        print("lines over 120 characters (an unbreakable span):", *long, sep="\n  ")
    tops = [int(x) for x in re.findall(r"^## (\d+)\. ", plan, re.M)]
    last = max(tops) if tops else 0
    if last != 104 and not (args.allow_gap and last == 103):
        raise SystemExit(f"the plan's last section is {last}: Section 105 must follow Section 104 (or, with --allow-gap, "
                         "Section 103)")
    plan = plan.rstrip("\n") + "\n\n" + section + "\n"
    i = plan.find("### 100.11 ")
    j = plan.find("\n## ", i)
    if i < 0 or j < 0:
        raise SystemExit("Section 100.11 not found, or no section after it")
    plan = plan[:j].rstrip("\n") + "\n\nSection 105 records the modulation as built.\n" + plan[j:]
    e1 = nums["{E1}"]

    # ---- the corrections ------------------------------------------------------------------------------------------------
    plan = edit_paragraph(plan, "free range of codes 85 to 89 sets a slot's modulation", [(
        "A command in the free range of codes 85 to 89 sets a slot's modulation (a command record holds eight doubles and "
        "four integers, `engine/src/command_ring.h`).",
        "A command in the free range of codes 85 to 89 sets a slot's modulation (a command record holds eight doubles and "
        "four integers, `engine/src/command_ring.h`); as built it is code 88, the zoom spectrum having taken 85 to 87 "
        "(Section 105).")], "100.9")
    plan = edit_paragraph(plan, "modulator, and for a wave its harmonics, about two nanoseconds each per frame", [(
        "The cost is one more sine per frame for the modulator, and for a wave its harmonics, about two nanoseconds each "
        "per frame (`generator.h`, `TABLE_HARMONIC`).",
        "The cost is one more sine per frame for the modulator, and for a wave its harmonics, about 3.4 ns each per frame "
        "on the Linux test computer (`generator.h`, `TABLE_HARMONIC`; $5.58\\ \\mathrm{s} / (1\\,920\\,000 \\times 864) "
        "= 3.36$ ns, measured in `performance_review.md`, C14, where this section first said about two).")], "100.5")
    plan = edit_paragraph(plan, "**Frequency modulation by a row or an input needs a corrected integral.**", [
        ("makes the whole an integrator $L/2$ frames late:",
         f"makes the whole an integrator $L/2 - 1$ frames late, the FIR's $(L - 1)/2$ less the half frame by which the "
         f"sum leads (Eq. {e1}, Section 105):"),
        ("16 frames late, for 16 multiplies per frame (Table 237).",
         "15 frames late, for 16 multiplies per frame (Table 237).")], "100.10, the integrator")
    plan = edit_paragraph(plan, "*Table 237. Frequency modulation by another row or an input", [(
        "and its delay. Values near $10^{-13}$ are the fit's numerical floor.*",
        f"and its delay, $L/2 - 1$ frames (Eq. {e1}; $L/2$ before Section 105 corrected it). Each band's top has a "
        f"fit of its own. Values near $10^{{-13}}$ are the fit's numerical floor.*")], "Table 237's caption")
    for old, new in (("| 2 | 1 | $2.3", "| 2 | 0 | $2.3"), ("| 4 | 2 | $5.7", "| 4 | 1 | $5.7"),
                     ("| 8 | 4 | $3.6", "| 8 | 3 | $3.6"), ("| 16 | 8 | $1.4", "| 16 | 7 | $1.4"),
                     ("| 32 | 16 | $9.0", "| 32 | 15 | $9.0")):
        plan = once(plan, old, new, "Table 237's delays")
    plan = once(plan, "| FM's integral, by a row or an input | The running sum corrected by 32 taps, 16 frames late, "
                      "recommended |",
                "| FM's integral, by a row or an input | The running sum corrected by 32 taps, 15 frames late, "
                "recommended |", "Table 238")
    plan = edit_paragraph(plan, "6. **Frequency modulation by another row or an input** integrates", [(
        "up to $0.30\\,f_s$ and 16 frames late (Table 237).",
        "up to $0.30\\,f_s$ and 15 frames late (Table 237; Section 105).")], "100.11, item 6")

    # ---- the design script and its output ---------------------------------------------------------------------------
    ds_path = fw / "scripts_archive" / "modulation" / "modulation_design_numbers.py"
    ds, ds_crlf = read(ds_path)
    ds = once(ds, "   FIR C of even length L, so that the whole is an integrator delayed by L / 2 frames. The sum's response is\n",
              "   FIR C of even length L, so that the whole is an integrator delayed by L / 2 - 1 frames, the FIR's (L - 1) / 2\n"
              "   less the half frame by which the sum leads (framework_plan.md, Section 105). The sum's response is\n",
              "design script, docstring")
    ds = once(ds, "the whole is an integrator L/2 frames late\")", "the whole is an integrator L/2 - 1 frames late\")",
              "design script, heading")
    ds = once(ds, "print(f\"{L:4d} {L / 2:13.1f} \"", "print(f\"{L:4d} {L / 2 - 1:13.1f} \"", "design script, delay")
    rec_path = fw / "research_records" / "modulation" / "modulation_design_numbers.txt"
    rec, rec_crlf = read(rec_path)
    rec = once(rec, "the whole is an integrator L/2 frames late\n", "the whole is an integrator L/2 - 1 frames late\n",
               "record, heading")
    for old, new in (("   2           1.0 ", "   2           0.0 "), ("   4           2.0 ", "   4           1.0 "),
                     ("   8           4.0 ", "   8           3.0 "), ("  16           8.0 ", "  16           7.0 "),
                     ("  32          16.0 ", "  32          15.0 ")):
        rec = once(rec, old, new, "record, delays")

    # ---- the archive's rows -------------------------------------------------------------------------------------------
    readme_path = fw / "scripts_archive" / "README.md"
    readme, readme_crlf = read(readme_path)
    anchor = "| `modulation/commit_section100_11.py` |"
    k = readme.find(anchor)
    if k < 0 or readme.count(anchor) != 1:
        raise SystemExit("README: the row of commit_section100_11.py not found once")
    end = readme.find("\n", k) + 1
    rows = (
        "| `modulation/integrator_coefficients.py` | Writes `engine/src/gen_mod_coeffs.h`: the 32 taps of the symmetric FIR "
        "after the running sum, fitted by least squares to $2\\sin(\\omega/2)/\\omega$ from 0 to $0.30\\,f_s$; prints its "
        f"largest error up to 0.10, 0.20, 0.30 and 0.40 fs and its delay, 15 frames (Section 105, Table {nums['{T1}']}). "
        "Argument: the repository root. | Current |\n"
        "| `modulation/update_gen_messages.py` | Maintains `gateway/checks/data/gen_messages.json` for the state's "
        "`generator.modulation` and `modulation_messages`. Argument: the repository root. | Historical |\n"
        "| `modulation/update_preview_reference.py` | Maintains `gateway/checks/data/preview_messages.json` and "
        "`preview_monitor.json` for the preview's `gen_part` and spans up to 10 s. Argument: the repository root. | "
        "Historical |\n"
        "| `modulation/notes_modulation_interfaces.py` | `interfaces.md`: Section 42 and the modulation's entries in "
        "Sections 5, 8, 8.1, 8.10 and 9.5; `preset_file_format.md`, Section 7.4's `modulation`. Argument: the repository "
        "root. | Historical |\n"
        "| `modulation/section105.md` | The text of plan Section 105, its equation, table and figure numbers as "
        "placeholders (first written as Section 105, moved to the plan's end so that the numbers run in reading "
        "order). | Historical |\n"
        "| `modulation/rename_to_section105.py` | Every citation of the as-built text in the build's code comments, "
        "checks, pages, `interfaces.md` and these scripts changed from Section 105 to Section 105; the text's file "
        "renamed to `section105.md`. Argument: the repository root. | Historical |\n"
        "| `modulation/notes_modulation_built.py` | Appends plan Section 105 at the plan's end with the next free "
        "numbers, and a sentence at the end of Section 100.11 that points to it; corrects the integrator's delay to "
        "$L/2 - 1$ frames in Sections 100.10 and 100.11, Tables 237 and 238, `modulation_design_numbers.py` and its "
        "output; the cost of a harmonic in Section 100.5; names code 88 in Section 100.9; copies Figure "
        f"{nums['{F1}']}'s picture; these rows. `python notes_modulation_built.py <root> --figure <png> [--also "
        "<another plan>] [--eq-from N] [--table-from N] [--figure-from N] [--allow-gap]` | Historical |\n"
    )
    readme = readme[:end] + rows + readme[end:]
    sp_path = fw / "scripts_archive" / "splitter" / "README.md"
    sp, sp_crlf = read(sp_path)
    sp = once(sp, "| `splitter_check.py` | Checks the movable separators on five pages:",
              "| `splitter_check.py` | Checks the movable separators on five pages, and the Generator page's separator "
              "across the page (framework_plan.md, Section 105):", "splitter README")

    # ---- write --------------------------------------------------------------------------------------------------------
    fig = fw / "figures" / "framework_mod_page_built.png"
    shutil.copyfile(args.figure, fig)
    write(plan_path, plan, plan_crlf)
    write(ds_path, ds, ds_crlf)
    write(rec_path, rec, rec_crlf)
    write(readme_path, readme, readme_crlf)
    write(sp_path, sp, sp_crlf)
    print("written: framework_plan.md, modulation_design_numbers.py, its output, the two READMEs, " + fig.name)


if __name__ == "__main__":
    main()
