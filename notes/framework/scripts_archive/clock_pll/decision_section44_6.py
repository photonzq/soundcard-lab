"""Plan Section 44.6 and Table 29: the user set the two-device rate correction aside for now. The Lock-in page already
records each PLL's frequency (Section 92.5), from which Eq. 429 gives the rate difference, and a correction applied after
the measurement is post-processing, which the user keeps out of this program. Section 44.6's last sentence becomes the
decision; Table 29's row keeps its status (set aside for now, not dropped) and names the decision; and the index row.
Argument: the repository root."""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
plan = root / "notes/framework/framework_plan.md"
t = plan.read_text(encoding="utf-8")
pairs = [
    ("level, the loop's bandwidth, and whether to steer the reference or resample the capture are the design's open choices.\n"
     "Nothing is designed or built yet.\n",
     "level, the loop's bandwidth, and whether to steer the reference or resample the capture would be the design's open\n"
     "choices.\n"
     "\n"
     "**Set aside for now, by the user's decision.** The Lock-in page already records each PLL's frequency against time\n"
     "(Section 92.5), so Eq. (429) gives $\\delta(t)$ from a recording wherever a measurement needs it. A correction applied\n"
     "after the measurement, the way REW corrects its impulse responses, is post-processing, and the user keeps\n"
     "post-processing out of this program. Nothing is designed or built.\n"),
    ("| Clock-drift correction between two devices | Partly Daqarta, a fixed duplex delay [M5, dw_0udd]; REW [M6, "
     "analysis.html] | To build | The recorded reference of Figure 12 |",
     "| Clock-drift correction between two devices | Partly Daqarta, a fixed duplex delay [M5, dw_0udd]; REW [M6, "
     "analysis.html] | To build | The recorded reference of Figure 12; set aside for now by the user, since the PLLs' "
     "recorded frequency gives the rate difference (Section 92.5, Eq. 429) and a correction after the measurement is "
     "post-processing, which the user keeps out of this program (Section 44.6) |"),
]
for old, new in pairs:
    assert t.count(old) == 1, old[:70]
    t = t.replace(old, new)
plan.write_text(t, encoding="utf-8")

readme = root / "notes/framework/scripts_archive/README.md"
r = readme.read_text(encoding="utf-8")
anchor = "| `clock_pll/commit_section44_6.py` |"
assert r.count(anchor) == 1 and "decision_section44_6.py" not in r
end = r.index("\n", r.index(anchor)) + 1
r = r[:end] + ("| `clock_pll/decision_section44_6.py` | Section 44.6's closing paragraph and Table 29's row: set aside for now "
               "by the user. Argument: the repository root. | Historical |\n"
               "| `clock_pll/commit_decision44_6.py` | The commit of that change through a temporary index. | Historical |\n") + r[end:]
readme.write_text(r, encoding="utf-8")
print("Section 44.6 and Table 29 updated")
