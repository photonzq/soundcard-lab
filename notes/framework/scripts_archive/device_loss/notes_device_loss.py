"""The notes of a lost audio device (framework_plan.md, Section 61; interfaces.md, Section 8.12).

framework_plan.md: Section 61 from section61.md beside this script, before the References. interfaces.md: codes 60
and 64 also reopen a lost stream, and a new Section 8.12 after 8.11 with the contract. The code's comments and the
scripts of this change, written while the section was to be 58, name Section 61 (main's Section 58 is another's).

Run from the repository's root:  python notes/framework/scripts_archive/device_loss/notes_device_loss.py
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
if "## 61. " not in text:
    section = (HERE / "section61.md").read_text(encoding="utf-8").strip("\n").replace("\n", nl)
    anchor = nl + "## References" + nl
    assert text.count(anchor) == 1
    plan.write_bytes(text.replace(anchor, nl + section + nl + anchor, 1).encode("utf-8"))
    print("Section 61 inserted")

SECTION_812 = """### 8.12 A lost audio device

When the input's or the output's device is lost (unplugged; WASAPI's `AUDCLNT_E_DEVICE_INVALIDATED`, ALSA's
`-ENODEV`) or its stream fails while the engine runs, the engine keeps running (framework_plan.md, Section 61). It
writes the event `EV_DEVICE_LOST` (or the stream's error) as before, joins the stream's thread and leaves the stream's
slot open in the state `ST_DEVICE_LOST` ("device lost" in the state message's `input.state` or `output.state`) or
`ST_ERROR` ("error"). The stream's mapping, the results mapping and the live processing stay as they were, so every
result, download, snapshot and log keeps answering with what the engine had. A running FRA is cancelled; after a lost
output the tones and sources stop, and the codes that play something (tone, sources, generator filters, controller,
FRA) are refused with "output device disconnected", the FRA also with "input device disconnected" (a command's reply
holds 31 characters).
Codes 60 and 64 reopen the lost stream, the lost endpoint unless `text` names another; a reopened input replaces the
results kept with new ones.

The gateway's status, which every page shows in its header, is then at the level `error` and names the device: "the
input device was disconnected (<device>)", "the output device was disconnected (<device>)", or "the input and output
devices were disconnected (<input>; <output>)", and "the input stream failed (<device>)" for an error; `status_detail`
says that the engine keeps running with the results it had and that the device comes back with Reopen. It comes before
the input's other conditions. The main page's Input and Output panels and the Generator page's output have a Reopen
button beside "Refresh the device list", enabled only while that stream is "device lost" or "error": the input's asks
first (the results kept are replaced) and sends `{type: "input", action: <the mode shown>}` with no device; the
output's sends `{type: "output", mode: <the mode shown>, device: ""}`.

For checks, the environment variable `SCM_TEST_DEVICE_LOSS=input:S` or `output:S` makes the engine end that stream S
seconds after its start as a lost device would (the thread stopped, `EV_DEVICE_LOST` written, the loop's end
`LOOP_DEVICE_LOST`); `frontend/checks/device_loss_live_check.py` uses it.

"""

ifc = NOTES / "interfaces.md"
edit(ifc, [
    ("""| `results[0]`: the input's new stream slot | Closes the input and opens it again as asked; if that fails, opens it as it was (`result_code` 6).""",
     """| `results[0]`: the input's new stream slot | Closes the input and opens it again as asked; if that fails, opens it as it was (`result_code` 6). It also reopens an input whose device was lost or whose stream failed (Section 8.12), on the lost endpoint unless `text` names another."""),
    ("""Closes the output and opens it again as asked, with the generator made again for its channels and rate, so every tone and source stops; if that fails, opens it as it was (`result_code` 6) |""",
     """Closes the output and opens it again as asked, with the generator made again for its channels and rate, so every tone and source stops; if that fails, opens it as it was (`result_code` 6). It also reopens an output whose device was lost or whose stream failed (Section 8.12), on the lost endpoint unless `text` names another |"""),
])
s = ifc.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in s else "\n"
if "### 8.12 " not in s:
    anchor = nl + "## 9. "
    assert s.count(anchor) == 1
    s = s.replace(anchor, nl + SECTION_812.replace("\n", nl) + "## 9. ", 1)
    ifc.write_bytes(s.encode("utf-8"))
    print("interfaces Section 8.12 inserted")

# the comments and scripts of this change: Section 61, and interfaces 8.12 in the live check
for rel in ["engine/apps/engine_main.cpp", "gateway/src/gw_core.cpp", "frontend/web/app.js", "frontend/web/generator.js",
            "frontend/checks/page_logic_check.js", "frontend/checks/generator_page_check.js",
            "frontend/checks/device_loss_live_check.py",
            "notes/framework/scripts_archive/device_loss/engine_device_loss.py",
            "notes/framework/scripts_archive/device_loss/page_device_loss.py"]:
    p = ROOT / rel
    t = p.read_bytes().decode("utf-8")
    u = t.replace("plan Section 58", "plan Section 61").replace("framework_plan.md, Section 58", "framework_plan.md, Section 61")
    if rel.endswith("device_loss_live_check.py"):
        u = u.replace("interfaces.md, Section 8.3)", "interfaces.md, Section 8.12)")
    if u != t:
        p.write_bytes(u.encode("utf-8"))
        print("Section 61 in", rel)
