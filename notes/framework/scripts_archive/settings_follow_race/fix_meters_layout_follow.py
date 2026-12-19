"""meters.js, meters.html and meters_page_check.js: the Meters page's layout held against a stale state (race_audit.md
RACE-14, option 14-A): a layout this page sent is kept (ScmFollow, follow.js) while the gateway's state does not show it
yet, for up to 3 s, so that a state built before the gateway read it neither rebuilds the panels as they were nor lets
the next change send the old layout back. The check harness loads follow.js, gets the clock of the other harnesses,
and checks the hold. Argument: the repository root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for a, b in pairs:
        if s.count(a) != 1:
            sys.exit(f"{rel}: not found once: {a[:80]!r}")
        s = s.replace(a, b)
    p.write_bytes(s.replace("\n", eol).encode("utf-8"))
    print("edited", rel)


edit("frontend/web/meters.html", [
    ('<script src="/static/replies.js"></script>', '<script src="/static/replies.js"></script>\n<script src="/static/follow.js"></script>'),
])

edit("frontend/web/meters.js", [
    ("""let layoutKnown = null;
let applyingLayout = false;  // while applyLayout builds the panels and traces again, a save there sends nothing
function sendLayout() {
    if (layoutKnown === null || applyingLayout) return;
    const l = layoutNow(), text = canon(l);
    if (text === layoutKnown) return;
    if (send({type: "meters", layout: l})) layoutKnown = text;
}""",
     """let layoutKnown = null;
let applyingLayout = false;  // while applyLayout builds the panels and traces again, a save there sends nothing
// A layout sent here and not yet shown by a state, held against a state built before the gateway read it
// (ScmFollow, follow.js; race_audit.md, RACE-14)
const layoutFollow = ScmFollow.form();
function sendLayout() {
    if (layoutKnown === null || applyingLayout) return;
    const l = layoutNow(), text = canon(l);
    if (text === layoutKnown) return;
    if (send({type: "meters", layout: l})) {
        layoutKnown = text;
        layoutFollow.sent({layout: l});
    }
}"""),
    ("""    if (layoutKnown === null) firstState(m);
    else if (m.meters_layout && typeof m.meters_layout === "object" && canon(m.meters_layout) !== layoutKnown) {
        applyLayout(m.meters_layout);  // another page's or a preset's
        harmonicsChanged();
        sendLogTraces();
    }""",
     """    if (layoutKnown === null) firstState(m);
    else if (m.meters_layout && typeof m.meters_layout === "object" &&
             !layoutFollow.follow({layout: m.meters_layout}).length && canon(m.meters_layout) !== layoutKnown) {
        applyLayout(m.meters_layout);  // another page's or a preset's, unless a layout sent here is not shown yet
        harmonicsChanged();
        sendLogTraces();
    }"""),
    ("""        layoutKnown = null;
        globalThis.ScmHistogram?.connected();""",
     """        layoutKnown = null;
        layoutFollow.reset();
        globalThis.ScmHistogram?.connected();"""),
])

edit("frontend/checks/meters_page_check.js", [
    ('const scripts = ["display.js", "plot.js", "replies.js", "units.js", "csvtime.js", "meters.js", "histogram.js"]',
     'const scripts = ["display.js", "plot.js", "replies.js", "follow.js", "units.js", "csvtime.js", "meters.js", "histogram.js"]'),
    ("""    for (const [f, text] of scripts) vm.runInContext(text, sandbox, {filename: f});
""",
     """    for (const [f, text] of scripts) vm.runInContext(text, sandbox, {filename: f});
    // The stand-in gateway never echoes the layout the page sends, which follow.js would hold back for 3 s
    // (race_audit.md, RACE-14): the checks' states count as far apart, each reading of the clock 10 s after the last;
    // a check of the hold stops the clock by setting __followNow.
    vm.runInContext("ScmFollow.now = (() => { let t = 0; return () => globalThis.__followNow ?? (t += 10000); })();",
                    sandbox);
"""),
    ("""    check("  and not sent back (messages with a layout)", Q.sent.filter(m => m.layout).length - n0, 0, 0);
}""",
     """    check("  and not sent back (messages with a layout)", Q.sent.filter(m => m.layout).length - n0, 0, 0);
    // RACE-14 (race_audit.md): a state built before the gateway read a layout sent here does not rebuild the panels
    Q.ev("globalThis.__followNow = 1000");
    Q.byId("mt-tr-span").value = "900";
    Q.byId("mt-tr-span").fire("change");
    const sent900 = Q.sent.filter(m => m.layout).at(-1);
    Q.deliver({type: "state", status: "engine running", level: "ok", meters_layout: other, meters_interval: 0.2});
    check("RACE-14: a stale state leaves the layout just sent (1 = span 900 s kept)",
          sent900 && sent900.layout.trend.span === 900 && Q.byId("mt-tr-span").value === "900" &&
          Q.ev("trend.span") === 900 ? 1 : 0, 1, 0);
    Q.ev("globalThis.__followNow = 1000 + 3500");
    Q.deliver({type: "state", status: "engine running", level: "ok", meters_layout: other, meters_interval: 0.2});
    check("  a layout the gateway still does not show gives way to its own after 3 s (1 = span 60 s)",
          Q.ev("trend.span") === 60 ? 1 : 0, 1, 0);
    Q.ev("delete globalThis.__followNow");
}"""),
])
