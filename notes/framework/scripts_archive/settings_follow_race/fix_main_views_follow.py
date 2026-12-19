"""app.js and index.html: the main page's spectrum views through ScmFollow (follow.js; race_audit.md RACE-13 and
RACE-14): sendView sends only the views that differ from what the gateway was last seen to hold (all of them while it
holds none), followView follows view by view and holds back one this page sent until the state shows it (or 3 s pass),
and the connection's first state starts afresh. index.html loads follow.js after replies.js. Argument: the repository
root.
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


edit("frontend/web/index.html", [
    ('<script src="/static/replies.js"></script>', '<script src="/static/replies.js"></script>\n<script src="/static/follow.js"></script>'),
])

edit("frontend/web/app.js", [
    ("""// The power or density view, the octave bands and the band power box go to the gateway at each change as
// {type: "spectrum_view", units, octave_bands, band_power}. While the gateway holds none (state.spectrum_view null,
// after it starts), the page sends the choice it kept in the browser; once it holds one, the controls follow it at each
// state, except one with the focus, and the browser's copy follows too. The page computes all three as before.""",
     """// The power or density view, the octave bands, the band power box and the level axes go to the gateway at each change
// as {type: "spectrum_view", ...}, with the views that differ from what the gateway was last seen to hold (ScmFollow,
// follow.js). While the gateway holds none (state.spectrum_view null, after it starts), the page sends the choice it
// kept in the browser; once it holds one, the controls follow it at each state, except one with the focus and a view
// this page sent that the state does not show yet (race_audit.md, RACE-13 and RACE-14), and the browser's copy follows
// too. The page computes them all as before."""),
    ("""let viewSent = null;  // the views last sent or followed, so that unchanged ones are not sent again
function sendView() {
    if (!synced) return;  // the first state decides whose views count
    const v = viewNow(), text = JSON.stringify(v);
    if (text === viewSent) return;
    if (ws && ws.readyState === 1 && send(Object.assign({type: "spectrum_view"}, v)) !== false) viewSent = text;
}
function followView(v) {
    if (!v || typeof v !== "object") return;
    const shown = JSON.stringify(viewNow());
    follow("spec-units", v.units);
    if (v.level_axis === "linear" || v.level_axis === "db") follow("spec-laxis", v.level_axis === "linear" ? "lin" : "db");
    if (v.sg_level_axis === "linear" || v.sg_level_axis === "db")
        follow("sg-laxis", v.sg_level_axis === "linear" ? "lin" : "db");
    if (v.octave_bands) { follow("rta-on", v.octave_bands.on === true, "checked"); follow("rta-bands", String(v.octave_bands.bands)); }
    if (v.band_power) {
        follow("band-on", v.band_power.on === true, "checked");
        if (Number.isFinite(v.band_power.lo_hz)) follow("band-lo", v.band_power.lo_hz);
        if (Number.isFinite(v.band_power.hi_hz)) follow("band-hi", v.band_power.hi_hz);
    }
    viewSent = JSON.stringify(viewNow());
    if (viewSent === shown) return;""",
     """const viewFollow = ScmFollow.form();  // what the gateway holds, and the views sent that it has not shown yet
function sendView() {
    if (!synced) return;  // the first state decides whose views count
    const changed = viewFollow.changes(viewNow());
    if (!Object.keys(changed).length) return;
    if (ws && ws.readyState === 1 && send(Object.assign({type: "spectrum_view"}, changed)) !== false)
        viewFollow.sent(changed);
}
function followView(v) {
    if (!v || typeof v !== "object") return;
    const shown = JSON.stringify(viewNow());
    viewFollow.follow(v, (key, val) => {  // view by view, one this page sent and the state does not show held back
        if (key === "units") follow("spec-units", val);
        else if (key === "level_axis" && (val === "linear" || val === "db"))
            follow("spec-laxis", val === "linear" ? "lin" : "db");
        else if (key === "sg_level_axis" && (val === "linear" || val === "db"))
            follow("sg-laxis", val === "linear" ? "lin" : "db");
        else if (key === "octave_bands" && val) {
            follow("rta-on", val.on === true, "checked");
            follow("rta-bands", String(val.bands));
        } else if (key === "band_power" && val) {
            follow("band-on", val.on === true, "checked");
            if (Number.isFinite(val.lo_hz)) follow("band-lo", val.lo_hz);
            if (Number.isFinite(val.hi_hz)) follow("band-hi", val.hi_hz);
        }
    });
    if (JSON.stringify(viewNow()) === shown) return;"""),
    ("""        viewSent = null;
        if (m.spectrum_view && typeof m.spectrum_view === "object") followView(m.spectrum_view);""",
     """        viewFollow.reset();  // the connection's first state says what the gateway holds
        if (m.spectrum_view && typeof m.spectrum_view === "object") followView(m.spectrum_view);"""),
    ("""        if (m.spectrum_view && typeof m.spectrum_view === "object" && JSON.stringify(m.spectrum_view) !== viewSent)
            followView(m.spectrum_view);""",
     """        if (m.spectrum_view && typeof m.spectrum_view === "object") followView(m.spectrum_view);"""),
])
