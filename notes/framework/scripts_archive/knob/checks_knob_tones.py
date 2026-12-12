"""page_logic_check.js and generator_page_check.js: the tone frequency knob (knob.js; interfaces.md, Section 8.8).
Main page: the dialog from the tone generator's button, its digits at a 48 kHz output, a tone that is off keeping the
stepped value for Start tone (nothing sent, the field marked as edited), a playing tone retuned at each step (the
tone message with the new frequency), a digit chosen, and Close. Generator page: the tone dialog's button, the dialog's
title and digits, a step sending the tone's settings with the new frequency, and Close.

Argument: the repository root.
"""
import sys
from pathlib import Path

C = Path(sys.argv[1]) / "frontend/checks"

MAIN = r'''// ---- the tone generator's frequency knob (knob.js; interfaces.md, Section 8.8) ---------------------------------------
console.log("the tone generator's frequency knob");
{
    elements["knob-dialog"].show = function () { this.open = true; };
    elements["knob-dialog"].close = function () { this.open = false; };
    deliver(JSON.stringify(state0));  // the tone off at 1000 Hz; a 48 kHz output
    elements["freq"].dataset = {};
    elements["freq"].value = "1000";
    fire("freq-knob");
    check("the tone's knob button opens the dialog, not as a modal one (1 = yes)", elements["knob-dialog"].open ? 1 : 0, 1, 0);
    check(`the dialog's title ("${elements["knob-title"].textContent}")`,
          elements["knob-title"].textContent === "Tone 1: frequency" ? 1 : 0, 1, 0);
    check(`1000 Hz at a 48 kHz output: five digits above the point, three below ("${elements["knob-digits"].textContent}")`,
          elements["knob-digits"].textContent === "01000.000" ? 1 : 0, 1, 0);
    check(`the tone off: the dialog says Start tone plays it ("${elements["knob-note"].textContent}")`,
          elements["knob-note"].textContent === "The tone is off: Start tone plays this frequency." ? 1 : 0, 1, 0);
    let n0 = sent.length;
    fire("knob-plus");
    check(`the tone off, +: the field ("${elements["freq"].value}")`, elements["freq"].value === "1001.000" ? 1 : 0, 1, 0);
    check("the tone off, +: nothing sent (messages)", sent.length - n0, 0, 0);
    check("the tone off, +: the field kept for Start tone, marked as edited (1 = yes)",
          elements["freq"].dataset.edited ? 1 : 0, 1, 0);
    deliver(JSON.stringify(Object.assign({}, state0, {tone: {on: true, freq_hz: 1001, dbfs: -20, channels: 1,
                                                             applied_dbfs: -20, message: ""}})));
    check(`the tone playing: the dialog says a step retunes it ("${elements["knob-note"].textContent}")`,
          elements["knob-note"].textContent === "Each step retunes the tone (a short cross-fade)." ? 1 : 0, 1, 0);
    queryAll["#outs input"] = [{checked: true}, {checked: false}];
    run("Knob.choose(-1)");
    check(`the 100 mHz digit chosen ("${elements["knob-step"].textContent}")`,
          elements["knob-step"].textContent === "Step 100 mHz" ? 1 : 0, 1, 0);
    n0 = sent.length;
    fire("knob-plus");
    const m = sent[sent.length - 1];
    check("the tone playing, +: one tone message with 1001.1 Hz, on (1 = yes)",
          sent.length - n0 === 1 && m.type === "tone" && m.on === true && m.freq_hz === 1001.1 ? 1 : 0, 1, 0);
    delete queryAll["#outs input"];
    fire("knob-close");
    check("Close shuts the dialog (1 = open)", elements["knob-dialog"].open ? 1 : 0, 0, 0);
}

'''

GEN = r'''// ---- the tone dialog's frequency knob (knob.js; interfaces.md, Section 8.8) ----------------------------------------
{
    elements["knob-dialog"].show = function () { this.open = true; };
    elements["knob-dialog"].close = function () { this.open = false; };
    fire(buttons[0], "click");  // the tone generator's settings: the tone dialog for tone 1
    elements["t-freq"].value = "1000";
    fire(elements["t-freq-knob"], "click");
    check("the tone dialog's knob button opens the knob dialog, not as a modal one (1 = yes)",
          elements["knob-dialog"].open ? 1 : 0, 1, 0);
    check(`its title ("${elements["knob-title"].textContent}")`,
          elements["knob-title"].textContent === "Tone 1: frequency" ? 1 : 0, 1, 0);
    check(`1000 Hz at a 48 kHz output: five digits above the point, three below ("${elements["knob-digits"].textContent}")`,
          elements["knob-digits"].textContent === "01000.000" ? 1 : 0, 1, 0);
    const n0 = sent.length;
    fire(elements["knob-plus"], "click");
    const m = sent[sent.length - 1];
    check(`+: the field ("${elements["t-freq"].value}")`, elements["t-freq"].value === "1001.000" ? 1 : 0, 1, 0);
    check("+: the tone's settings sent with 1001 Hz, for tone 1 (1 = yes)",
          sent.length - n0 === 1 && m.type === "tone" && m.freq_hz === 1001 && m.index === undefined ? 1 : 0, 1, 0);
    fire(elements["knob-close"], "click");
    check("Close shuts the knob dialog (1 = open)", elements["knob-dialog"].open ? 1 : 0, 0, 0);
    (docListeners.keydown || []).forEach(fn => fn({key: "Escape", defaultPrevented: false}));
}

'''

for name, anchor, block, before in [
    ("page_logic_check.js", 'console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");', MAIN, True),
    ("generator_page_check.js", "// ---- no output stream ---", GEN, True),
]:
    p = C / name
    s = p.read_text(encoding="utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    if s.count(anchor) != 1:
        sys.exit(f"{name}: anchor not found once")
    s = s.replace(anchor, block.replace("\n", nl) + anchor)
    p.write_text(s, encoding="utf-8", newline="")
    print("patched", name)
