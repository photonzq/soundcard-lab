r"""The histogram of the samples renumbered after another session's Section 41 (a recording of three hours on Linux,
Eqs. 130 to 134, Table 81) reached main first: the merge's conflict in framework_plan.md resolved with that section
first and the histogram after it as Section 42, its equations 130 to 137 renumbered 135 to 142 and its Table 81
renumbered 82 (Figures 110 to 112 keep their numbers), and every pointer to them in the plan, interfaces.md Section 29,
the gateway's and the page's sources and checks, the scripts with outputs and the archive's README rows. The
historical edit scripts keep the numbers they wrote.

Each replacement must occur exactly once (or the number of times given), or nothing is written. Argument: the
repository root.

    python histogram_renumber.py <repository root>"""
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
EQ = {130 + i: 135 + i for i in range(8)}  # 130..137 -> 135..142


def load(rel):
    raw = (ROOT / rel).read_bytes().decode("utf-8")
    return raw.replace("\r\n", "\n"), "\r\n" in raw


def save(rel, s, crlf):
    (ROOT / rel).write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", rel)


def replace(s, pairs, rel):
    for item in pairs:
        old, new = item[0], item[1]
        count = item[2] if len(item) > 2 else 1
        n = s.count(old)
        if n != count:
            raise SystemExit(f"{rel}: {n} occurrences (not {count}) of {old[:70]!r}")
        s = s.replace(old, new)
    return s


def renumber_equations(text):
    """Every equation number 130 to 137 in the histogram's own text, in a tag or a pointer, shifted by 5 in one pass."""
    def tag(m):
        return f"\\tag{{{EQ[int(m.group(1))]}}}"
    text = re.sub(r"\\tag\{(13[0-7])\}", tag, text)

    def ptr(m):  # "Eq. (130)", "Eqs. (133) and (134)", "Eq. 131", "Eqs. 130 to 135", "Eqs. 132 to\n134"
        return re.sub(r"13[0-7]", lambda k: str(EQ[int(k.group(0))]), m.group(0))
    return re.sub(r"Eqs?\.\s*\(?13[0-7]\)?(?:(?:\s*(?:to|and|,)\s*|\s*)\(?13[0-7]\)?)*", ptr, text)


# ---- the plan: the conflict resolved, the histogram's section renumbered --------------------------------------------
rel = "notes/framework/framework_plan.md"
s, crlf = load(rel)
a, m, b = "<<<<<<< HEAD\n", "=======\n", ">>>>>>> main\n"
if s.count(a) != 1 or s.count(m) != 1 or s.count(b) != 1:
    raise SystemExit("the plan has not exactly one conflict")
i, j, k = s.index(a), s.index(m), s.index(b)
mine, theirs = s[i + len(a):j], s[j + len(m):k]
if not mine.startswith("## 41. A histogram of the samples") or not theirs.startswith("## 41. A recording of three hours"):
    raise SystemExit("the conflict is not the two sections 41")
mine = mine.replace("## 41. A histogram of the samples", "## 42. A histogram of the samples", 1)
mine = renumber_equations(mine)
mine = replace(mine, [("**The settings.** Table 81 lists", "**The settings.** Table 82 lists"),
                      ("*Table 81. The histogram's settings,", "*Table 82. The histogram's settings,")], rel)
if re.search(r"tag\{13[0-4]\}|Table 81|Section 41", mine):
    raise SystemExit("an old number is left in the histogram's section")
s = s[:i] + theirs.rstrip("\n") + "\n\n" + mine.rstrip("\n") + "\n" + s[k + len(b):]
s = replace(s, [
    ("engine's directory withdrawal (performance_review.md) and the histogram of the samples (Section 41): built and offered",
     "engine's directory withdrawal (performance_review.md) and the histogram of the samples (Section 42): built and offered"),
    ("histogram of the samples with their statistics (Section 41), and the lock-in's demodulators",
     "histogram of the samples with their statistics (Section 42), and the lock-in's demodulators"),
    ("The gateway's own reader of every sample, the Meters page (Section 41) |",
     "The gateway's own reader of every sample, the Meters page (Section 42) |"),
    ("| `histogram_live_check` | The histogram of the samples (Section 41):",
     "| `histogram_live_check` | The histogram of the samples (Section 42):"),
], rel)
save(rel, s, crlf)

# ---- interfaces.md Section 29 -------------------------------------------------------------------------------------------
rel = "notes/framework/interfaces.md"
s, crlf = load(rel)
i, j = s.index("## 29. The histogram of the samples"), s.index("## References")
sec = s[i:j]
sec = replace(sec, [("(framework plan, Section 41)", "(framework plan, Section 42)"),
                    ("(plan, Section 41)", "(plan, Section 42)")], rel)
sec = renumber_equations(sec)
s = s[:i] + sec + s[j:]
save(rel, s, crlf)

# ---- sources, checks, scripts with outputs ---------------------------------------------------------------------------------
for rel in ["frontend/web/histogram.js", "gateway/src/histogram.cpp", "gateway/src/histogram.h",
            "gateway/checks/histogram_check.cpp", "frontend/checks/histogram_live_check.py",
            "notes/framework/scripts_archive/fig_histogram.py", "notes/framework/scripts_archive/histogram_shots.py",
            "notes/framework/scripts_archive/parity_data.py"]:
    s, crlf = load(rel)
    t = s.replace("framework plan, Section 41", "framework plan, Section 42")
    t = t.replace("framework_plan.md, Section 41", "framework_plan.md, Section 42")
    t = t.replace("on the Meters page (Section 41)", "on the Meters page (Section 42)")
    t = t.replace("\nplan, Section 41)", "\nplan, Section 42)")  # a pointer broken after "framework"
    t = renumber_equations(t)
    t = t.replace("(plan, Eqs. 135 to\n// 134)", "(plan, Eqs. 135 to\n// 139)")  # the end of one that spans two lines
    if t == s:
        raise SystemExit(f"{rel}: nothing to renumber")
    save(rel, t, crlf)

rel = "frontend/checks/meters_page_check.js"
s, crlf = load(rel)
s = replace(s, [("    // Eq. (131): bin 10 of channel 1 holds 10;", "    // Eq. (136): bin 10 of channel 1 holds 10;")], rel)
save(rel, s, crlf)

# ---- the archive's README rows -----------------------------------------------------------------------------------------
rel = "notes/framework/scripts_archive/README.md"
s, crlf = load(rel)
s = replace(s, [
    ("design of the histogram of the samples (Section 41):", "design of the histogram of the samples (Section 42):"),
    ("the times in Section 41 |", "the times in Section 42 |"),
    ("| `histogram_plan.py` | `../framework_plan.md`, Section 41: the histogram of the samples on the Meters page (Figures "
     "110 and 111, Table 81, Eqs. 130 to 135), appended after the References (moved by `histogram_plan_move.py`).",
     "| `histogram_plan.py` | `../framework_plan.md`, Section 41 when written, now 42: the histogram of the samples on the "
     "Meters page (Figures 110 and 111, Table 81, Eqs. 130 to 135, now Table 82 and Eqs. 135 to 140), appended after the "
     "References (moved by `histogram_plan_move.py`, renumbered by `histogram_renumber.py`)."),
    ("| `histogram_notes.py` | After the live runs: Section 41's measured cost (Eq. 136), checks, live results (Eq. 137)",
     "| `histogram_notes.py` | After the live runs: Section 41's (now 42's) measured cost (Eq. 136, now 141), checks, live "
     "results (Eq. 137, now 142)"),
    ("| `histogram_plan_move.py` | `../framework_plan.md`: Section 41 moved", "| `histogram_plan_move.py` | `../framework_plan.md`: Section 41 (now 42) moved"),
    ("| `histogram_figure_cite.py` | `../framework_plan.md`, Section 41:", "| `histogram_figure_cite.py` | `../framework_plan.md`, Section 41 (now 42):"),
    ("| `histogram_readme_rows.py` | These rows. Argument: the repository root. | Historical |\n",
     "| `histogram_readme_rows.py` | These rows. Argument: the repository root. | Historical |\n"
     "| `histogram_renumber.py` | After another session's Section 41 (the recording of three hours) reached main first: "
     "the merge's conflict in the plan resolved with that section first, the histogram renumbered Section 42 (Eqs. 135 to "
     "142, Table 82; Figures 110 to 112 kept) with every pointer in the plan, `../interfaces.md` Section 29, the sources, "
     "checks, scripts with outputs and these rows. Argument: the repository root. | Historical |\n"),
], rel)
save(rel, s, crlf)
