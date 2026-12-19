"""sweeps_page_check.js for the Sweeps setup through ScmFollow (race_audit.md RACE-13 and RACE-14): follow.js loaded,
the same clock as fra_page_check (readings 10 s apart, __followNow stops it); "a changed field sends the whole setup"
becomes "only the field changed"; and RACE-13's reproduction as a check (a Settle typed while a state comes is sent at
the blur and stays) with RACE-14's (a stale state leaves a Settle just sent). Argument: the repository root.
"""
import sys
from pathlib import Path

p = Path(sys.argv[1] if len(sys.argv) > 1 else ".") / "frontend" / "checks" / "sweeps_page_check.js"
raw = p.read_bytes().decode("utf-8")
eol = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")

pairs = [
    ('const scripts = ["display.js", "plot.js", "replies.js", "units.js", "csvtime.js", "fra_math.js", "sweeps.js"]',
     'const scripts = ["display.js", "plot.js", "replies.js", "follow.js", "units.js", "csvtime.js", "fra_math.js", "sweeps.js"]'),
    ("""    for (const [f, text] of scripts) vm.runInContext(text, sandbox, {filename: f});
""",
     """    for (const [f, text] of scripts) vm.runInContext(text, sandbox, {filename: f});
    // The stand-in gateway never echoes the setup the page sends, which follow.js would hold back for 3 s
    // (race_audit.md, RACE-14): the checks' states count as far apart, each reading of the clock 10 s after the last;
    // a check of the hold stops the clock by setting __followNow.
    vm.runInContext("ScmFollow.now = (() => { let t = 0; return () => globalThis.__followNow ?? (t += 10000); })();",
                    sandbox);
"""),
    ("""    T.set("sw-dwell", "650");
    const after = T.last("sweep");
    yes("a changed field sends the whole setup with it (dwell 650 ms, response 2)",
        after && after.action === "settings" && after.settings.dwell_ms === 650 && after.settings.response === 1 &&
        after.settings.stops.thdn_db.on === true);""",
     """    T.set("sw-dwell", "650");
    const after = T.last("sweep");
    yes("a changed field sends that field alone (dwell 650 ms and nothing else)",
        after && after.action === "settings" && after.settings.dwell_ms === 650 &&
        Object.keys(after.settings).length === 1);
    // RACE-13 (race_audit.md): a Settle typed with the focus while a state comes is sent when the field is left
    const keptR = Object.assign({}, kept, {dwell_ms: 650});
    T.deliver(state({sweep_settings: keptR}));
    T.ev("document.activeElement = document.getElementById('sw-settle')");
    T.byId("sw-settle").value = "300";
    T.deliver(state({sweep_settings: keptR}));  // a state while the value is being typed
    T.ev("document.activeElement = null");
    let n = T.sent.length;
    T.byId("sw-settle").fire("change");
    let sent = T.sent.slice(n).filter(m => m.type === "sweep" && m.action === "settings");
    yes("RACE-13: a Settle typed while a state comes is sent when the field is left (300 ms, alone)",
        sent.length === 1 && sent[0].settings.settle_ms === 300 && Object.keys(sent[0].settings).length === 1);
    T.deliver(state({sweep_settings: Object.assign({}, keptR, {settle_ms: 300})}));
    yes("  and stays once the gateway holds it (300 ms)", T.byId("sw-settle").value === "300");
    // RACE-14: a state built before the gateway read a change does not put the old value back
    T.ev("globalThis.__followNow = 1000");
    T.set("sw-settle", "350");
    T.deliver(state({sweep_settings: Object.assign({}, keptR, {settle_ms: 300})}));  // built before it read 350
    yes("RACE-14: a stale state leaves a Settle just sent in the field (350 ms)", T.byId("sw-settle").value === "350");
    n = T.sent.length;
    T.set("sw-dwell", "700");
    sent = T.sent.slice(n).filter(m => m.type === "sweep" && m.action === "settings");
    yes("  the next change sends only its own field (dwell 700 ms, no Settle)",
        sent.length === 1 && sent[0].settings.dwell_ms === 700 && !("settle_ms" in sent[0].settings));
    T.ev("delete globalThis.__followNow");"""),
]
for a, b in pairs:
    if s.count(a) != 1:
        sys.exit("not found once: " + a[:80])
    s = s.replace(a, b)
p.write_bytes(s.replace("\n", eol).encode("utf-8"))
print("edited")
