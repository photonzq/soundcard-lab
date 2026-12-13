"""Adds to frontend/checks/impedance_page_check.js the checks of the Impedance page's Start saving / Stop saving button
(plan Section 57): disabled without the lock-in's history on disk, its label following the state's
lockin.history_recording, and a click sending {type: "lockin", history_record} with the opposite. Run once from the
repository's root."""
from pathlib import Path

p = Path("frontend/checks/impedance_page_check.js")
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
anchor = "// IMP-31: a result with no frequencies clears old cursor readouts\n"
assert s.count(anchor) == 1
block = '''// plan Section 57: Start saving / Stop saving on the Spot panel drives the lock-in's recording on disk
deliver(stateMsg({spotOn: true}));
check("saving: the button disabled without the lock-in's history on disk (1 = yes)", $("spot-rec").disabled ? 1 : 0, 1, 0);
const recState = rec => Object.assign(stateMsg({spotOn: true}), {lockin: {history_recording: rec, history_kept: 0}});
deliver(recState(false));
check("saving off: the button enabled (1 = yes)", $("spot-rec").disabled ? 0 : 1, 1, 0);
checkText("saving off: its label", $("spot-rec").textContent, "Start saving");
socket.sent.length = 0;
$("spot-rec").click();
checkText("saving off: a click asks the lock-in to save", JSON.stringify(socket.sent),
          JSON.stringify([{type: "lockin", history_record: true}]));
deliver(recState(true));
checkText("saving on: its label", $("spot-rec").textContent, "Stop saving");
socket.sent.length = 0;
$("spot-rec").click();
checkText("saving on: a click asks the lock-in to stop", JSON.stringify(socket.sent),
          JSON.stringify([{type: "lockin", history_record: false}]));
'''
s = s.replace(anchor, block + anchor)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("patched", p)
