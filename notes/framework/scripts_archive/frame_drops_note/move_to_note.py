"""Moves the plan's frame-drop investigation into e2x2_frame_drops.md (the user's choice: everything, Section 77 too;
moved with stubs left in the plan; the note named e2x2_frame_drops.md).

The blocks: 65.4-65.5, 67, 69, 70, 72, 74, 75 and 77 of framework_plan.md. In the note they become Sections 2 to 9,
between a new Section 1 (intro.md beside this script) and a new Section 10 (windows.md), followed by the references
the moved text cites, copied from the plan's list, and the new ones (references_new.md). In the moved text:

  - headings renumbered (65.4 and 65.5 become 2.1 and 2.2 under a new heading 2; 67 becomes 3, 69 4, 70 5, 72 6,
    74 7, 75 8, 77 9), and every reference to a moved section with them;
  - equations (\\tag), tables and figures renumbered from 1 in the note's reading order, and every reference to them;
  - a reference to a plan section, equation or table that stays is written "`framework_plan.md`, Section ...";
  - nothing inside a source citation's brackets ([A17, ..., Eq. (4)]) and nothing after another note's name changes.

In the plan each moved heading stays, with a line naming the note's section; each moved top-level section's stub also
gives the numbers its equations, tables and figures have in the note, so that references from other notes and from the
code still resolve. The plan is written only if it is unchanged since it was read (another session may edit it).

    python move_to_note.py --dry-run OUTDIR   (writes the note and the plan to OUTDIR, prints every change)
    python move_to_note.py                    (writes them in place)
    python move_to_note.py --dry-run OUTDIR --plan FILE
        (reads FILE as the plan instead, for example the committed plan from `git show HEAD:...`, so that only this
        move is staged while another session's edits to the working copy stay uncommitted; dry run only)
"""
import hashlib
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FW = HERE.parents[1]
PLAN = Path(sys.argv[sys.argv.index("--plan") + 1]).resolve() if "--plan" in sys.argv else FW / "framework_plan.md"
if "--plan" in sys.argv and "--dry-run" not in sys.argv:
    raise SystemExit("--plan is for a dry run only: the in-place move reads the working copy")
NOTE = FW / "e2x2_frame_drops.md"
NOTE_NAME = "e2x2_frame_drops.md"

raw = PLAN.read_bytes()
digest = hashlib.sha256(raw).hexdigest()
text = raw.decode("utf-8")
NL = "\r\n" if "\r\n" in text else "\n"
lines = text.split(NL)

BLOCKS = [("### 65.4 ", "## 66. "), ("## 67. ", "## 68. "), ("## 69. ", "## 70. "), ("## 70. ", "## 71. "),
          ("## 72. ", "## References"), ("## 74. ", "## 75. "), ("## 75. ", "## 76. "), ("## 77. ", "## 78. ")]
TOP = {"65": "2", "67": "3", "69": "4", "70": "5", "72": "6", "74": "7", "75": "8", "77": "9"}
SEC2_HEADING = "## 2. The first slips: the output-to-input alignment moves by two USB packets"


def find(prefix):
    hits = [i for i, ln in enumerate(lines) if ln.startswith(prefix)]
    if len(hits) != 1:
        raise SystemExit(f"{prefix!r} found {len(hits)} times")
    return hits[0]


ranges = [(find(a), find(b)) for a, b in BLOCKS]
moved_idx = set()
for a, b in ranges:
    moved_idx.update(range(a, b))


def new_section(num):
    """The note's number of a plan section number ('74.7' -> '7.7', '65.4' -> '2.1'), or None if it stays."""
    parts = num.split(".")
    if parts[0] == "65":
        return {"65.4": "2.1", "65.5": "2.2"}.get(".".join(parts[:2])) if len(parts) > 1 else None
    if parts[0] in TOP:
        return ".".join([TOP[parts[0]]] + parts[1:])
    return None


# ---- the numbers of equations, tables and figures, in the note's reading order
eq_map, tab_map, fig_map = {}, {}, {}
for a, b in ranges:
    for ln in lines[a:b]:
        for m in re.finditer(r"\\tag\{(\d+)\}", ln):
            eq_map.setdefault(int(m.group(1)), len(eq_map) + 1)
        m = re.match(r"^\*Table (\d+)\.", ln)
        if m:
            tab_map.setdefault(int(m.group(1)), len(tab_map) + 1)
        m = re.match(r"^!\[Figure (\d+)\]", ln)
        if m:
            fig_map.setdefault(int(m.group(1)), len(fig_map) + 1)

CHANGES = []
REVIEW = []
OTHER_NOTE = re.compile(r"(interfaces|gain_stability|impedance_plan|calibration_file_format|preset_file_format|"
                        r"jtest_protocol|performance_review|ui_audit|BUILDING|README)[\w.]*`?,?\s*$")
PLAN_NAME = re.compile(r"(`?framework_plan\.md`?,?|the plan's|plan)\s*$")


def in_citation(s, pos):
    """True when pos lies inside [...] that holds a citation key ([A17, ...])."""
    open_ = s.rfind("[", 0, pos)
    close = s.rfind("]", 0, pos)
    if open_ <= close:
        return False
    return re.match(r"\[[A-Z]{1,3}\d{1,3}", s[open_:]) is not None


CONT = re.compile(r"\s*(,|and|to|or|–)\s*(\(?)(\d+(?:\.\d+)*)(\)?)")


def plausible(kind, num, sep):
    """Whether a number after a list's separator is another reference of the same kind: a section number with an
    integer part from 1 (a dotted one, or 60 to 99, after a comma), an equation, table or figure number without a dot
    (100 or more after a comma: the plan's numbers in these sections)."""
    head = num.split(".")[0]
    if kind == "sec":
        if head.startswith("0"):
            return False
        return sep != "," or 60 <= int(head) <= 99
    if "." in num:
        return False
    return sep != "," or int(num) >= 100


class Ref:
    def __init__(self, start, end, word, listtext):
        self.start, self.end, self.word, self.list = start, end, word, listtext


def find_refs(s, kind, word_re):
    out = []
    for m in re.finditer(rf"(?P<word>{word_re})(?P<first>\(?\d+(?:\.\d+)*\)?)", s):
        end = m.end()
        while True:
            c = CONT.match(s, end)
            if not c or not plausible(kind, c.group(3), c.group(1)):
                break
            end = c.end()
        out.append(Ref(m.start(), end, m.group("word"), s[m.start("first"):end]))
    return out


# the one list that names a section that stays and one that moves, written out by hand
SPECIAL = {"Sections 24.6 and 65.4": "`framework_plan.md`, Section 24.6, and Section 2.1",
           "with Table 133 and Figures 166 to 168,": "with the plan's Table 133 and Figures 166 to 168,",
           "with Figures 187 to 189,": "with the plan's Figures 187 to 189,",
           "(Section 25, Table 46 and Eq. 48)": "(`framework_plan.md`, Section 25, Table 46 and Eq. 48)",
           "Section 4, Table 3)": "`framework_plan.md`, Section 4, Table 3)",
           # a correction made with the move: lib_xua sizes the prefill from the highest rate it is built for, at any
           # rate in use (decouple.xc v3.5.1, lines 28 to 57 [U26]); Section 10.1 of the note works it out per rate
           "with $f_s$ the sampling rate, $N_\\mathrm{ch}$ the channels":
               "with $f_s$ the highest sampling rate the firmware is built for, which sizes the FIFO at every rate in use "
               "(192 kHz on the E2x2, Section 10.1 [U26]), $N_\\mathrm{ch}$ the channels"}


def renumber_refs(s, lineno):
    """Every reference in one line of moved text, renumbered or pointed at the plan."""
    for old, new in SPECIAL.items():
        if old in s:
            s = s.replace(old, "\x00" + str(list(SPECIAL).index(old)) + "\x00")
            CHANGES.append(f"{lineno}: {old!r} -> {new!r} (by hand)")

    def ref(kind, mapping, word_re):
        nonlocal s
        out, last = [], 0
        for m in find_refs(s, kind, word_re):
            whole = s[m.start:m.end]
            before = s[max(0, m.start - 60):m.start]
            if in_citation(s, m.start) or OTHER_NOTE.search(before):
                continue
            plan_named = PLAN_NAME.search(before) is not None
            nums = re.findall(r"\d+(?:\.\d+)*", m.list)
            if kind == "sec":
                mapped = [new_section(n) for n in nums]
            else:
                mapped = [mapping.get(int(n)) if "." not in n else None for n in nums]
            if all(x is None for x in mapped):
                if plan_named:
                    continue
                new = "`framework_plan.md`, " + whole
            elif all(x is not None for x in mapped):
                lst = m.list
                for n, x in sorted(zip(nums, mapped), key=lambda p: -len(p[0])):
                    lst = re.sub(rf"(?<![\d.]){re.escape(n)}(?![\d.])", str(x), lst)
                new = m.word + lst
                if plan_named:
                    REVIEW.append(f"line {lineno}: a plan-named reference to moved items: {s[max(0, m.start-60):m.end]!r}")
            else:
                REVIEW.append(f"line {lineno}: mixed list, left as is: {whole!r}")
                continue
            if new != whole:
                CHANGES.append(f"{lineno}: {whole!r} -> {new!r}")
            out.append(s[last:m.start] + new)
            last = m.end
        s = "".join(out) + s[last:]

    ref("sec", None, r"Sections?\s+")
    ref("eq", eq_map, r"Eqs?\.\s*")
    ref("tab", tab_map, r"Tables?\s+")
    ref("fig", fig_map, r"Figures?\s+")
    for k, new in enumerate(SPECIAL.values()):
        s = s.replace(f"\x00{k}\x00", new)
    return s


def transform(ln, lineno):
    """A heading's number and the equation tags; the references follow over the whole block (renumber_refs), so that
    one broken across two lines ("Section" at a line's end) is found as well."""
    m = re.match(r"^(#{2,3}) (\d+(?:\.\d+)?)\.? (.*)$", ln)
    if m and new_section(m.group(2)):
        n = new_section(m.group(2))
        CHANGES.append(f"{lineno}: heading {m.group(2)} -> {n}")
        return f"{m.group(1)} {n}{'.' if m.group(1) == '##' else ''} {m.group(3)}"
    # captions ("*Table 163.", "![Figure 185](...)", "*Figure 185.") are renumbered with the references, by the plan's
    # numbers
    return re.sub(r"\\tag\{(\d+)\}", lambda m: f"\\tag{{{eq_map[int(m.group(1))]}}}", ln)


body = []
for (a, b), (h, _) in zip(ranges, BLOCKS):
    if h.startswith("### 65.4"):
        body.append(SEC2_HEADING)
        body.append("")
        body.append("These two subsections were plan Sections 65.4 and 65.5, within the plan's Section 65 on the E2x2 as "
                    "the test setup (`framework_plan.md`, Section 65).")
        body.append("")
    block = "\n".join(transform(lines[i], i + 1) for i in range(a, b))
    body += renumber_refs(block, a + 1).split("\n")
    while body and body[-1] == "":
        body.pop()
    body.append("")

# ---- the references the moved text cites, copied from the plan's list
ref_start = find("## References")
ref_end = next(i for i in range(ref_start + 1, len(lines)) if lines[i].startswith("## "))
ref_entries, cur = {}, None
for ln in lines[ref_start + 1:ref_end]:
    m = re.match(r"^- \[([A-Z]{1,3}\d{1,3}[a-z]?)\]", ln)
    if m:
        cur = m.group(1)
        ref_entries[cur] = [ln]
    elif cur and ln.startswith("  "):
        ref_entries[cur].append(ln)
    else:
        cur = None
moved_text = NL.join(lines[i] for i in sorted(moved_idx))
keys = sorted(set(re.findall(r"\[([A-Z]{1,3}\d{1,3}[a-z]?)(?:[,\]])", moved_text)),
              key=lambda k: (re.match(r"[A-Z]+", k).group(0), int(re.search(r"\d+", k).group(0))))
missing = [k for k in keys if k not in ref_entries]
if missing:
    REVIEW.append(f"citation keys without an entry in the plan's References: {missing}")
refs = []
for k in keys:
    refs += ref_entries.get(k, [])

intro = (HERE / "intro.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n").split("\n")
windows = (HERE / "windows.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n").split("\n")
new_refs = (HERE / "references_new.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n").split("\n")
note = intro + [""] + body + windows + ["", "## References", ""] + refs + [l for l in new_refs if l.strip()] + [""]

# ---- the stubs left in the plan
plan_out, i = [], 0
starts = {a: (a, b) for a, b in ranges}
while i < len(lines):
    if i in starts:
        a, b = starts[i]
        for j in range(a, b):
            m = re.match(r"^(#{2,3}) (\d+(?:\.\d+)?)\.? (.*)$", lines[j])
            if m and new_section(m.group(2)):
                n = new_section(m.group(2))
                plan_out.append(lines[j])
                plan_out.append("")
                text_ = f"Moved to `{NOTE_NAME}`, Section {n}."
                if m.group(1) == "##" or m.group(2) == "65.4":
                    own = [lines[k] for k in range(a, b)]
                    eqs = [int(x) for ln in own for x in re.findall(r"\\tag\{(\d+)\}", ln)]
                    tabs = [int(mm.group(1)) for ln in own for mm in [re.match(r"^\*Table (\d+)\.", ln)] if mm]
                    figs = [int(mm.group(1)) for ln in own for mm in [re.match(r"^!\[Figure (\d+)\]", ln)] if mm]
                    def words(xs):
                        xs = [str(x) for x in xs]
                        return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]

                    parts = []
                    for name, one, many, own_nums, mp in (("equation", "Eq.", "Eqs.", eqs, eq_map),
                                                          ("table", "Table", "Tables", tabs, tab_map),
                                                          ("figure", "Figure", "Figures", figs, fig_map)):
                        if own_nums:
                            w = one if len(own_nums) == 1 else many
                            parts.append(f"its {w} {words(own_nums)} {'is' if len(own_nums) == 1 else 'are'} the "
                                         f"note's {w} {words(mp[x] for x in own_nums)}")
                    if parts:
                        text_ += " In the note " + (", ".join(parts[:-1]) + ", and " + parts[-1] if len(parts) > 1
                                                    else parts[0]) + "."
                    text_ += " The note's Section 10 asks whether the findings carry over to Windows."
                plan_out.append(text_)
                plan_out.append("")
        i = b
        continue
    plan_out.append(lines[i])
    i += 1

if len(sys.argv) > 2 and sys.argv[1] == "--dry-run":
    out = Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    (out / NOTE_NAME).write_text("\n".join(note), encoding="utf-8")
    (out / "framework_plan.md").write_text("\n".join(plan_out), encoding="utf-8")
    dest = out
else:
    if hashlib.sha256(PLAN.read_bytes()).hexdigest() != digest:
        raise SystemExit("framework_plan.md changed while the script ran: nothing written")
    if NOTE.exists():
        raise SystemExit(f"{NOTE_NAME} exists already: nothing written")
    NOTE.write_bytes(NL.join(note).encode("utf-8"))
    PLAN.write_bytes(NL.join(plan_out).encode("utf-8"))
    dest = FW
print(f"Eqs {len(eq_map)}, Tables {len(tab_map)}, Figures {len(fig_map)}, references {len(keys)} copied; "
      f"{len(CHANGES)} changes; plan {len(lines)} -> {len(plan_out)} lines; note {len(note)} lines; written to {dest}")
print("--- to review")
print("\n".join(REVIEW) or "(none)")
if "--changes" in sys.argv:
    print("--- changes")
    print("\n".join(CHANGES))
