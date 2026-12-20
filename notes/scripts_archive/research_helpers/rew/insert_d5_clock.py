"""Adds to research_records/rew_findings.md, Section D.5, how REW's clock adjustment is found and applied (the
developer's statements, then my analysis with Eqs. 1 to 4 and Figure 1, from d5_clock_mechanism.md beside this script),
the sources S28 to S31, an unknown in Section H, and the scripts index's rows. Argument: the notes folder."""
import pathlib
import sys

notes = pathlib.Path(sys.argv[1])
here = pathlib.Path(__file__).resolve().parent
p = notes / "research_records/rew_findings.md"
t = p.read_text(encoding="utf-8")
crlf = "\r\n" in t
t = t.replace("\r\n", "\n")
assert "S28**" not in t and "rew_clock_drift.png" not in t and "\\tag{1}" not in t

anchor = "\n### D.6 Other I/O details\n"
assert t.count(anchor) == 1
block = (here / "d5_clock_mechanism.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n")
t = t.replace(anchor, "\n" + block + "\n" + anchor)

h_old = "13. **What is behind the SPL meter's \"IEC class 0\" claim.** No conformance test is cited.\n"
assert t.count(h_old) == 1
t = t.replace(h_old, h_old + "14. **The clock adjustment's estimator and how it is applied.** Section D.5 gives the developer's statements and my "
                     "reading of them (Eqs. 1 to 4); the method itself is not published.\n")

s_anchor = t.index("- **S27** ")
s_end = t.index("\n", s_anchor) + 1
sources = (
    "- **S28** AV Nirvana, \"V5.20 beta 14\" (developer's release notes, 7 Jul 2019, post 38912; read 19 Dec 2026), "
    "https://www.avnirvana.com/threads/v5-20-beta-14.4881/post-38912 — read online, not saved\n"
    "- **S29** AV Nirvana, \"Impulse \"chirp x 2 ?\" (developer posts 86602, 86606, 86617 and 86619, 21 Dec 2022; read "
    "19 Dec 2026), https://www.avnirvana.com/threads/impulse-chirp-x-2.11479/ — read online, not saved\n"
    "- **S30** AV Nirvana, \"Error message: The timing reference signal at the end of the sweep could not be detected, "
    "clock adjustment can not be applied\" (developer posts 83699 of 7 Oct 2022 and 91362 of 6 May 2023; read 19 Dec "
    "2026), https://www.avnirvana.com/threads/error-message-the-timing-reference-signal-at-the-end-of-the-sweep-could-not-"
    "be-detected-clock-adjustment-can-not-be-applied.11096/ — read online, not saved\n"
    "- **S31** AV Nirvana, \"Frequency mismatch\" (developer, 19 May 2021, post 67022; read 19 Dec 2026), "
    "https://www.avnirvana.com/threads/frequency-mismatch.8726/post-67022 — read online, not saved\n")
t = t[:s_end] + sources + t[s_end:]
if crlf:
    t = t.replace("\n", "\r\n")
p.write_bytes(t.encode("utf-8"))

r = notes / "scripts_archive/README.md"
u = r.read_text(encoding="utf-8")
crlf_r = "\r\n" in u
u = u.replace("\r\n", "\n")
row_anchor = u.index("| `research_helpers/<topic>/` |")
row_end = u.index("\n", row_anchor) + 1
rows = ("| `fig_rew_clock_drift.py` | rew_findings.md, Section D.5: the numbers of Eqs. 1 to 4 (the delay a clock difference "
        "puts on a log sweep, the two estimates, a high-pass's bias, a lost buffer's apparent ppm) and Figure 1, "
        "`../figures/rew_clock_drift.png`; the PDF goes to a folder given as argument, not kept in git. |\n"
        "| `research_helpers/rew/d5_clock_mechanism.md` | The text added to rew_findings.md, Section D.5. Historical. |\n"
        "| `research_helpers/rew/insert_d5_clock.py` | Added that text, the sources S28 to S31, an unknown in Section H and "
        "these rows. Historical. |\n"
        "| `research_helpers/rew/commit_d5_clock.py` | Committed them through a temporary index. Historical. |\n")
u = u[:row_end] + rows + u[row_end:]
if crlf_r:
    u = u.replace("\n", "\r\n")
r.write_bytes(u.encode("utf-8"))
print("rew_findings.md D.5, H and I extended; index rows added")
