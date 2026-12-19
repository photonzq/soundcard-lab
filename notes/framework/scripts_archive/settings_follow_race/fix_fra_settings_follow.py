"""fra.js and fra.html: the FRA page's setup through ScmFollow (follow.js; race_audit.md RACE-13 and RACE-14):
sendSettings sends only the fields that differ from what the gateway was last seen to hold, followSettings follows
field by field and holds back a field this page sent until the state shows it (or 3 s pass), and a new connection
starts afresh. fra.html loads follow.js after replies.js. Argument: the repository root.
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


edit("frontend/web/fra.html", [
    ('<script src="/static/replies.js"></script>', '<script src="/static/replies.js"></script>\n<script src="/static/follow.js"></script>'),
])

edit("frontend/web/fra.js", [
    ("""// ---- the setup kept by the gateway (framework_plan.md, Section 86.14; interfaces.md, Section 13) -------------------
// Every change of the setup's fields goes to the gateway as {type: "fra", action: "settings", settings}, which keeps
// the form for every page, a reload and a preset; the fields follow the gateway's fra_settings at each state, except
// the one that has the focus. The gate applied last goes with them, relative to the impulse's peak. The outputs are
// the shared setting fra_outputs, as before; the level travels in dBFS whatever units the field shows.""",
     """// ---- the setup kept by the gateway (framework_plan.md, Section 86.14; interfaces.md, Section 13) -------------------
// A change of the setup's fields goes to the gateway as {type: "fra", action: "settings", settings}, with the fields
// that differ from what the gateway was last seen to hold (ScmFollow, follow.js), which it merges into the form it
// keeps for every page, a reload and a preset; the fields follow the gateway's fra_settings at each state, except the
// one that has the focus and a field this page sent that the state does not show yet (race_audit.md, RACE-13 and
// RACE-14). The gate applied last goes with them, relative to the impulse's peak. The outputs are the shared setting
// fra_outputs, as before; the level travels in dBFS whatever units the field shows."""),
    ("""let settingsSent = null;  // the settings last sent or followed, so that an unchanged form is not sent again
function sendSettings() {
    const s = formSettings();
    const text = JSON.stringify(s);
    if (text === settingsSent || socket?.readyState !== WebSocket.OPEN) return;
    socket.send(JSON.stringify({type: "fra", action: "settings", settings: s}));
    settingsSent = text;
}""",
     """const settingsFollow = ScmFollow.form();  // what the gateway holds, and the fields sent that it has not shown yet
function sendSettings() {
    const changed = settingsFollow.changes(formSettings());
    if (!Object.keys(changed).length || socket?.readyState !== WebSocket.OPEN) return;
    socket.send(JSON.stringify({type: "fra", action: "settings", settings: changed}));
    settingsFollow.sent(changed);
}"""),
    ("""// The gateway's settings into the form: each field that differs and has not the focus; the level re-expressed in the
// field's units; the gate kept for the next impulse response.
function followSettings(s) {
    if (!s || typeof s !== "object") return;
    const ins = deviceState?.input;
    for (const [key, id] of Object.entries(SETTING_FIELDS)) {
        if (!(key in s)) continue;
        const f = el(id);
        if (document.activeElement === f) continue;
        if (key === "response" || key === "reference") channelOptions(f, ins?.channels ?? 0, Number(s[key]) || 0);
        if (f.type === "checkbox") {
            // the filtered box stays off without a filter; a box hidden by the method still takes its setting
            if (key !== "filtered" || !f.disabled) put(f, "checked", s[key] === true);
        } else if (String(s[key]) !== f.value &&
                   (f.tagName !== "SELECT" || [...f.options].some(o => o.value === String(s[key])))) {
            f.value = String(s[key]);
        }
    }
    const lf = levelFields[0];
    if (Number.isFinite(s.level_dbfs) && document.activeElement !== lf.input && s.level_dbfs !== lf.dbfs) {
        lf.dbfs = s.level_dbfs;
        lf.input.value = String(Math.round(100 * (lf.dbfs + lf.offset)) / 100);
    }
    const g = s.gate;
    if (g && typeof g === "object" && Number.isFinite(g.start_ms) && Number.isFinite(g.end_ms))
        lastGate = {start: g.start_ms, end: g.end_ms, taper: Number.isFinite(g.taper_ms) ? g.taper_ms : null,
                    atPeak: g.at_peak !== false};
    settingsSent = JSON.stringify(formSettings());
}""",
     """// The gateway's settings into the form, field by field through settingsFollow: each field that differs and has not
// the focus, unless this page sent it and the state does not show it yet; the level re-expressed in the field's
// units; the gate kept for the next impulse response.
function followSettings(s) {
    if (!s || typeof s !== "object") return;
    const ins = deviceState?.input;
    for (const key of ["response", "reference"])  // the channel lists, whatever the state holds back
        channelOptions(el(SETTING_FIELDS[key]), ins?.channels ?? 0, Number(s[key]) || 0);
    settingsFollow.follow(s, (key, v) => {
        if (key === "level_dbfs") {
            const lf = levelFields[0];
            if (Number.isFinite(v) && document.activeElement !== lf.input && v !== lf.dbfs) {
                lf.dbfs = v;
                lf.input.value = String(Math.round(100 * (lf.dbfs + lf.offset)) / 100);
            }
            return;
        }
        if (key === "gate") {
            if (v && typeof v === "object" && Number.isFinite(v.start_ms) && Number.isFinite(v.end_ms))
                lastGate = {start: v.start_ms, end: v.end_ms, taper: Number.isFinite(v.taper_ms) ? v.taper_ms : null,
                            atPeak: v.at_peak !== false};
            return;
        }
        const id = SETTING_FIELDS[key];
        if (id === undefined) return;
        const f = el(id);
        if (document.activeElement === f) return;
        if (f.type === "checkbox") {
            // the filtered box stays off without a filter; a box hidden by the method still takes its setting
            if (key !== "filtered" || !f.disabled) put(f, "checked", v === true);
        } else if (String(v) !== f.value &&
                   (f.tagName !== "SELECT" || [...f.options].some(o => o.value === String(v)))) {
            f.value = String(v);
        }
    });
}"""),
    ("""    socket.addEventListener("open", () => socket.send(JSON.stringify({
        type: "views", fra: true, scope: false, spectrum: false, spectrogram: false, readout: false,
    })));""",
     """    socket.addEventListener("open", () => {
        settingsFollow.reset();  // a new connection: the first state says what the gateway holds
        socket.send(JSON.stringify({type: "views", fra: true, scope: false, spectrum: false, spectrogram: false,
                                    readout: false}));
    });"""),
])
