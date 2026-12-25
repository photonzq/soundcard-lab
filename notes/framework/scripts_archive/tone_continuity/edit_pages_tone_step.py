"""One-off edit of the two tone frequency knobs for plan Section 154, case B2, as the user chose it: the Generator
page's tone dialog (frontend/web/generator.js) and the main page's tone generator (frontend/web/app.js) send each
knob step marked `"continuous": true`, without the phase field, so that a playing tone's phase runs on through the step;
the knobs' line says so. A typed frequency and the level knobs go as before.

Argument: the repository root (the Drive checkout or a copy of it).
"""
import sys
from pathlib import Path

EDITS = {
    "frontend/web/generator.js": [
        ("""// The tone dialog's frequency knob (knob.js; interfaces.md, Section 8.8): each step sends the tone's settings as a change
// of the field does (a playing tone cross-fades), at most every 50 ms and the last value always sent. The largest
// frequency is the last millihertz below half the output's rate.
const toneKnobSend = Knob.throttle(() => send(toneMessage()), 50);
""", """// The tone dialog's frequency knob (knob.js; interfaces.md, Section 8.8): each step sends the tone's frequency and
// level marked continuous and without the phase, so that a playing tone's phase runs on through the step and its new
// phase from frame 0 comes back in the state (framework_plan.md, Section 154); at most every 50 ms and the last value
// always sent. The largest frequency is the last millihertz below half the output's rate.
function knobToneMessage() {
    const m = toneMessage({continuous: true});
    delete m.phase_deg;
    return m;
}
const toneKnobSend = Knob.throttle(() => send(knobToneMessage()), 50);
"""),
        ("""    status: () => (state && curTone() && curTone().on ? "Each step retunes the tone (a short cross-fade)."
""", """    status: () => (state && curTone() && curTone().on ? "Each step retunes the tone, its phase running on."
"""),
    ],
    "frontend/web/app.js": [
        ("""function sendTone(on) {
""", """function sendTone(on, extra) {
"""),
        ("""    send({type: "tone", on: on, freq_hz: parseFloat($("freq").value), dbfs: parseFloat($("level").value),
          channels: mask, lock_fft_bin: $("tone-lock-bin").checked});
""", """    const m = {type: "tone", on: on, freq_hz: parseFloat($("freq").value), dbfs: parseFloat($("level").value),
               channels: mask, lock_fft_bin: $("tone-lock-bin").checked};
    send(Object.assign(m, extra || {}));  // extra: a knob's step marked continuous (framework_plan.md, Section 154)
"""),
        ("""// The tone generator's frequency knob (knob.js; interfaces.md, Section 8.8): a playing tone is retuned at each step as
// a change of the field does (a short cross-fade), at most every 50 ms and the last value always sent; a tone that is
// off keeps the value for Start tone. The largest frequency is the last millihertz below half the output's rate.
const toneKnobSend = Knob.throttle(() => sendTone(true), 50);
""", """// The tone generator's frequency knob (knob.js; interfaces.md, Section 8.8): a playing tone is retuned at each step
// with its phase running on, the message marked continuous (framework_plan.md, Section 154), at most every 50 ms and
// the last value always sent; a tone that is off keeps the value for Start tone. The largest frequency is the last
// millihertz below half the output's rate. The level knob's steps go as a change of the field does (toneKnobSend).
const toneKnobSend = Knob.throttle(() => sendTone(true), 50);
const toneFreqKnobSend = Knob.throttle(() => sendTone(true, {continuous: true}), 50);
"""),
        ("""    apply() {
        if (state && state.tone && state.tone.on) toneKnobSend();
        else $("freq").dataset.edited = "1";
    },
    status: () => (state && state.tone && state.tone.on ? "Each step retunes the tone (a short cross-fade)."
""", """    apply() {
        if (state && state.tone && state.tone.on) toneFreqKnobSend();
        else $("freq").dataset.edited = "1";
    },
    status: () => (state && state.tone && state.tone.on ? "Each step retunes the tone, its phase running on."
"""),
    ],
}


def main():
    root = Path(sys.argv[1])
    for rel, edits in EDITS.items():
        path = root / rel
        raw = path.read_bytes().decode("utf-8")
        crlf = "\r\n" in raw
        text = raw.replace("\r\n", "\n")
        for old, new in edits:
            if text.count(old) != 1:
                sys.exit(f"{rel}: the text to replace is there {text.count(old)} times: {old[:80]!r}")
            text = text.replace(old, new)
        if crlf:
            text = text.replace("\n", "\r\n")
        path.write_bytes(text.encode("utf-8"))
        print(rel, "edited")


if __name__ == "__main__":
    main()
