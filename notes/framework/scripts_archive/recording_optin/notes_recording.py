"""The notes of saving to disk as the user's choice (framework_plan.md, Section 56).

framework_plan.md: Section 56 from section56.md beside this script, before the References; a sentence in Sections 54.2
and 55.3 that the files are written only while saving is on. interfaces.md: history_record and log_record in the
page messages, history_recording and history_recent in the lock-in's state, and the saving switch in Sections 8.2 and
19.5.

Run from the repository's root:  python notes/framework/scripts_archive/recording_optin/notes_recording.py
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
NOTES = HERE.parents[1]


def edit(path, pairs):
    s = path.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, new in pairs:
        old, new = old.replace("\n", nl), new.replace("\n", nl)
        assert s.count(old) == 1, (path.name, old[:90])
        s = s.replace(old, new)
    path.write_bytes(s.encode("utf-8"))
    print("edited", path.name)


plan = NOTES / "framework_plan.md"
text = plan.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in text else "\n"
if "## 56. " not in text:
    section = (HERE / "section56.md").read_text(encoding="utf-8").strip("\n").replace("\n", nl)
    anchor = nl + "## References" + nl
    assert text.count(anchor) == 1
    plan.write_bytes(text.replace(anchor, nl + section + nl + anchor, 1).encode("utf-8"))
    print("Section 56 inserted")
edit(plan, [
    ("The gateway program writes the history to segment files",
     "Once the page has started saving (Section 56; off when the gateway starts), the gateway program writes the history\nto segment files"),
    ("The gateway writes the log to segment files",
     "Once the page has started saving (Section 56; off when the gateway starts), the gateway writes the log to segment\nfiles"),
])

ifc = NOTES / "interfaces.md"
edit(ifc, [
    ("""`history_clear` (true: delete the history behind Save CSV""",
     """`history_record` (true or false: the page's Start saving or Stop saving, the history written to disk or not; off when the gateway starts; framework_plan.md, Section 56); `history_clear` (true: delete the history behind Save CSV"""),
    ("""`log_clear` (true: delete the log), Section 19.5.""",
     """`log_clear` (true: delete the log) or `log_record` (true or false: Start saving or Stop saving, off when the gateway starts), Section 19.5."""),
    ("""`history_error` (with the history on disk:""",
     """`history_recording` (with the history on disk: whether the gateway is saving it), `history_recent` (with the history on disk: the frames of the memory ring, which Save CSV gives while nothing is recorded), `history_error` (with the history on disk:"""),
    ("""- **The lock-in history on disk** (framework_plan.md, Section 54; `gateway/src/lockin_disk.h`). The gateway program
  also writes the same frames""",
     """- **The lock-in history on disk** (framework_plan.md, Sections 54 and 56; `gateway/src/lockin_disk.h`). Once a page
  has started saving (`history_record` true; off when the gateway starts), the gateway program also writes the same
  frames"""),
    ("""  columns `X1_V`, `Y1_V`, … of $(X + jY)\\,h$ in V rms follow, and the whole trace is then written in full digits.""",
     """  columns `X1_V`, `Y1_V`, … of $(X + jY)\\,h$ in V rms follow, and the whole trace is then written in full digits.
  Stop saving (`history_record` false) writes what was gathered and keeps the files for Save CSV; Start saving again
  continues them, with a gap; while nothing is recorded, Save CSV gives the memory ring's last 10 minutes."""),
    ("""`error` (why it is not being written, or empty).""",
     """`error` (why it is not being written, or empty) and `recording`. Nothing is written until a page sends
`log_record` true (Start saving; off when the gateway starts, framework_plan.md, Section 56); Stop saving keeps the
files for Save CSV, and Start saving again continues them, with a gap in the times. While the log holds nothing, the
page's Save CSV writes the hour the page holds."""),
])
