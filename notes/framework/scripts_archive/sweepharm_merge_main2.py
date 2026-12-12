r"""(The continuation of sweepharm_merge_main.py, whose first run stopped at the README: its README part and
what follows, as there.) The merge of main into sweep-harmonics after main had gained Sections 43 to 45 (the release package, a time channel,
the FRA's signal-to-noise ratio, Eqs. to 157, Figures to 123, Tables to 88), resolved and renumbered:

  - engine/src/fra_run.cpp: the sweep's kept frames and the SNR's noise impulse both from b' = ir_before ahead of the
    origin; the record's silent extension (Eq. 156 of main's Section 45.4) grows by b' - b, since Eq. 156 cancels the
    record's lead b against the kept b only when the two are equal: E' = a + u0 + (b' - b).
  - frontend/web/fra.js: both sides' new functions kept; the readout with main's frequency format and the noise floor.
  - framework_plan.md: main's Sections 43 to 45 first, the harmonics after them as Section 46, its equations 143 to 152
    renumbered 158 to 167, Table 83 renumbered 89, Figures 116 to 121 renumbered 124 to 129, every pointer to them in
    the plan, interfaces.md Section 13.3, the sources, checks, scripts with outputs and README rows; Section 45.4
    told of the larger b for the synchronised sweep.
  - scripts_archive/README.md: main's rows first, then the harmonics'.

Each replacement must occur exactly once (or as counted). Its first run stopped at the README on a phrase written
differently there; sweepharm_merge_main2.py ran the README part and what follows. Argument: the repository root."""
import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
EQ = {143 + i: 158 + i for i in range(10)}
FIG = {116 + i: 124 + i for i in range(6)}


def load(rel):
    raw = (ROOT / rel).read_bytes().decode("utf-8")
    return raw.replace("\r\n", "\n"), "\r\n" in raw


def save(rel, s, crlf):
    if "<<<<<<<" in s or ">>>>>>>" in s:
        raise SystemExit(f"{rel}: conflict markers left")
    (ROOT / rel).write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", rel)


def once(s, old, new, rel):
    if s.count(old) != 1:
        raise SystemExit(f"{rel}: {s.count(old)} occurrences of {old[:70]!r}")
    return s.replace(old, new)


def conflicts(s):
    """[(start, mid, end, ours, theirs)] of the conflict blocks."""
    out = []
    for m in re.finditer(r"<<<<<<< [^\n]*\n(.*?)=======\n(.*?)>>>>>>> [^\n]*\n", s, re.S):
        out.append((m.start(), m.end(), m.group(1), m.group(2)))
    return out


def resolve(s, choose):
    """Each conflict block replaced by choose(ours, theirs, index)."""
    parts, last = [], 0
    for i, (a, b, ours, theirs) in enumerate(conflicts(s)):
        parts += [s[last:a], choose(ours, theirs, i)]
        last = b
    return "".join(parts) + s[last:]


def renumber(text):
    """The harmonics' own equation numbers, tags and pointers, and figure numbers, in one pass."""
    text = re.sub(r"\\tag\{(14[3-9]|15[0-2])\}", lambda m: f"\\tag{{{EQ[int(m.group(1))]}}}", text)
    text = re.sub(r"Eqs?\.\s*\(?(?:14[3-9]|15[0-2])\)?(?:(?:\s*(?:to|and|,)\s*|\s*)\(?(?:14[3-9]|15[0-2])\)?)*",
                  lambda m: re.sub(r"14[3-9]|15[0-2]", lambda k: str(EQ[int(k.group(0))]), m.group(0)), text)
    text = re.sub(r"Figures? (11[6-9]|12[01])\b", lambda m: m.group(0).replace(m.group(1), str(FIG[int(m.group(1))])),
                  text)
    text = re.sub(r"Figures (11[6-9]|12[01]) (and|to) (11[6-9]|12[01])",
                  lambda m: f"Figures {FIG[int(m.group(1))]} {m.group(2)} {FIG[int(m.group(3))]}", text)
    text = re.sub(r"!\[Figure (11[6-9]|12[01])\]", lambda m: f"![Figure {FIG[int(m.group(1))]}]", text)
    text = re.sub(r"\*Figure (11[6-9]|12[01])\.", lambda m: f"*Figure {FIG[int(m.group(1))]}.", text)
    return text


# ---- scripts_archive/README.md -------------------------------------------------------------------------------------------
rel = "notes/framework/scripts_archive/README.md"
s, crlf = load(rel)
s = resolve(s, lambda ours, theirs, i: theirs + ours)
for old, new in [
    ("synchronised sweep in numpy (Section 43): the engine's", "synchronised sweep in numpy (Section 46): the engine's"),
    ("The prototype's errors in Section 43; data of Figure 119 |", "The prototype's errors in Section 46; data of Figure 127 |"),
    ("(from the prototype's data). | Figures 116 to 119, `framework_sweepharm_*` |",
     "(from the prototype's data). | Figures 124 to 127, `framework_sweepharm_*` |"),
    ("input, `--gateway` for the gateway's own levels and floors. | The live results of Section 43 |",
     "input, `--gateway` for the gateway's own levels and floors. | The live results of Section 46 |"),
    ("the message line and the page's errors printed. Arguments: `--out DIR`, `--repo ROOT`. | Figures 120 and 121,",
     "the message line and the page's errors printed. Arguments: `--out DIR`, `--repo ROOT`. | Figures 128 and 129,"),
]:
    s = once(s, old, new, rel)
s = s.replace("| `sweepharm_plan.py` | `../framework_plan.md`, Section 43:",
              "| `sweepharm_plan.py` | `../framework_plan.md`, Section 43 when written, now 46:")
s = s.replace("| `sweepharm_plan_fixes.py` | `../framework_plan.md`, Section 43:",
              "| `sweepharm_plan_fixes.py` | `../framework_plan.md`, Section 43 (now 46):")
s = s.replace("| `sweepharm_notes.py` | After the live runs: Section 43's cap,",
              "| `sweepharm_notes.py` | After the live runs: Section 43's (now 46's) cap,")
s = s.rstrip("\n") + "\n| `sweepharm_merge_main.py` | The merge of main into sweep-harmonics after main's Sections 43 to 45: the " \
    "engine's kept frames and the SNR's noise impulse from b' with the record b' - b longer, `fra.js`'s two conflicts, " \
    "the harmonics renumbered Section 46 (Eqs. 158 to 167, Table 89, Figures 124 to 129) with every pointer, Section " \
    "45.4 told of b'. Argument: the repository root. | Historical |\n"
save(rel, s, crlf)

# ---- the other files that point at the harmonics' section and numbers -----------------------------------------------------
for rel, old, new in [("frontend/README.md", "(`notes/framework/framework_plan.md`, Section 43; `notes/framework/interfaces.md`",
                       "(`notes/framework/framework_plan.md`, Section 46; `notes/framework/interfaces.md`"),
                      ("notes/framework/scripts_archive/parity_data.py",
                       "the harmonics from a synchronised sweep on the FRA page (Section 43)",
                       "the harmonics from a synchronised sweep on the FRA page (Section 46)")]:
    s, crlf = load(rel)
    save(rel, once(s, old, new, rel), crlf)
# the harmonics' own files: every pointer in them is to the harmonics' section and numbers
for rel in ["notes/framework/interfaces.md", "gateway/src/sweep_harmonics.h", "gateway/src/sweep_harmonics.cpp",
            "gateway/checks/sweep_harmonics_check.cpp",
            "notes/framework/scripts_archive/fig_sweep_harmonics.py",
            "notes/framework/scripts_archive/sweep_harmonics_prototype.py",
            "notes/framework/scripts_archive/sweepharm_shots.py",
            "notes/framework/scripts_archive/sweepharm_live_diagnostic.py"]:
    s, crlf = load(rel)
    t = s
    if rel.endswith("interfaces.md"):
        i, j = t.index("### 13.3 Harmonics from the synchronised sweep"), t.index("## 14. Requests from the front end")
        sec = renumber(t[i:j]).replace("framework_plan.md, Section 43", "framework_plan.md, Section 46")
        t = t[:i] + sec + t[j:]
    else:
        t = renumber(t)
        for a, b in [("framework_plan.md, Section 43", "framework_plan.md, Section 46"),
                     ("framework plan, Section 43", "framework plan, Section 46"),
                     ("synchronised sweep on the FRA page (Section 43)", "synchronised sweep on the FRA page (Section 46)"),
                     ("`notes/framework/framework_plan.md`, Section 43;", "`notes/framework/framework_plan.md`, Section 46;"),
                     ("(Section 43)", "(Section 46)")]:
            t = t.replace(a, b)
    if t != s:
        save(rel, t, crlf)
