"""page_logic_check.js for the main page's views through ScmFollow (race_audit.md RACE-13 and RACE-14): the clock
(readings 10 s apart, __followNow stops it); the band's change sends the band power alone; the linear axis's view
message carries the level axis alone; and RACE-13's reproduction as a check (a band edge typed while a state comes is
sent at the blur and stays) with RACE-14's (a stale state leaves a band just sent). Argument: the repository root.
"""
import sys
from pathlib import Path

p = Path(sys.argv[1] if len(sys.argv) > 1 else ".") / "frontend" / "checks" / "page_logic_check.js"
raw = p.read_bytes().decode("utf-8")
eol = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")

pairs = [
    ("""const run = code => vm.runInContext(code, sandbox);
const docEvent =""",
     """const run = code => vm.runInContext(code, sandbox);
// The stand-in gateway never echoes the views the page sends, which follow.js would hold back for 3 s (race_audit.md,
// RACE-14): the checks' states count as far apart, each reading of the clock 10 s after the last; a check of the hold
// stops the clock by setting __followNow.
run("ScmFollow.now = (() => { let t = 0; return () => globalThis.__followNow ?? (t += 10000); })();");
const docEvent ="""),
    ("""    check("linear: the view sent to the gateway (1 = level_axis linear, sg_level_axis db)",
          view && view.level_axis === "linear" && view.sg_level_axis === "db" ? 1 : 0, 1, 0);""",
     """    check("linear: the view sent to the gateway, the level axis alone (1 = level_axis linear, nothing else)",
          view && view.level_axis === "linear" && Object.keys(view).length === 2 ? 1 : 0, 1, 0);"""),
    ("""    const after = views().at(-1);
    check("a change of the band sends the views (1 = band power to 3 kHz, density kept)",
          after && after.band_power.hi_hz === 3000 && after.units === "density" ? 1 : 0, 1, 0);""",
     """    const after = views().at(-1);
    check("a change of the band sends the band power alone (1 = band power to 3 kHz, no other view)",
          after && after.band_power.hi_hz === 3000 && !("units" in after) && Object.keys(after).length === 2 ? 1 : 0, 1, 0);
    {
        // RACE-13 (race_audit.md): a band edge typed with the focus while a state comes is sent when the field is left
        const heldR = Object.assign({}, held, {band_power: {on: true, lo_hz: 100, hi_hz: 3000}});
        deliver(JSON.stringify(Object.assign({}, state0, {spectrum_view: heldR})));
        sandbox.document.activeElement = elements["band-lo"];
        elements["band-lo"].value = "250";
        deliver(JSON.stringify(Object.assign({}, state0, {spectrum_view: heldR})));  // a state while it is typed
        sandbox.document.activeElement = null;
        let n = views().length;
        (listeners["band-lo"] || []).forEach(fn => fn());  // the blur's change
        let got = views().slice(n);
        check("RACE-13: a band edge typed while a state comes is sent when the field is left (1 = 250 Hz, the band alone)",
              got.length === 1 && got[0].band_power.lo_hz === 250 && Object.keys(got[0]).length === 2 ? 1 : 0, 1, 0);
        const held250 = Object.assign({}, heldR, {band_power: {on: true, lo_hz: 250, hi_hz: 3000}});
        deliver(JSON.stringify(Object.assign({}, state0, {spectrum_view: held250})));
        check("  and stays once the gateway holds it (Hz)", Number(elements["band-lo"].value), 250, 0);
        // RACE-14: a state built before the gateway read a change does not put the old band back
        sandbox.__followNow = 1000;
        elements["band-lo"].value = "300";
        (listeners["band-lo"] || []).forEach(fn => fn());
        deliver(JSON.stringify(Object.assign({}, state0, {spectrum_view: held250})));  // built before it read 300
        check("RACE-14: a stale state leaves a band edge just sent in the field (Hz)", Number(elements["band-lo"].value),
              300, 0);
        n = views().length;
        elements["rta-bands"].value = "12";
        (listeners["rta-bands"] || []).forEach(fn => fn());
        got = views().slice(n);
        check("  the next change sends only its own view (1 = octave bands, no band power)",
              got.length === 1 && got[0].octave_bands && !("band_power" in got[0]) ? 1 : 0, 1, 0);
        delete sandbox.__followNow;
    }"""),
]
for a, b in pairs:
    if s.count(a) != 1:
        sys.exit("not found once: " + a[:80])
    s = s.replace(a, b)
p.write_bytes(s.replace("\n", eol).encode("utf-8"))
print("edited")
