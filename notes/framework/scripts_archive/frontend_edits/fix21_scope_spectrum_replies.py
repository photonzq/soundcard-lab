"""Usability review 2.1: the engine's replies to scope and spectrum settings reach the page (refusals and warnings in
their status colours, plain confirmations hidden), and the scope, spectrum and band fields follow the gateway's values
whenever they are not being edited (a clamped or other page's value shows). Argument: the frontend folder."""
import sys

root = sys.argv[1]


def patch(rel, reps):
    path = f"{root}/{rel}"
    s = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, new in reps:
        old = old.replace("\n", nl)
        new = new.replace("\n", nl)
        if s.count(old) != 1:
            raise SystemExit(f"{rel}: anchor found {s.count(old)} times: {old[:70]!r}")
        s = s.replace(old, new)
    open(path, "w", encoding="utf-8", newline="").write(s)
    print("patched", rel)


patch("web/index.html", [
    ('''            <p id="scope-state" class="small value"></p>''',
     '''            <p id="scope-state" class="small value"></p>
            <p id="scope-msg" class="small" hidden></p>'''),
    ('''            <summary><h2>Spectrum</h2> <span id="sum-spectrum" class="small"></span></summary>''',
     '''            <summary><h2>Spectrum</h2> <span id="sum-spectrum" class="small"></span></summary>
            <p id="spec-msg" class="small" hidden></p>'''),
])

patch("web/app.js", [
    ('''function sendScope(action) {''',
     '''// An engine reply shown under its panel only when it says something: a refusal in the error colour, a warning (a
// setting taken with a reservation, after "; ") in the caution colour; plain confirmations such as "scope set" stay
// hidden (interfaces.md, Section 8).
function showReply(id, text) {
    const el = $(id), t = text || "";
    const refused = /out of range|refused|failed|no engine|unknown|not offered|no spectrum|no input/i.test(t);
    const warned = !refused && /;|not play|does not/i.test(t) && !/^[^;]*set; cross-spectrum (set|off)$/.test(t);
    el.hidden = !(refused || warned);
    el.textContent = refused || warned ? t : "";
    el.className = "small " + (refused ? "status-error" : "status-warning");
}

// The scope's, the spectrum's and the band's fields follow the gateway's values whenever they are not being edited,
// so that a value the gateway clamped or another window changed shows here; the trigger level waits while it is
// dragged.
function followScopeFields(m) {
    const sc = m.scope, sp = m.spectrum;
    follow("span", String(sc.span)); follow("tmode", sc.mode); follow("tslope", sc.slope);
    follow("tpos", String(sc.position)); follow("tholdoff", +(sc.holdoff * 1000).toFixed(6));
    const typeBefore = $("ttype").value;
    follow("ttype", sc.type); follow("thyst", sc.hysteresis); follow("twwhen", sc.window_when);
    follow("tpneg", sc.pulse_negative ? "1" : "0"); follow("tpcond", sc.pulse_condition);
    follow("tpmin", +(sc.width_min * 1000).toFixed(6)); follow("tpmax", +(sc.width_max * 1000).toFixed(6));
    follow("tgtone", String(sc.gen_tone)); follow("tgphase", sc.gen_phase_deg);
    if (!dragTrig) {
        follow("tlevel", fixedText(sc.level, 3));
        follow("twlow", fixedText(sc.low, 3)); follow("twhigh", fixedText(sc.high, 3));
    }
    if ($("ttype").value !== typeBefore) triggerFields();
    follow("nfft", String(sp.nfft)); follow("window", sp.window); follow("overlap", String(sp.overlap));
    follow("m-flo", m.measure.f_lo); follow("m-fhi", m.measure.f_hi); follow("m-harm", m.measure.harmonics);
}

function sendScope(action) {'''),
    ('''    const nin = m.input ? m.input.channels : 0;
    setOptions($("tchan"), nin, i => "Channel " + (i + 1));''',
     '''    else followScopeFields(m);
    showReply("scope-msg", m.scope.message);
    showReply("spec-msg", m.spectrum.message);
    const nin = m.input ? m.input.channels : 0;
    setOptions($("tchan"), nin, i => "Channel " + (i + 1));'''),
])
