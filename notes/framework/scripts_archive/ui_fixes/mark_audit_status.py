"""Mark the fix status of the UI audit's findings (notes/framework/ui_audit.md).

Each fixed or partly fixed finding gets a last line naming the commit(s) and, for a partly fixed one, what is left.
A finding without such a line is open. The statuses come from reading the code on main at 4840a72 (not renders).
Run from the repository root:  python notes/framework/scripts_archive/ui_fixes/mark_audit_status.py
"""
import re
import sys
import textwrap

PATH = "notes/framework/ui_audit.md"

# ID | F (fixed), P (partly fixed) or O (open, with a note) | commits | sentence(s) (what is left, or a note)
DATA = r"""
SWP-2|F|043a92b|
SWP-4|P|f6aa968|The rate mismatch is still appended, and the line still repeats "not reachable" while disconnected.
SWP-5|F|f6aa968|
SWP-6|P|f6aa968|`#sw-warning` still has no reserved room (it is toggled with `hidden`).
SWP-8|F|f6aa968|
SWP-10|P|f6aa968|The summary is one line with a title; "gain −" still uses U+2212.
SWP-15|P|f6aa968|The long labels may still overflow in Noto Sans.
SWP-16|P|f6aa968|The readout still repeats the curve's name.
SWP-17|P|d9df225, 043a92b|Red field errors stay after the fields are corrected.
SWP-22|F|d9df225|
SWP-23|P|d9df225|Save CSV during a sweep still writes partial points without saying so.
FLT-1|F|b12d41c, e35f8c1|The line is a fixed two-line room; it is not split into one line per side.
FLT-2|P|b12d41c|The steady-state "Running in the engine…" text stays, and the other-rate text is not in the caution colour.
FLT-4|P|b12d41c|The plain "applied: …" confirmation is still shown.
FLT-7|F|d9df225|
FLT-9|P|b12d41c|The switching `hz()` format, "edited" and the readout's place in the Magnitude heading are unchanged.
FLT-12|P|b12d41c, e35f8c1|The long labels and the corner label's width are unchanged.
FLT-14|F|023bc77|
FLT-15|F|d9df225|
FLT-16|F|d9df225|
FLT-21|P|b12d41c|`#status` is still rewritten at every state.
CAL-1|P|b12d41c|The table is not split (Section 22.5) and is still too wide.
CAL-2|P|b12d41c|The cell can still move by up to 8 em, there is no "From file…" button, and the summary is not shortened.
CAL-3|P|b12d41c, 8bf6301|The warning is still appended, and no "Calibrated at" line is always shown.
CAL-4|F|8bf6301|
CAL-6|P|e35f8c1, d9df225|The placeholder is still cut, and `#cal-files` has no title.
CAL-7|P|b12d41c|The line is still at the bottom of the side column and shows plain confirmations.
CAL-8|P|8bf6301|"Held at the level limit", "clipped" and similar warnings are still grey.
CAL-9|P|b12d41c|"Off." and the wording are unchanged, and a curve without an equaliser gets no caution.
CAL-16|F|8bf6301|The held level is not shown in the row.
CAL-17|F|8bf6301|
CAL-18|F|8bf6301|There is no "not applied" line.
CAL-19|P|8bf6301|Only the tone level is checked on the page, and refusals still name JSON keys ("output and v_dmm required").
CAL-21|F|8bf6301, d9df225|
MTR-1|P|4840a72|The clipping note, the break not held for 5 s and the cells' sideways shift are unchanged.
MTR-3|P|4840a72|The reply has no title, is never cleared and still lists the traces and the path (`save.js` unchanged).
MTR-4|P|4840a72|The message still says "(code 80)".
MTR-6|F|8bf6301|
MTR-7|P|4840a72|Only `min-width: 12em` was set; "Sound pressure (dB SPL, Pa)" probably still widens the list.
MTR-8|P|4840a72|Reset and its information icon are still separate items.
MTR-10|P|4840a72|"Saved …" is never cleared.
MTR-12|F|4840a72|
MTR-14|F|d9df225|
MTR-15|F|d9df225|
MTR-16|P|d9df225|The one-row messages stay, and only "5th (dBc)" carries the unit.
MTR-20|F|d9df225|
MTR-26|F|4840a72|
FIL-1|F|b12d41c|
FIL-2|F|023bc77|
FIL-3|P|b12d41c|The two to five lines of content are clamped, the live number is outside a box, and the rules are not behind an icon.
FIL-4|P|b12d41c|The folder is still always named.
FIL-5|P|b12d41c|The gateway's text is still long.
FIL-6|P|b12d41c|The WAV progress is still above the heading, inside the scroll, not in the row.
FIL-9|F|b12d41c|
FIL-20|F|023bc77|
FIL-28|F|023bc77|
LCK-1|F|b1cb8cf|
LCK-4|P|b1cb8cf|The line is not a form row after the time constant, and it shows no "-" while off.
LCK-5|O||Since e35f8c1 `.buttons` wraps, so the note probably drops to a new line and still moves what is below.
LCK-6|F|b1cb8cf|
LCK-10|P|b1cb8cf|The disagreement between the gateway and the engine has no line of its own.
LCK-16|P|b1cb8cf|The two wordings of the loop are unchanged.
LCK-22|F|4e29412|
LCK-24|F|b1cb8cf|
LCK-25|F|4e29412|
LCK-27|F|4e29412|
LCK-29|F|4e29412|
LCK-30|F|4e29412|
LCK-31|F|4e29412|
LCK-33|F|4e29412|
GEN-1|P|e35f8c1|The panel's width comes from the diagram; `#diag-state` has only `min-height: 32px`, with no clamp and no separate lines, so a long text still grows it and moves the Output stream box.
GEN-2|F|043a92b|
GEN-8|P|e35f8c1|The line has a title, but the text is still cut with the state last.
GEN-10|P|e35f8c1|The lines are not clamped, and `#d-pstate`'s numbers are not in boxes.
GEN-11|F|e35f8c1|
GEN-13|F|d9df225|
GEN-14|F|d9df225|
GEN-15|P|e35f8c1|`checkStale()` still empties `#pv-table`.
GEN-16|P|e35f8c1|Stale headings keep "triggered" and the bin width.
GEN-18|P|e35f8c1|The lines still wrap and grow.
GEN-20|P|d9df225|The editor can still sit over the settings dialog.
FRA-1|F|043a92b|
FRA-2|P|043a92b|The note has no reserved room (it is toggled with `hidden`), its link is made anew every time, and it names "source 7/8".
FRA-3|P|f6aa968|The appended points warning, "Cancellation requested." and "Measurement complete." remain.
FRA-4|F|043a92b|
FRA-5|F|f6aa968|
FRA-6|F|043a92b|
FRA-7|F|f6aa968|
FRA-8|P|f6aa968|The rate mismatch is still appended in the caution colour.
FRA-9|P|043a92b|The note is still toggled with `hidden`, which moves the buttons.
FRA-10|F|f6aa968|The rate mismatch is not on this line.
FRA-19|P|043a92b|Validation messages stay, and the setup bubble is rewritten at every state.
IMP-1|F|b1cb8cf|
IMP-4|P|4e29412|The gateway's messages still never clear.
IMP-7|F|b1cb8cf|
IMP-8|F|b1cb8cf|
IMP-10|F|f6aa968, b1cb8cf|
IMP-11|F|4e29412|
IMP-12|F|b1cb8cf|
IMP-13|P|b1cb8cf|Whether the icon after "where (values at …)" still moves is not checked.
IMP-16|F|b1cb8cf|
IMP-19|F|4e29412|
IMP-20|F|4e29412|
IMP-30|F|4e29412|
IMP-31|P|4e29412|The spot panel keeps its last values as live after Stop or a disconnection.
IMP-35|F|4e29412|
IMP-37|P|4e29412, 043a92b|The replies of demodulators 7 and 8 still land on the Lock-in page.
IMP-38|P|b1cb8cf|The other live lines are still rewritten.
IMP-39|P|4e29412|`impedance_plan.md` 9.1 is not updated.
MAIN-4|P|4840a72|The `showReply` lines are still toggled with `hidden`, `#spec-msg` is still above its form, the refresh note is appended, and `#src-state` has no reserved room.
MAIN-5|P|4840a72|`#avg-sum` and `#cross-sum` are unchanged.
MAIN-7|F|4840a72|
MAIN-9|P|8bf6301|The warning still sits inline in the 150 px Units cell.
MAIN-12|P|d9df225|The other texts that never clear are unchanged.
MAIN-17|P|e35f8c1|Item (a) is done (`.buttons` wraps); (b) to (e) are not.
MAIN-18|F|023bc77|
MAIN-20|P|023bc77, d9df225|The panels still vanish without a stream; the filtered marks, `#scope-y-val`, the notes' margins and the red "connecting" are unchanged.
SHR-3|F|d9df225|
SHR-4|P|8bf6301|The warning is still a third grid item, with no reserved element and no fixed width for the list.
SHR-5|P|e35f8c1, 4840a72|The reply has no title, is still long and is never cleared.
SHR-9|F|d9df225|
SHR-13|F|d9df225|
SHR-14|F|d9df225|
SHR-15|F|d9df225|
SHR-21|P|d9df225|`.fra-header { flex-wrap: wrap }` remains, and more page-only rules were added to `style.css`.
"""

OLD_INTRO = "Every finding below is open until the user\ndecides it."
NEW_INTRO = ("Each finding that has\nbeen fixed, wholly or in part, ends with a line naming the commit and what is left; a finding without such a line is\nopen (the counts are in the section after the decisions).")

SUMMARY_HEAD = "## Where the fixes stand"


def status_line(kind, shas, text):
    if kind == "F":
        s = f"**Fixed** in {shas}." + (f" {text}" if text else "")
    elif kind == "P":
        s = f"**Partly fixed** in {shas}. {text}"
    else:
        s = f"**Open.** {text}"
    return textwrap.wrap(s, width=118, initial_indent="  ", subsequent_indent="  ",
                         break_long_words=False, break_on_hyphens=False)


def main():
    rows = {}
    for line in DATA.strip().splitlines():
        fid, kind, shas, text = line.split("|", 3)
        rows[fid] = (kind, shas, text.strip())
    with open(PATH, encoding="utf-8", newline="") as f:
        src = f.read()
    eol = "\r\n" if "\r\n" in src else "\n"
    if SUMMARY_HEAD in src:
        sys.exit("already marked")
    lines = src.split(eol)
    out, i, seen, counts = [], 0, set(), {}
    id_re = re.compile(r"^- \*\*([A-Z]+-\d+)\b")
    while i < len(lines):
        m = id_re.match(lines[i])
        if not m:
            out.append(lines[i]); i += 1; continue
        fid = m.group(1)
        page = fid.split("-")[0]
        c = counts.setdefault(page, {"F": 0, "P": 0, "O": 0})
        out.append(lines[i]); i += 1
        while i < len(lines) and lines[i].startswith("  "):
            out.append(lines[i]); i += 1
        if fid in rows:
            seen.add(fid)
            kind, shas, text = rows[fid]
            c[kind] += 1
            out.extend(status_line(kind, shas, text))
        else:
            c["O"] += 1
    missing = set(rows) - seen
    if missing:
        sys.exit(f"not found in the audit: {sorted(missing)}")
    text = eol.join(out)
    if OLD_INTRO not in text:
        sys.exit("intro sentence not found")
    text = text.replace(OLD_INTRO, NEW_INTRO)
    names = {"SWP": "Sweeps", "FLT": "Filters", "CAL": "Calibration", "MTR": "Meters", "FIL": "Files and Record",
             "LCK": "Lock-in", "GEN": "Generator", "FRA": "FRA", "IMP": "Impedance", "MAIN": "Main",
             "SHR": "Shared parts"}
    tot = {"F": 0, "P": 0, "O": 0}
    para = ("The status below was read from the code on main at 4840a72 (nothing rendered), after the bug fixes and "
            "the reserved message lines; the header, the fonts, the generator's blocks and the replies by origin (the "
            "decisions above) were still to come. The audit has 288 findings; IMP-24 was never used.")
    table = [SUMMARY_HEAD, ""] + textwrap.wrap(para, width=120) + ["",
             "| Page | Fixed | Partly fixed | Open |", "|---|---|---|---|"]
    for p, n in names.items():
        c = counts[p]
        for k in tot:
            tot[k] += c[k]
        table.append(f"| {n} | {c['F']} | {c['P']} | {c['O']} |")
    table.append(f"| All | {tot['F']} | {tot['P']} | {tot['O']} |")
    table.append("")
    anchor = "## The header's status, on every page"
    text = text.replace(anchor, eol.join(table) + eol + anchor, 1)
    with open(PATH, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    print(tot, sum(tot.values()))


if __name__ == "__main__":
    main()
