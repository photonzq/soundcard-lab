"""Reproduces the same silent revert (race_audit.md, RACE-13) on the two other pages whose forms follow the gateway
with the same code: the Sweeps page's setup (sweeps.js, followSetup and setupSent) and the main page's spectrum views
(app.js, followView and viewSent). Copies of frontend/checks/sweeps_page_check.js and page_logic_check.js, their
pages' folder made absolute, each with one scenario inserted after its setup checks: a value typed into a field that
has the focus, a state while it is typed, then the blur's change; it prints how many settings messages the blur sent
and what the field shows after the next state. Checks nothing. Arguments: the repository root, an output folder.
"""
import subprocess
import sys
from pathlib import Path

root = Path(sys.argv[1]).resolve()
out = Path(sys.argv[2]).resolve()
web = repr(str(root / "frontend" / "web")).replace("\\\\", "/")


def run(name, anchor, block):
    src = (root / "frontend" / "checks" / name).read_text(encoding="utf-8")
    line = 'const WEB = path.join(__dirname, "..", "web");'
    if src.count(line) != 1 or src.count(anchor) != 1:
        sys.exit(name + ": an anchor was not found once")
    src = src.replace(line, "const WEB = " + web + ";").replace(anchor, anchor + block)
    copy = out / ("repro_" + name)
    copy.write_text(src, encoding="utf-8")
    r = subprocess.run(["node", str(copy)], capture_output=True, text=True, encoding="utf-8")
    for ln in (r.stdout + r.stderr).splitlines():
        if ln.startswith("REPRO") or "Error" in ln:
            print(ln)


run("sweeps_page_check.js",
    """        after.settings.stops.thdn_db.on === true);
""",
    r"""    {
        const keptR = Object.assign({}, kept, {dwell_ms: 650});
        T.deliver(state({sweep_settings: keptR}));
        T.ev("document.activeElement = document.getElementById('sw-settle')");
        T.byId("sw-settle").value = "300";
        T.deliver(state({sweep_settings: keptR}));  // a state while the value is being typed
        T.ev("document.activeElement = null");
        const n = T.sent.length;
        T.byId("sw-settle").fire("change");  // the blur
        console.log("REPRO4 Sweeps: settings messages sent at the blur:",
                    T.sent.slice(n).filter(m => m.type === "sweep" && m.action === "settings").length);
        T.deliver(state({sweep_settings: keptR}));
        console.log("REPRO4 Sweeps: Settle after the next state:", T.byId("sw-settle").value);
    }
""")

run("page_logic_check.js",
    """          after && after.band_power.hi_hz === 3000 && after.units === "density" ? 1 : 0, 1, 0);
""",
    r"""    {
        const heldR = Object.assign({}, held, {band_power: {on: true, lo_hz: 100, hi_hz: 3000}});
        deliver(JSON.stringify(Object.assign({}, state0, {spectrum_view: heldR})));
        sandbox.document.activeElement = elements["band-lo"];
        elements["band-lo"].value = "250";
        deliver(JSON.stringify(Object.assign({}, state0, {spectrum_view: heldR})));  // a state while typing
        sandbox.document.activeElement = null;
        const n = views().length;
        (listeners["band-lo"] || []).forEach(fn => fn());  // the blur's change
        console.log("REPRO3 main page: spectrum_view messages sent at the blur:", views().length - n);
        deliver(JSON.stringify(Object.assign({}, state0, {spectrum_view: heldR})));
        console.log("REPRO3 main page: band power's lower edge after the next state:", elements["band-lo"].value);
    }
""")
