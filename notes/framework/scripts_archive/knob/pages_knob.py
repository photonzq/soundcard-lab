"""The frequency knob on the pages (frontend/web/knob.js; interfaces.md, Section 8.8), the user's request: a button
beside a frequency field opens a non-modal dialog in which a digit is chosen and stepped with + and -, the arrow keys
or the mouse wheel, down to 1 mHz.

- lockin.html: the button beside the demodulator's Frequency (li-freq-knob), the fast demodulator's (li-f-freq-knob)
  and the PLL's start frequency (li-pf-knob); the dialog's markup; knob.js loaded before lockin.js.
- lockin.js: the three targets. A demodulator or fast demodulator that is on, on a fixed oscillator, with no other
  change of its form waiting, is retuned at each step (page messages retune and fast_retune, command 76, at most one
  every 50 ms, the last value always sent); otherwise the step waits for Set as a typed value does. The PLL's start
  frequency waits for Start PLL. The knob buttons are disabled with their fields; follow() leaves a field the knob has
  just stepped alone (Knob.holds), so that it does not jump back before the gateway's answer.
- index.html and app.js: the button beside the tone generator's Frequency (freq-knob); a playing tone is retuned at
  each step as a change of the field does (sendTone), at most every 50 ms; a tone that is off keeps the value for Start
  tone, marked as edited.
- generator.html and generator.js: the button beside the tone dialog's Frequency (t-freq-knob); each step sends the
  tone's settings as a change of the field does, at most every 50 ms.
- style.css: the field and its button in one grid cell, and the dialog's digits.

Argument: the repository root.
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
WEB = "frontend/web/"


def patch(rel, pairs):
    p = ROOT / rel
    s = p.read_text(encoding="utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, new in pairs:
        old, new = old.replace("\n", nl), new.replace("\n", nl)
        if s.count(old) != 1:
            sys.exit(f"{rel}: not found once: {old[:90]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8", newline="")
    print("patched", rel)


DIALOG = """<dialog id="knob-dialog" class="floating knob-dialog" aria-labelledby="knob-title">
    <h2><span id="knob-title">Frequency</span><button type="button" class="info" id="knob-about-i" data-info="knob-about" aria-label="Information">&#xE946;</button><span id="knob-about" class="info-pop" popover="manual">Click a digit to choose it, then + or − to step it; a step carries into the next digit and stops at the field's limits. The arrow keys Left and Right choose the digit, Up and Down step it; the mouse wheel over a digit steps that digit. Each step writes the field. A lock-in demodulator or fast demodulator that runs on a fixed oscillator is retuned at once: its phase goes on and its filter keeps its state, so its output moves to the new frequency's component as the filter settles. A tone that plays is retuned with a short cross-fade. Otherwise the value waits for the panel's button, as a typed value does.</span></h2>
    <div class="knob-row"><span id="knob-digits" class="knob-digits" role="group" aria-label="Digits"></span><span id="knob-unit" class="knob-unit">Hz</span></div>
    <div class="knob-row knob-steps"><button type="button" id="knob-minus" class="knob-pm" aria-label="Step down">−</button><span id="knob-step" class="small"></span><button type="button" id="knob-plus" class="knob-pm" aria-label="Step up">+</button></div>
    <p id="knob-note" class="small knob-note"></p>
    <div class="buttons dialog-buttons"><button id="knob-close" type="button">Close</button></div>
</dialog>
"""


def knob_button(bid, what):
    return (f'<button type="button" class="knob-open" id="{bid}" aria-label="Step {what} digit by digit" '
            f'title="Step {what} digit by digit">±</button>')


# ---- the Lock-in page ------------------------------------------------------------------------------------------------
patch(WEB + "lockin.html", [
    ("""                <input id="li-freq" type="number" min="0" step="any" value="1000">""",
     """                <span class="knob-field"><input id="li-freq" type="number" min="0" step="any" value="1000">"""
     + knob_button("li-freq-knob", "the frequency") + "</span>"),
    ("""                    <input id="li-f-freq" type="number" min="0" step="any" value="1000">""",
     """                    <span class="knob-field"><input id="li-f-freq" type="number" min="0" step="any" value="1000">"""
     + knob_button("li-f-freq-knob", "the frequency") + "</span>"),
    ("""</main>
<script src="/static/save.js"></script>""",
     """</main>
""" + DIALOG + """<script src="/static/save.js"></script>"""),
    ("""<script src="/static/lockin.js"></script>""",
     """<script src="/static/knob.js"></script>
<script src="/static/lockin.js"></script>"""),
])
# the PLL's start frequency field: its tag as it stands
p = ROOT / (WEB + "lockin.html")
s = p.read_text(encoding="utf-8")
import re
m = re.search(r'( *)(<input id="li-pf"[^>]*>)', s)
if not m:
    sys.exit("li-pf not found")
s = s.replace(m.group(0), m.group(1) + '<span class="knob-field">' + m.group(2)
              + knob_button("li-pf-knob", "the start frequency") + "</span>", 1)
p.write_text(s, encoding="utf-8", newline="")
print("patched li-pf")

patch(WEB + "lockin.js", [
    ("""function follow(id, value) {
    const el = $(id);
    if (document.activeElement === el || el.dataset.edited) return;""",
     """function follow(id, value) {
    const el = $(id);
    if (document.activeElement === el || el.dataset.edited || Knob.holds(el)) return;"""),
    ("""    $("li-freq").disabled = ref !== "oscillator";""",
     """    $("li-freq").disabled = ref !== "oscillator";
    $("li-freq-knob").disabled = $("li-freq").disabled;"""),
    ("""    $("li-f-freq").disabled = gen;""",
     """    $("li-f-freq").disabled = gen;
    $("li-f-freq-knob").disabled = gen;"""),
    ("""    if (document.activeElement !== $("li-rate") && !$("li-rate").dataset.touched) $("li-rate").value = cfg.rate;""",
     """    if (document.activeElement !== $("li-rate") && !$("li-rate").dataset.touched) $("li-rate").value = cfg.rate;
    Knob.refresh();  // an open knob dialog follows: the value, the bounds, and whether a step retunes at once"""),
    ("""const fbIndex = () => parseInt($("li-f-n").value, 10);""",
     """const fbIndex = () => parseInt($("li-f-n").value, 10);

// ---- the frequency knob (knob.js; interfaces.md, Section 8.8) ------------------------------------------------------
// A demodulator or a fast demodulator that is on, on a fixed oscillator, with no other change of its form waiting, is
// retuned at each step (command 76: the phase goes on and the filter keeps its state), at most one message every 50 ms
// and the last value always sent; otherwise a step waits for the panel's button as a typed value does. The PLL's start
// frequency always waits for Start PLL. The largest frequency is the last millihertz below half the input's rate over
// the harmonic in the form.
const liInputRate = () => (lastState && lastState.input && lastState.input.rate > 0 ? lastState.input.rate : 0);
function knobTop(harmId) {
    const fs = liInputRate(), h = harmId ? Math.max(1, Math.round(num(harmId, 1))) : 1;
    return fs > 0 ? (Math.ceil(fs / 2 / h * 1000) - 1) / 1000 : 1e6;
}
const formEdited = form => FORMS[form].fields.some(id => $(id).dataset.edited);
const retuneDemod = Knob.throttle(m => send(m, "li-msg"), 50);
const retuneFast = Knob.throttle(m => send(m, "li-f-msg"), 50);
const KNOB_LI = {
    demod: {
        title: () => `Demodulator ${demodIndex() + 1}: frequency`, input: $("li-freq"), unit: "Hz", decimals: 3,
        min: () => 0.001, max: () => knobTop("li-harm"),
        live() {
            const j = demodIndex(), d = cfg && cfg.demods && cfg.demods[j];
            return !!(d && d.on && d.ref === "oscillator" && !engineOnly(j) && !formEdited("demod"));
        },
        apply(v) {
            if (this.live()) {
                retuneDemod({type: "lockin", action: "retune", index: demodIndex(), freq_hz: v});
            } else {
                $("li-freq").dataset.edited = "1";
                showPending("demod");
            }
        },
        status() { return this.live() ? "Each step retunes the demodulator at once." : "Not applied: press Set demodulator."; },
    },
    fast: {
        title: () => `Fast demodulator ${fbIndex() + 1}: frequency`, input: $("li-f-freq"), unit: "Hz", decimals: 3,
        min: () => 0.001, max: () => knobTop("li-f-harm"),
        live() {
            const f = cfg && cfg.fast && cfg.fast[fbIndex()];
            return !!(f && f.on && f.ref === "oscillator" && !formEdited("fast"));
        },
        apply(v) {
            if (this.live()) {
                retuneFast({type: "lockin", action: "fast_retune", index: fbIndex(), freq_hz: v});
            } else {
                $("li-f-freq").dataset.edited = "1";
                showPending("fast");
            }
        },
        status() {
            return this.live() ? "Each step retunes the fast demodulator at once." : "Not applied: press Set fast demodulator.";
        },
    },
    pll: {
        title: () => `PLL ${pllIndex() + 1}: start frequency`, input: $("li-pf"), unit: "Hz", decimals: 3,
        min: () => 0, max: () => knobTop(null),
        apply() {
            $("li-pf").dataset.edited = "1";
            showPending("pll");
        },
        status: () => "Not applied: press Start PLL (0 Hz: the PLL finds the frequency).",
    },
};
$("li-freq-knob").addEventListener("click", () => Knob.open(KNOB_LI.demod, $("li-freq-knob")));
$("li-f-freq-knob").addEventListener("click", () => Knob.open(KNOB_LI.fast, $("li-f-freq-knob")));
$("li-pf-knob").addEventListener("click", () => Knob.open(KNOB_LI.pll, $("li-pf-knob")));"""),
])

# ---- the main page: the tone generator --------------------------------------------------------------------------------
patch(WEB + "index.html", [
    ("""                <input id="freq" type="number" min="1" step="any" value="1000">""",
     """                <span class="knob-field"><input id="freq" type="number" min="1" step="any" value="1000">"""
     + knob_button("freq-knob", "the frequency") + "</span>"),
    ("""<dialog id="fft-dialog" """, DIALOG + """<dialog id="fft-dialog" """),
    ("""<script src="/static/fftdialog.js"></script>
<script src="/static/app.js"></script>""",
     """<script src="/static/fftdialog.js"></script>
<script src="/static/knob.js"></script>
<script src="/static/app.js"></script>"""),
])
patch(WEB + "app.js", [
    ("""function follow(id, value, prop = "value") {
    const el = $(id);
    if (document.activeElement === el || el.dataset.edited) return;
    if (String(el[prop]) !== String(value)) el[prop] = value;
}""",
     """function follow(id, value, prop = "value") {
    const el = $(id);
    if (document.activeElement === el || el.dataset.edited || Knob.holds(el)) return;
    if (String(el[prop]) !== String(value)) el[prop] = value;
}

// The tone generator's frequency knob (knob.js; interfaces.md, Section 8.8): a playing tone is retuned at each step as
// a change of the field does (a short cross-fade), at most every 50 ms and the last value always sent; a tone that is
// off keeps the value for Start tone. The largest frequency is the last millihertz below half the output's rate.
const toneKnobSend = Knob.throttle(() => sendTone(true), 50);
const KNOB_TONE = {
    title: "Tone 1: frequency", input: $("freq"), unit: "Hz", decimals: 3, min: () => 1,
    max: () => {
        const fs = state && state.output && state.output.rate > 0 ? state.output.rate : 0;
        return fs > 0 ? (Math.ceil(fs / 2 * 1000) - 1) / 1000 : 1e6;
    },
    apply() {
        if (state && state.tone && state.tone.on) toneKnobSend();
        else $("freq").dataset.edited = "1";
    },
    status: () => (state && state.tone && state.tone.on ? "Each step retunes the tone (a short cross-fade)."
                                                         : "The tone is off: Start tone plays this frequency."),
};"""),
    ("""["freq", "level"].forEach(id => $(id).addEventListener("change", () => { if (state && state.tone.on) sendTone(true); }));""",
     """["freq", "level"].forEach(id => $(id).addEventListener("change", () => { if (state && state.tone.on) sendTone(true); }));
$("freq-knob").addEventListener("click", () => Knob.open(KNOB_TONE, $("freq-knob")));"""),
    ("""function followTone(t) {
    follow("freq", t.requested_freq_hz != null ? t.requested_freq_hz : t.freq_hz);""",
     """function followTone(t) {
    follow("freq", t.requested_freq_hz != null ? t.requested_freq_hz : t.freq_hz);
    Knob.refresh();"""),
])

# ---- the Generator page: the tone dialog ------------------------------------------------------------------------------
patch(WEB + "generator.html", [
    ("""        <input id="t-freq" type="number" min="1" step="any" value="1000">""",
     """        <span class="knob-field"><input id="t-freq" type="number" min="1" step="any" value="1000">"""
     + knob_button("t-freq-knob", "the frequency") + "</span>"),
    ("""<dialog id="fft-dialog" """, DIALOG + """<dialog id="fft-dialog" """),
    ("""<script src="/static/fftdialog.js"></script>
<script src="/static/filterblocks.js"></script>""",
     """<script src="/static/fftdialog.js"></script>
<script src="/static/knob.js"></script>
<script src="/static/filterblocks.js"></script>"""),
])
patch(WEB + "generator.js", [
    ("""function follow(id, value, prop = "value") {
    const el = $(id);
    if (document.activeElement === el || el.dataset.edited) return;
    if (String(el[prop]) !== String(value)) el[prop] = value;
}""",
     """function follow(id, value, prop = "value") {
    const el = $(id);
    if (document.activeElement === el || el.dataset.edited || Knob.holds(el)) return;
    if (String(el[prop]) !== String(value)) el[prop] = value;
}"""),
    ("""    follow("t-freq", t.requested_freq_hz != null ? t.requested_freq_hz : t.freq_hz);""",
     """    follow("t-freq", t.requested_freq_hz != null ? t.requested_freq_hz : t.freq_hz);
    Knob.refresh();"""),
    ("""["t-freq", "t-level", "t-lock-bin", "t-phase"].forEach(id => $(id).addEventListener("change", () => send(toneMessage())));""",
     """["t-freq", "t-level", "t-lock-bin", "t-phase"].forEach(id => $(id).addEventListener("change", () => send(toneMessage())));
// The tone dialog's frequency knob (knob.js; interfaces.md, Section 8.8): each step sends the tone's settings as a change
// of the field does (a playing tone cross-fades), at most every 50 ms and the last value always sent. The largest
// frequency is the last millihertz below half the output's rate.
const toneKnobSend = Knob.throttle(() => send(toneMessage()), 50);
const KNOB_TONE = {
    title: () => `Tone ${toneIndex + 1}: frequency`, input: $("t-freq"), unit: "Hz", decimals: 3, min: () => 1,
    max: () => {
        const fs = outputRateKnown();
        return fs > 0 ? (Math.ceil(fs / 2 * 1000) - 1) / 1000 : 1e6;
    },
    apply() { toneKnobSend(); },
    status: () => (state && curTone() && curTone().on ? "Each step retunes the tone (a short cross-fade)."
                                                      : "The tone is off: each step sets the frequency it starts at."),
};
$("t-freq-knob").addEventListener("click", () => Knob.open(KNOB_TONE, $("t-freq-knob")));"""),
])

# ---- the style -------------------------------------------------------------------------------------------------------
patch(WEB + "style.css", [
    ("""button.fft-pick {""",
     """/* The frequency knob (knob.js; interfaces.md, Section 8.8): the field and its button share the form's cell; the
   dialog's digits in tabular figures, the chosen one underlined in the accent colour, leading zeros grey. */
.knob-field { display: flex; gap: 4px; align-items: center; min-width: 0; }
.knob-field > input { flex: 1 1 auto; min-width: 0; }
button.knob-open { flex: none; min-width: 30px; padding-left: 6px; padding-right: 6px; }
dialog.knob-dialog .knob-row { display: flex; align-items: center; gap: 8px; }
dialog.knob-dialog .knob-steps { justify-content: space-between; margin-top: 8px; }
.knob-digits { display: inline-flex; align-items: baseline; font-size: 22px; font-variant-numeric: tabular-nums; }
button.knob-digit { min-width: 0; min-height: 0; padding: 2px 1px; margin: 0; border: none; border-radius: 0;
                    border-bottom: 2px solid transparent; background: none; font: inherit; color: var(--text); }
button.knob-digit.lead { color: var(--text-disabled); }
button.knob-digit.chosen { border-bottom-color: var(--accent-dark1); color: var(--accent-dark1); }
.knob-gap { display: inline-block; width: 0.3em; }
.knob-unit { font-size: 16px; }
button.knob-pm { min-width: 48px; font-size: 18px; }
.knob-note { min-height: 16px; max-width: 280px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
button.fft-pick {"""),
])
