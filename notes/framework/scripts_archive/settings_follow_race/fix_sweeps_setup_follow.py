"""sweeps.js and sweeps.html: the Sweeps page's setup through ScmFollow (follow.js; race_audit.md RACE-13 and RACE-14):
sendSetup sends only the fields that differ from what the gateway was last seen to hold (all of them while it holds
none), followSetup follows field by field and holds back a field this page sent until the state shows it (or 3 s
pass), and a new connection starts afresh. sweeps.html loads follow.js after replies.js. Argument: the repository root.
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


edit("frontend/web/sweeps.html", [
    ('<script src="/static/replies.js"></script>', '<script src="/static/replies.js"></script>\n<script src="/static/follow.js"></script>'),
])

edit("frontend/web/sweeps.js", [
    ("""// The form goes to the gateway at every change as {type: "sweep", action: "settings", settings}, so that every page, a
// reload and a preset find it, Response and Reference included. While the gateway holds none (state.sweep_settings
// null, after it starts), the page sends the form it kept in the browser; once it holds one, the fields follow it,
// except the one with the focus, and the browser's copy follows too, so that a gateway started again gets it back.""",
     """// The form goes to the gateway at every change as {type: "sweep", action: "settings", settings}, so that every page, a
// reload and a preset find it, Response and Reference included: the fields that differ from what the gateway was last
// seen to hold (ScmFollow, follow.js), each of which replaces the kept one. While the gateway holds none
// (state.sweep_settings null, after it starts), the page sends the whole form it kept in the browser; once it holds
// one, the fields follow it, except the one with the focus and a field this page sent that the state does not show yet
// (race_audit.md, RACE-13 and RACE-14), and the browser's copy follows too, so that a gateway started again gets it
// back."""),
    ("""let setupSent = null;  // the setup last sent or followed, so that an unchanged form is not sent again
function sendSetup() {
    if (!deviceState) return;  // before the first state the input lists and the output boxes are not built
    const s = formSetup();
    const text = JSON.stringify(s);
    if (text === setupSent || !socket || socket.readyState !== WebSocket.OPEN) return;
    socket.send(JSON.stringify({type: "sweep", action: "settings", settings: s}));
    setupSent = text;
}""",
     """const setupFollow = ScmFollow.form();  // what the gateway holds, and the fields sent that it has not shown yet
function sendSetup() {
    if (!deviceState) return;  // before the first state the input lists and the output boxes are not built
    const changed = setupFollow.changes(formSetup());
    if (!Object.keys(changed).length || !socket || socket.readyState !== WebSocket.OPEN) return;
    socket.send(JSON.stringify({type: "sweep", action: "settings", settings: changed}));
    setupFollow.sent(changed);
}"""),
    ("""    field("sw-stimulus", s.stimulus);
    field("sw-response", s.response);
    field("sw-reference", s.reference === undefined ? undefined : s.reference);
    field("sw-input", s.input);
    if (s.levels) { field("sw-lstart", s.levels.start_dbfs); field("sw-lstop", s.levels.stop_dbfs); field("sw-lstep", s.levels.step_db); }
    if (s.freqs) {
        field("sw-fmode", s.freqs.mode);
        field("sw-fstart", s.freqs.start_hz);
        field("sw-fstop", s.freqs.stop_hz);
        field("sw-fppd", s.freqs.per_decade);
    }
    for (const [key, id] of [["order", "sw-order"], ["settle_ms", "sw-settle"], ["dwell_ms", "sw-dwell"],
                             ["window", "sw-window"], ["harmonics", "sw-harmonics"], ["thdn_target_pct", "sw-target"]])
        field(id, s[key]);
    if (s.stops) {
        for (const [key, id] of Object.entries(STOP_RULES)) {
            const r = s.stops[key];
            if (r && typeof r === "object") { field(id + "-on", r.on); field(id, r.value); }
        }
        field("sw-stop-load", s.stops.load_ohm);
    }
    if (Number.isFinite(s.outputs) && s.outputs > 0) {
        for (const cb of $("sw-outputs").querySelectorAll("input"))
            if (document.activeElement !== cb) put(cb, "checked", (s.outputs >>> Number(cb.value) & 1) === 1);
        try { localStorage.setItem(OUT_KEY, String(s.outputs >>> 0)); } catch (e) { /* not kept */ }
    }
    showFields();
    setupSent = JSON.stringify(formSetup());
}""",
     """    const plain = {stimulus: "sw-stimulus", response: "sw-response", reference: "sw-reference", input: "sw-input",
                   order: "sw-order", settle_ms: "sw-settle", dwell_ms: "sw-dwell", window: "sw-window",
                   harmonics: "sw-harmonics", thdn_target_pct: "sw-target"};
    // field by field, a field this page sent and the state does not show yet held back (setupFollow)
    setupFollow.follow(s, (key, v) => {
        if (key in plain) field(plain[key], v);
        else if (key === "levels" && v) {
            field("sw-lstart", v.start_dbfs); field("sw-lstop", v.stop_dbfs); field("sw-lstep", v.step_db);
        } else if (key === "freqs" && v) {
            field("sw-fmode", v.mode);
            field("sw-fstart", v.start_hz);
            field("sw-fstop", v.stop_hz);
            field("sw-fppd", v.per_decade);
        } else if (key === "stops" && v) {
            for (const [rule, id] of Object.entries(STOP_RULES)) {
                const r = v[rule];
                if (r && typeof r === "object") { field(id + "-on", r.on); field(id, r.value); }
            }
            field("sw-stop-load", v.load_ohm);
        } else if (key === "outputs" && Number.isFinite(v) && v > 0) {
            for (const cb of $("sw-outputs").querySelectorAll("input"))
                if (document.activeElement !== cb) put(cb, "checked", (v >>> Number(cb.value) & 1) === 1);
            try { localStorage.setItem(OUT_KEY, String(v >>> 0)); } catch (e) { /* not kept */ }
        }
    });
    showFields();
}"""),
    ("""    socket.onopen = () => {
        socket.send(JSON.stringify({type: "views", sweep: true, scope: false, spectrum: false, spectrogram: false,
                                    readout: false}));""",
     """    socket.onopen = () => {
        setupFollow.reset();  // a new connection: the first state says what the gateway holds
        socket.send(JSON.stringify({type: "views", sweep: true, scope: false, spectrum: false, spectrogram: false,
                                    readout: false}));"""),
])
