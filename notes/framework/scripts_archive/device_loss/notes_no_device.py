"""The notes of an engine without an audio device (framework_plan.md, Section 62; interfaces.md, Section 8.12).

framework_plan.md: Section 62 from section62.md beside this script, before the References; Section 61's sentence on
what Reopen sends, now the device selected. interfaces.md: codes 60 and 64 also open a stream when none is open;
Section 8.12's buttons send the device selected, and a paragraph on an engine without a device.

Run from the repository's root:  python notes/framework/scripts_archive/device_loss/notes_no_device.py
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
NOTES = ROOT / "notes" / "framework"


def edit(path, pairs):
    s = path.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, new in pairs:
        old, new = old.replace("\n", nl), new.replace("\n", nl)
        assert s.count(old) == 1, (path.name, old[:90])
        s = s.replace(old, new)
    path.write_bytes(s.encode("utf-8"))
    print("edited", path.relative_to(ROOT))


plan = NOTES / "framework_plan.md"
text = plan.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in text else "\n"
if "## 62. " not in text:
    section = (HERE / "section62.md").read_text(encoding="utf-8").strip("\n").replace("\n", nl)
    anchor = nl + "## References" + nl
    assert text.count(anchor) == 1
    plan.write_bytes(text.replace(anchor, nl + section + nl + anchor, 1).encode("utf-8"))
    print("Section 62 inserted")
edit(plan, [
    ("""enabled only while that stream is lost or failed. It sends the stream in the mode shown on the same device (the page's
device list cannot do that: the lost device is still the one selected, so choosing it again changes nothing). The
input's Reopen first asks, since the results kept since the loss are replaced: "save what you need first".""",
     """enabled only while that stream is lost or failed. It sends the device selected in the Device list, the lost one
unless another is chosen, in the mode shown (the list alone cannot reopen it: the lost device is still the one
selected, so choosing it again changes nothing). The input's Reopen first asks, since the results kept since the loss
are replaced: "save what you need first". Section 62 extends the button to a stream that is not open at all."""),
    ("""*Figure 159. A stream and its device: a lost device leaves the stream's slot open in "device lost" with every result
kept and the engine running; Reopen (codes 60 and 64) opens the device again, and only a reopened input replaces the
results kept.*""",
     """*Figure 159. A stream and its device: a lost device leaves the stream's slot open in "device lost" with every result
kept and the engine running; Reopen (codes 60 and 64) opens the device again, and only a reopened input replaces the
results kept. An engine without a device (started without one, Section 62) opens one from the Device list or with
Open.*"""),
])

ifc = NOTES / "interfaces.md"
edit(ifc, [
    ("""It also reopens an input whose device was lost or whose stream failed (Section 8.12), on the lost endpoint unless `text` names another.""",
     """It also reopens an input whose device was lost or whose stream failed (Section 8.12), on the lost endpoint unless `text` names another, and opens an input when none is open, on the endpoint named or the default (answering as a reopen, or "open failed; no input")."""),
    ("""It also reopens an output whose device was lost or whose stream failed (Section 8.12), on the lost endpoint unless `text` names another |""",
     """It also reopens an output whose device was lost or whose stream failed (Section 8.12), on the lost endpoint unless `text` names another, and opens an output when none is open, on the endpoint named or the default (answering as a reopen, or "open failed; no output") |"""),
    ("""button beside "Refresh the device list", enabled only while that stream is "device lost" or "error": the input's asks
first (the results kept are replaced) and sends `{type: "input", action: <the mode shown>}` with no device; the
output's sends `{type: "output", mode: <the mode shown>, device: ""}`.""",
     """button beside "Refresh the device list", enabled while that stream is "device lost" or "error" (it reads "Reopen")
and while no such stream is open and the device list holds one (it reads "Open"); its width stays one. It sends the
device selected in the Device list with its mode, as choosing it does: `{type: "input", action, device}` and
`{type: "output", mode, device}`; after a loss the input's asks first, since the results kept are replaced.

An engine whose endpoint is missing at the start (the interface unplugged, an index that names none) says so and runs
on without that stream (framework_plan.md, Section 62); codes 60 and 64 open one later. While no input is open, the
gateway's status reads "no input device open" (level `warning`), its `status_detail` saying to plug the device in,
refresh the device list and choose it in the main page's Input panel."""),
])
