"""fra_page_check.js for the FRA setup through ScmFollow (race_audit.md RACE-13 and RACE-14): follow.js loaded, a
clock whose readings lie 10 s apart (the stand-in gateway never echoes a sent field, which follow.js would otherwise
hold back for 3 s) that a check can stop (__followNow); "a changed field sends the whole setup" becomes "only the field
changed"; and the two reproductions as checks: a level typed while a state comes is sent at the blur and stays, and a
stale state neither puts back a level just sent nor lets the next change send it. Argument: the repository root.
"""
import sys
from pathlib import Path

p = Path(sys.argv[1] if len(sys.argv) > 1 else ".") / "frontend" / "checks" / "fra_page_check.js"
raw = p.read_bytes().decode("utf-8")
eol = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")

pairs = [
    ("""for (const f of ["display.js", "plot.js", "replies.js", "follow.js", "units.js", "csvtime.js", "fra_math.js", "fra_history.js", "fra.js"])
    vm.runInContext(fs.readFileSync(path.join(WEB, f), "utf8"), sandbox, {filename: f});
""",
     """for (const f of ["display.js", "plot.js", "replies.js", "follow.js", "units.js", "csvtime.js", "fra_math.js", "fra_history.js", "fra.js"])
    vm.runInContext(fs.readFileSync(path.join(WEB, f), "utf8"), sandbox, {filename: f});
// The stand-in gateway never echoes the settings the page sends, which follow.js would hold back for ScmFollow.HOLD_MS
// (race_audit.md, RACE-14): the checks' states count as far apart, each reading of the clock 10 s after the last. The
// checks of the hold itself stop the clock by setting __followNow.
vm.runInContext("ScmFollow.now = (() => { let t = 0; return () => globalThis.__followNow ?? (t += 10000); })();", sandbox);
"""),
    ("""        check("a changed field sends the whole setup with the new value (1 = yes)",
              last && last.type === "fra" && last.action === "settings" && last.settings.low_hz === 60 &&
              last.settings.method === "impulse" && last.settings.level_dbfs === -30 &&
              last.settings.gate.end_ms === 40 ? 1 : 0, 1, 0);""",
     """        check("a changed field sends that field alone, the new value (1 = low_hz 60 and nothing else)",
              last && last.type === "fra" && last.action === "settings" && last.settings.low_hz === 60 &&
              Object.keys(last.settings).length === 1 ? 1 : 0, 1, 0);"""),
    ("""        check("a level set elsewhere comes into the field (dBFS)", Number($("level").value), -12.5, 1e-9);
""",
     """        check("a level set elsewhere comes into the field (dBFS)", Number($("level").value), -12.5, 1e-9);
        // RACE-13 (race_audit.md): a value typed with the focus while a state comes is sent when the field is left
        const settled = () => withKept({low_hz: 60, high_hz: 17000, level_dbfs: -12.5});
        deliver(settled());
        sandbox.document.activeElement = $("level");
        $("level").value = "-20";
        $("level").dispatch("input");
        deliver(settled());  // a state while the value is being typed
        sandbox.document.activeElement = null;
        let n = sock.sent.length;
        $("form").dispatch("change", {target: $("level")});
        let sent = sock.sent.slice(n).filter(m => m.type === "fra" && m.action === "settings");
        check("RACE-13: a level typed while a state comes is sent when the field is left (1 = -20 dBFS, alone)",
              sent.length === 1 && sent[0].settings.level_dbfs === -20 && Object.keys(sent[0].settings).length === 1 ?
              1 : 0, 1, 0);
        deliver(withKept({low_hz: 60, high_hz: 17000, level_dbfs: -20}));  // the gateway's next state holds it
        check("  and stays once the gateway holds it (dBFS)", Number($("level").value), -20, 1e-9);
        // RACE-14: a state built before the gateway read the change neither puts the old level back nor lets the next
        // change send it; past ScmFollow.HOLD_MS the gateway's value wins again
        sandbox.__followNow = 1000;
        $("level").value = "-18";
        $("level").dispatch("input");
        $("form").dispatch("change", {target: $("level")});
        deliver(withKept({low_hz: 60, high_hz: 17000, level_dbfs: -20}));  // built before the gateway read -18
        check("RACE-14: a stale state leaves the level just sent in the field (dBFS)", Number($("level").value), -18, 1e-9);
        $("points").value = "40";
        n = sock.sent.length;
        $("form").dispatch("change", {target: $("points")});
        sent = sock.sent.slice(n).filter(m => m.type === "fra" && m.action === "settings");
        check("  the next change sends only its own field (1 = points 40, no level)",
              sent.length === 1 && sent[0].settings.points === 40 && !("level_dbfs" in sent[0].settings) ? 1 : 0, 1, 0);
        deliver(withKept({low_hz: 60, high_hz: 17000, level_dbfs: -18, points: 40}));  // the gateway shows both
        sandbox.__followNow = 1000 + 3500;
        deliver(withKept({low_hz: 60, high_hz: 17000, level_dbfs: -16, points: 40}));  // later set elsewhere
        check("  once the gateway has shown it, a later value from elsewhere comes in (dBFS)", Number($("level").value),
              -16, 1e-9);
        $("level").value = "-14";
        $("level").dispatch("input");
        $("form").dispatch("change", {target: $("level")});
        sandbox.__followNow = 4500 + 3100;  // the gateway never shows -14: after 3 s its value wins
        deliver(withKept({low_hz: 60, high_hz: 17000, level_dbfs: -16, points: 40}));
        check("  a sent value the gateway never shows gives way to its value after 3 s (dBFS)", Number($("level").value),
              -16, 1e-9);
        delete sandbox.__followNow;
"""),
]
for a, b in pairs:
    if s.count(a) != 1:
        sys.exit("not found once: " + a[:80])
    s = s.replace(a, b)
p.write_bytes(s.replace("\n", eol).encode("utf-8"))
print("edited")
