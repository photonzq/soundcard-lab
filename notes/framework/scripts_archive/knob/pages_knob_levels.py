"""The knob on the level fields (the user's request and choices: tones and sources; 0.01 dB and 1 uV; no guard on
upward steps): the main page's tone level (dBFS), and on the Generator page the tone dialog's level and its field in
volts and the source dialog's level and its field in volts, each in the unit its label gives (dBFS, dBV, dBu, V rms,
V peak, V peak to peak).

- index.html / app.js: the button beside the tone generator's Peak level (level-knob); a playing tone takes each step
  as a change of the field does (sendTone, at most every 50 ms); a tone that is off keeps it for Start tone.
- generator.html / generator.js: buttons beside t-level, t-volts, d-level and d-volts; each step goes the way a typed
  change goes (the tone's settings, or the source's when the dialog's fields are valid), at most every 50 ms, the field
  in volts or in dB beside it written from the step. A step in volts writes the dB field only, not the volts field
  again (levelFromVolts would round it to four significant figures and undo a 1 uV step). followField leaves a field
  the knob has just stepped alone, as follow does. A dB field's range is 160 dB below its largest value.
- style.css: a field hidden by the page (by kind, or volts not chosen) hides its knob button with it.

Argument: the repository root.
"""
import re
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


def knob_button(bid):
    return (f'<button type="button" class="knob-open" id="{bid}" aria-label="Step the level digit by digit" '
            f'title="Step the level digit by digit">±</button>')


def wrap(rel, field_id, bid):
    p = ROOT / rel
    s = p.read_text(encoding="utf-8")
    m = re.search(r'<input id="' + re.escape(field_id) + r'"[^>]*>', s)
    if not m:
        sys.exit(f"{field_id} not found")
    s = s.replace(m.group(0), '<span class="knob-field">' + m.group(0) + knob_button(bid) + "</span>", 1)
    p.write_text(s, encoding="utf-8", newline="")
    print("wrapped", field_id)


wrap(WEB + "index.html", "level", "level-knob")
for f, b in [("t-level", "t-level-knob"), ("t-volts", "t-volts-knob"), ("d-level", "d-level-knob"),
             ("d-volts", "d-volts-knob")]:
    wrap(WEB + "generator.html", f, b)

patch(WEB + "app.js", [
    ("""$("freq-knob").addEventListener("click", () => Knob.open(KNOB_TONE, $("freq-knob")));""",
     """$("freq-knob").addEventListener("click", () => Knob.open(KNOB_TONE, $("freq-knob")));
// The tone generator's level knob: in dBFS to 0.01 dB, from 160 dB below full scale to 0 dBFS, sent as the frequency's.
const KNOB_TONE_LEVEL = {
    title: "Tone 1: peak level", input: $("level"), unit: "dBFS", decimals: 2, min: () => -160, max: () => 0,
    apply() {
        if (state && state.tone && state.tone.on) toneKnobSend();
        else $("level").dataset.edited = "1";
    },
    status: () => (state && state.tone && state.tone.on ? "Each step changes the tone's level (a short cross-fade)."
                                                         : "The tone is off: Start tone plays at this level."),
};
$("level-knob").addEventListener("click", () => Knob.open(KNOB_TONE_LEVEL, $("level-knob")));"""),
])

patch(WEB + "generator.js", [
    ("""function followField(id, value, c) {
    const el = $(id), w = unitFields.get(id);
    if (document.activeElement === el || el.dataset.edited) {""",
     """function followField(id, value, c) {
    const el = $(id), w = unitFields.get(id);
    if (document.activeElement === el || el.dataset.edited || Knob.holds(el)) {"""),
    ("""$("t-freq-knob").addEventListener("click", () => Knob.open(KNOB_TONE, $("t-freq-knob")));""",
     """$("t-freq-knob").addEventListener("click", () => Knob.open(KNOB_TONE, $("t-freq-knob")));

// The level knobs of the tone and source dialogs (knob.js; interfaces.md, Section 8.8): the number the field shows, in
// the unit its label gives (dBFS, dBV, dBu; V rms, V peak or peak to peak), to 0.01 dB or 1 uV; a dB field from 160 dB
// below its largest value, a field in volts from 1 uV. Each step goes the way a typed change goes, at most every 50 ms,
// and the other field of the pair is written from it. A step in volts writes the dB field only (levelFromVolts would
// write the volts field again with four significant figures and undo a step of 1 uV).
function dbFromKnobVolts(vId, lId) {
    const fs = readField(vId, NaN), w = unitFields.get(lId);
    if (isFinite(fs) && w) writeField(lId, fs, w.conv);
    return isFinite(fs);
}
const unitOfLabel = (labId, d) => { const m = /\\(([^)]*)\\)\\s*$/.exec($(labId).textContent); return m ? m[1] : d; };
const nameOfLabel = labId => $(labId).textContent.replace(/\\s*\\([^)]*\\)\\s*$/, "");
function levelKnob(id, labId, owner, apply, status) {
    const volts = id.endsWith("volts");
    const top = () => { const v = parseFloat($(id).max); return Number.isFinite(v) ? v : (volts ? 10 : 0); };
    return {title: () => `${owner()}: ${nameOfLabel(labId).toLowerCase()}`, input: $(id),
            unit: () => unitOfLabel(labId, volts ? "V" : "dBFS"), decimals: volts ? 6 : 2,
            min: () => (volts ? 1e-6 : top() - 160), max: top, apply, status};
}
const toneLevelSend = Knob.throttle(() => send(toneMessage()), 50);
const sourceLevelSend = Knob.throttle(() => { if (dialogOk()) { send(dialogMessage()); sentDialog(); } }, 50);
const toneLevelStatus = () => (state && curTone() && curTone().on ? "Each step changes the tone's level (a short cross-fade)."
                                                                 : "The tone is off: each step sets the level it starts at.");
function sourceLevelStatus() {
    const s = state && editing !== null ? state.sources[editing] : null;
    return s && (s.on || s.playing) ? "Each step changes the source's level (a short cross-fade)."
                                    : "The source is off: each step sets the level it starts at.";
}
const toneName = () => `Tone ${toneIndex + 1}`, sourceName = () => $("d-title").textContent;
const KNOB_LEVELS = {
    "t-level": levelKnob("t-level", "t-level-lab", toneName, () => {
        voltsFromLevel("t-level", "t-volts");
        toneLevelSend();
    }, toneLevelStatus),
    "t-volts": levelKnob("t-volts", "t-volts-lab", toneName, () => {
        if (dbFromKnobVolts("t-volts", "t-level")) toneLevelSend();
    }, toneLevelStatus),
    "d-level": levelKnob("d-level", "d-level-lab", sourceName, () => {
        voltsFromLevel("d-level", "d-volts");
        sourceLevelSend();
        sourceRmsText();
    }, sourceLevelStatus),
    "d-volts": levelKnob("d-volts", "d-volts-lab", sourceName, () => {
        if (dbFromKnobVolts("d-volts", "d-level")) sourceLevelSend();
        sourceRmsText();
    }, sourceLevelStatus),
};
for (const [id, t] of Object.entries(KNOB_LEVELS))
    $(id + "-knob").addEventListener("click", () => Knob.open(t, $(id + "-knob")));"""),
])

patch(WEB + "style.css", [
    (""".knob-field > input { flex: 1 1 auto; min-width: 0; }""",
     """.knob-field > input { flex: 1 1 auto; min-width: 0; }
.knob-field:has(> input[hidden]) { display: none; }  /* a field the page hides takes its button with it */"""),
    (""".knob-gap { display: inline-block; width: 0.3em; }""",
     """.knob-gap { display: inline-block; width: 0.3em; }
.knob-sign { display: inline-block; min-width: 0.6em; text-align: center; }"""),
])
