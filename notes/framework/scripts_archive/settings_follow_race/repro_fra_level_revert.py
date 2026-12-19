"""Reproduces the FRA page's silent revert of a typed setting (race_audit.md, RACE-13 and RACE-14) in the page's own
check harness, without an engine, a gateway or a browser: a copy of frontend/checks/fra_page_check.js, its pages'
folder made absolute, with two scenarios inserted after its setup checks, run by node from the output folder.
  1. A value typed into the level field while it has the focus, a state message arriving while it is typed (the
     gateway sends one at least once a second), then the blur's change: is the new level sent, and what does the field
     show after the next state?
  2. The level sent, then a state the gateway had sent before it read the message (the old level), then another field
     changed: what level does that field's message carry?
Prints the messages and values seen; checks nothing. Arguments: the repository root, an output folder.
"""
import subprocess
import sys
from pathlib import Path

root = Path(sys.argv[1]).resolve()
out = Path(sys.argv[2]).resolve()
src = (root / "frontend" / "checks" / "fra_page_check.js").read_text(encoding="utf-8")

web_line = 'const WEB = path.join(__dirname, "..", "web");'
if src.count(web_line) != 1:
    sys.exit("the WEB line was not found once")
src = src.replace(web_line, "const WEB = " + repr(str(root / "frontend" / "web")).replace("\\\\", "/") + ";")

anchor = """        check("a level set elsewhere comes into the field (dBFS)", Number($("level").value), -12.5, 1e-9);
"""
REPRO = r"""
        // ---- REPRO 1: typed with the focus, a state while typing, then the blur's change ----
        {
            const s = sockets[sockets.length - 1], settled = () => withKept({low_hz: 60, level_dbfs: -12.5});
            deliver(settled());
            sandbox.document.activeElement = $("level");
            $("level").value = "-20";
            $("level").dispatch("input");
            deliver(settled());  // a state while the value is being typed (at least one a second)
            sandbox.document.activeElement = null;
            const n = s.sent.length;
            $("form").dispatch("change", {target: $("level")});  // the blur
            const sent = s.sent.slice(n).filter(m => m.type === "fra" && m.action === "settings");
            console.log("REPRO1 settings messages sent at the blur:", sent.length,
                        JSON.stringify(sent.map(m => m.settings.level_dbfs)));
            deliver(settled());  // the next state, from a gateway that never received -20
            console.log("REPRO1 the level field after the next state:", $("level").value);
        }
        // ---- REPRO 2: sent, a stale state in flight, then another field changed ----
        {
            const s = sockets[sockets.length - 1], old = () => withKept({low_hz: 60, level_dbfs: -12.5});
            deliver(old());
            $("level").value = "-18";
            $("level").dispatch("input");
            let n = s.sent.length;
            $("form").dispatch("change", {target: $("level")});
            const first = s.sent.slice(n).filter(m => m.type === "fra" && m.action === "settings");
            console.log("REPRO2 the level sent:", JSON.stringify(first.map(m => m.settings.level_dbfs)));
            deliver(old());  // a state the gateway sent before it read the message above
            console.log("REPRO2 the level field after the stale state:", $("level").value);
            $("points").value = "40";
            n = s.sent.length;
            $("form").dispatch("change", {target: $("points")});
            const second = s.sent.slice(n).filter(m => m.type === "fra" && m.action === "settings");
            console.log("REPRO2 points changed next; that message's level_dbfs:",
                        JSON.stringify(second.map(m => m.settings.level_dbfs)));
        }
"""
if src.count(anchor) != 1:
    sys.exit("the anchor was not found once")
src = src.replace(anchor, anchor + REPRO)
copy = out / "fra_repro.js"
copy.write_text(src, encoding="utf-8")
r = subprocess.run(["node", str(copy)], capture_output=True, text=True, encoding="utf-8")
for line in (r.stdout + r.stderr).splitlines():
    if line.startswith("REPRO") or "Error" in line:
        print(line)
