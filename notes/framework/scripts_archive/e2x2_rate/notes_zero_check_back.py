"""Brings the notes of the check for runs of exact zeros back, after its code came back (zero_check_restore.py): plan
Section 77 and interfaces Section 34. The texts are taken from the repository as commit 37a0dc5c left them, the last
before the check was taken out (be98866f), and renumbered for today's notes:

- plan: Section 71 becomes Section 77 (today's 71 holds the FIR filters), Tables 137 to 139 become 169 to 171,
  Figures 171 and 172 become 192 and 193, Eqs. 256 to 260 become 286 to 290, Eq. 253, the frames per packet, is
  Eq. 259 today, and Šidák's paper, [A16] then, is [A17] (today's A16 is Solomon's); the section's first paragraph is
  replaced by one that says why the check is back, and the section goes after Section 76, at the end of the plan;
  the row of Table 17 for the open 16-bit question and the reference [A17] come back too, and Section 75.16 gets a
  sentence;
- interfaces: the five passages that the revert took out of other sections (the state message's fields, the status,
  the input counters, their reset, the Input panel's line) as string replacements built from its diff, and its
  Section 33 as Section 34, before the references (today's 33 is the X-Y window); Section 71 becomes 77 and Eq. 253
  becomes 259 in them as well;
- the figure scripts fig_zero_runs.py and fig_chance_runs.py, renumbered alike, back into scripts_archive/e2x2_rate,
  and the live test's record research_records/e2x2_link/zero_runs/live_openings.txt;
- the archive rows.

    python notes_zero_check_back.py REPO_ROOT [GIT_REPO]

GIT_REPO is the repository to read the old texts from (default REPO_ROOT). Every anchor must occur exactly once and
no old equation number may survive the renumbering; the script stops without writing anything otherwise. The plan,
interfaces and the archive index keep their own line endings."""
import re
import subprocess
import sys
from pathlib import Path

root = Path(sys.argv[1])
repo = Path(sys.argv[2]) if len(sys.argv) > 2 else root
OLD = "37a0dc5c"  # the last commit with the check's notes, before be98866f took the check out
REVERT = "be98866f"
plan = root / "notes/framework/framework_plan.md"
interfaces = root / "notes/framework/interfaces.md"
archive = root / "notes/framework/scripts_archive/README.md"

EQ = {"253": "259", "256": "286", "257": "287", "258": "288", "259": "289", "260": "290"}

NEW_INTRO = """Section 69 found two ways in which an interface changes the samples where the program cannot see it: a bad connection
that lost packets, and an interface (the E2x2) that inserted silence into its own playback. Where inserted silence
comes back on a path that is digital from end to end (a digital loop, a digital input, or an interface that inserts
silence into its capture), it arrives as exact zeros. A live analog input of 24 bits almost never gives exact zeros,
since its noise fills every sample (Section 77.4), so a run of them in a channel that carried signal is a cheap, general
sign of such a fault on any interface, with no pilot signal and no particular routing. The engine looks for these runs
on every input channel and reports them; it flags them only, and leaves the samples and the measurement as they are.

The check was first built on 13 December and taken out the same evening (commit be98866f), when it proved blind to the
E2x2's playback slips through the converters (Section 69.5): their silence comes back on the analog inputs with the
converters' noise. It is back as it was, with runs of more than 10 frames and every part it had (the user's choices),
since the long run with the playback-first flag found a fault of the other kind, one capture packet of zeros that put
exact zeros on every input at once (Section 75.16). The slip test of Section 70 counts slips over openings made for
that purpose; this check watches every measurement.
"""

SENTENCE_7516_OLD = "the capture-path kind, the only one left with the flag, is within its reach.\n"
SENTENCE_7516_NEW = ("the capture-path kind, the only one left with the flag, is within its reach. At the user's request the check\n"
                     "is back as it was (Section 77).\n")


def git_show(spec):
    return subprocess.run(["git", "--no-optional-locks", "show", spec], cwd=repo, capture_output=True, text=True,
                          encoding="utf-8", check=True).stdout.replace("\r\n", "\n")


def renumber_plan(text):
    text = re.sub(r"^## 71\.", "## 77.", text, flags=re.M)
    text = re.sub(r"^### 71\.", "### 77.", text, flags=re.M)
    text = re.sub(r"\bSections 69 and 71\b", "Sections 69 and 77", text)
    text = re.sub(r"\bSection 71\b", "Section 77", text)
    text = re.sub(r"\bTable 13([789])\b", lambda m: f"Table {169 + int(m.group(1)) - 7}", text)
    text = re.sub(r"\bFigure 17([12])\b", lambda m: f"Figure {191 + int(m.group(1))}", text)
    text = EQ_REF.sub(lambda m: m.group(1) + EQ[m.group(2)], text)
    text = text.replace("[A16, Corollary", "[A17, Corollary").replace("- [A16] Z. Šidák", "- [A17] Z. Šidák")
    return text


# An equation number as the plan writes one: in \tag{}, in parentheses (also at the start of a line), after "Eq. " or
# "Eqs. ", or after "and " in a list of equations; one pass, so that 253 -> 259 and 259 -> 289 cannot chain.
EQ_REF = re.compile(r"(\\tag\{|\(|Eqs?\. |\band )(253|25[6-9]|260)(?=[}),.;:\s]|$)")


def renumber_interfaces(text):
    text = re.sub(r"^## 33\.", "## 34.", text, flags=re.M)
    text = re.sub(r"^### 33\.", "### 34.", text, flags=re.M)
    text = re.sub(r"\bSection 33\b", "Section 34", text)
    text = re.sub(r"\bSections 69 and 71\b", "Sections 69 and 77", text)
    text = re.sub(r"\bSection 71\b", "Section 77", text)
    return text.replace("Eq. 253", "Eq. 259")


def leftover_equations(text):
    """Old equation numbers that the renumbering missed, with their context: any 253 to 260 written as an equation is
    renumbered, so none may be left; 259 is allowed only as today's number of the frames per packet."""
    left = []
    for m in re.finditer(r"(?<![\d.])(25[3-8]|260)(?!\d)", text):
        ctx = text[max(0, m.start() - 30):m.end() + 5]
        if "2^{8} = 256" not in ctx:
            left.append(ctx)
    return left


def block(text, heading_prefix):
    """The section that starts with a line beginning `heading_prefix`, up to the next `## ` heading."""
    i = text.index("\n" + heading_prefix) + 1
    j = text.find("\n## ", i + 1)
    return text[i:j + 1] if j >= 0 else text[i:]


def hunks(diff):
    """(old, new) texts of each hunk of a unified diff: context plus removed lines, context plus added lines."""
    out, old, new, inside = [], [], [], False
    for ln in diff.splitlines(keepends=True):
        if ln.startswith("@@"):
            if inside:
                out.append(("".join(old), "".join(new)))
            old, new, inside = [], [], True
        elif inside and ln.startswith(("+++", "---", "diff ", "index ")):
            continue
        elif inside and ln.startswith("+"):
            new.append(ln[1:])
        elif inside and ln.startswith("-"):
            old.append(ln[1:])
        elif inside and (ln.startswith(" ") or ln == "\n"):
            old.append(ln[1:] if ln.startswith(" ") else ln)
            new.append(ln[1:] if ln.startswith(" ") else ln)
    if inside:
        out.append(("".join(old), "".join(new)))
    return out


def eol(path):
    return "\r\n" if b"\r\n" in path.read_bytes() else "\n"


def once(text, old, what):
    if text.count(old) != 1:
        sys.exit(f"{what}: found {text.count(old)} times")


def main():
    p, f, a = (x.read_text(encoding="utf-8") for x in (plan, interfaces, archive))
    p_eol, f_eol, a_eol = eol(plan), eol(interfaces), eol(archive)
    if "\n## 77. " in p or "\n## 34. " in f:
        sys.exit("plan Section 77 or interfaces Section 34 is already there")
    old_plan = git_show(f"{OLD}:notes/framework/framework_plan.md")
    old_if = git_show(f"{OLD}:notes/framework/interfaces.md")

    # plan Section 77
    sec = renumber_plan(block(old_plan, "## 71. Runs of exact zeros"))
    head, rest = sec.split("\n", 1)
    first = rest.index("\n### 77.1 ")
    sec = head + "\n\n" + NEW_INTRO + rest[first:]
    left = leftover_equations(sec)
    if left:
        sys.exit(f"old equation numbers left in Section 77: {left}")
    longest = max(len(ln) for ln in NEW_INTRO.splitlines())
    if longest > 120:
        sys.exit(f"a line of the new paragraph has {longest} characters")
    row17 = renumber_plan(next(ln for ln in old_plan.splitlines()
                               if ln.startswith("| Runs of exact zeros on a 16-bit converter")) + "\n")
    ref_lines = old_plan.splitlines()
    k = next(i for i, ln in enumerate(ref_lines) if ln.startswith("- [A16] Z. Šidák"))
    ref = [ref_lines[k]]
    for ln in ref_lines[k + 1:]:
        if not ln.startswith("  "):
            break
        ref.append(ln)
    ref_a17 = renumber_plan("\n".join(ref) + "\n")
    a16 = next(ln for ln in p.splitlines() if ln.startswith("- [A16] "))
    a16_end = p.index("\n- [", p.index(a16) + 1) + 1
    if not p[a16_end:].startswith(("- [B", "- [C", "- [D", "- [E", "- [F", "- [G", "- [H", "- [S", "- [U")):
        sys.exit(f"after [A16] comes {p[a16_end:a16_end + 12]!r}, not the next list")
    once(p, SENTENCE_7516_OLD, "the end of Section 75.16's paragraph on the check")
    if "Šidák" in p:
        sys.exit("the plan cites Šidák already")
    p = p[:a16_end] + ref_a17 + p[a16_end:]
    t17 = p.index("*Table 17. The open decisions.*")
    t17_end = p.index("\n\n", p.index("\n|", t17) + 1) + 1
    p = p[:t17_end] + row17 + p[t17_end:]
    p = p.replace(SENTENCE_7516_OLD, SENTENCE_7516_NEW)
    p = p.rstrip("\n") + "\n\n" + sec.rstrip("\n") + "\n"

    # interfaces: the five passages, then Section 34 before the references
    diff = subprocess.run(["git", "--no-optional-locks", "diff", REVERT, f"{REVERT}~1", "--",
                           "notes/framework/interfaces.md"], cwd=repo, capture_output=True, text=True,
                          encoding="utf-8", check=True).stdout.replace("\r\n", "\n")
    applied = 0
    for old, new in hunks(diff):
        if "## 33. Runs of exact zeros" in new:
            continue
        once(f, old, f"an interfaces passage ({old.strip()[:60]!r})")
        f = f.replace(old, renumber_interfaces(new))
        applied += 1
    if applied != 5:
        sys.exit(f"{applied} interfaces passages applied, 5 expected")
    sec34 = renumber_interfaces(block(old_if, "## 33. Runs of exact zeros"))
    once(f, "\n## References\n", "the interfaces' references heading")
    f = f.replace("\n## References\n", "\n" + sec34.rstrip("\n") + "\n\n## References\n")

    # the figure scripts and the live test's record
    for name in ("fig_zero_runs.py", "fig_chance_runs.py"):
        text = renumber_plan(git_show(f"{OLD}:notes/framework/scripts_archive/e2x2_rate/{name}"))
        (root / "notes/framework/scripts_archive/e2x2_rate" / name).write_text(text, encoding="utf-8", newline="\n")
    rec = root / "notes/framework/research_records/e2x2_link/zero_runs/live_openings.txt"
    rec.parent.mkdir(parents=True, exist_ok=True)
    rec.write_text(git_show(f"{OLD}:notes/framework/research_records/e2x2_link/zero_runs/live_openings.txt"),
                   encoding="utf-8", newline="\n")

    # the archive rows
    anchor = "| `e2x2_rate/notes_zero_check_capture_event.py` |"
    once(a, anchor, "the archive row of notes_zero_check_capture_event.py")
    rows = (
        "| `e2x2_rate/zero_check_restore.py` | Brings the check for runs of exact zeros back into the engine, the "
        "gateway and the pages: the code part of the reverse of be98866f as a patch whose added lines point at plan "
        "Section 77 instead of 71, applied to the working files and the index. Arguments: the repository's root and "
        "the patch's file. | Historical |\n"
        "| `e2x2_rate/notes_zero_check_back.py` | Brings the check's notes back from commit 37a0dc5c, renumbered: plan "
        "Section 77 (from Section 71; Tables 169 to 171, Figures 192 and 193, Eqs. 286 to 290) with a first paragraph "
        "on why it is back, the row of Table 17, the reference [A17], a sentence in Section 75.16, interfaces Section "
        "34 (from 33) and the five passages elsewhere in interfaces; the figure scripts and the live test's record; "
        "these rows. Arguments: the repository's root, the repository to read from. | Historical |\n"
        "| `e2x2_rate/fig_zero_runs.py` | Figure 192 of plan Section 77: the states of the check on one input channel "
        "(flow_style.py). No arguments. | `framework_zero_runs` |\n"
        "| `e2x2_rate/fig_chance_runs.py` | Table 171 and Figure 193 of plan Section 77.4: chance runs of exact zeros on "
        "an idle input by Eqs. 286 to 289, for 16-bit converters at 48 kHz and 24-bit ones at 192 kHz. No arguments. | "
        "`framework_chance_runs` |\n"
        "| `../research_records/e2x2_link/zero_runs/` | The live test of plan Section 77.3: the console output of the "
        "five openings on the E2x2, the five analyses and the engine's events and counters as read from the reports. "
        "| Plan Section 77.3 |\n")
    j = a.index("\n", a.index(anchor)) + 1
    a = a[:j] + rows + a[j:]

    plan.write_text(p, encoding="utf-8", newline=p_eol)
    interfaces.write_text(f, encoding="utf-8", newline=f_eol)
    archive.write_text(a, encoding="utf-8", newline=a_eol)
    print(f"plan Section 77 ({sec.count(chr(10))} lines), Table 17's row, [A17] and Section 75.16's sentence; "
          f"interfaces Section 34 and {applied} passages; two figure scripts and the record; five archive rows")


if __name__ == "__main__":
    main()
