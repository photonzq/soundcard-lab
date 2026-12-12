"""lockin_units_check.js: the Lock-in page's frequency knob (knob.js; interfaces.md, Section 8.8), run on the page whole:
the dialog opened non-modally from the demodulator's button, its digits at 48 kHz (five above the point, three below),
the step's words and the line saying a step retunes at once; + sending retune for demodulator 1 at once and leaving
the field unmarked, a quick run of steps sent once and then its last value when the 50 ms are up, a digit chosen by a
click, the wheel and the arrow keys, the field held against a state that has not caught up and following one that has,
the largest value below half the rate, a form with another change waiting (the step waits for Set and says so), the
button disabled with its field, the fast demodulator's fast_retune, the PLL's start frequency waiting for Start PLL,
and Close. The clock and the timers are the check's own (Date.now and setTimeout in the page's context).

Argument: the repository root.
"""
import sys
from pathlib import Path

P = Path(sys.argv[1]) / "frontend/checks/lockin_units_check.js"

BLOCK = r'''// ---- the frequency knob (knob.js; interfaces.md, Section 8.8) --------------------------------------------------------
console.log("the page run whole: the frequency knob");
{
    page("globalThis.__now = 1e12; Date.now = () => globalThis.__now;" +
         "globalThis.__timers = []; setTimeout = (f, ms) => { __timers.push(f); return __timers.length; };");
    const later = ms => page(`globalThis.__now += ${ms}`);
    const fireTimers = () => page("__timers.splice(0).forEach(f => f())");
    const dlg = pageEls["knob-dialog"];
    dlg.show = function () { this.open = true; };
    dlg.close = function () { this.open = false; };
    const deliverK = m => page("ws").onmessage({data: JSON.stringify(m)});
    const demodRow = (on, freq = 1000) => ({on, input: "single", a: 0, b: 1, ref: "oscillator", ref_index: 0,
        freq_hz: freq, harmonic: 1, phase_deg: 0, poles: 4, tau: 0.1, periods: 1, ratio_to: -1, enbw: on ? 0.625 : 0,
        settle_s: on ? 1 : 0});
    const fastRow = on => ({on, input: 0, ref: "oscillator", tone: 0, freq_hz: 1000, harmonic: 1, phase_deg: 0, poles: 1,
                            tau: 0.005});
    const stateK = (freq = 1000) => deliverK({type: "state", status: "running", level: "ok", engine: {pid: 1},
        input: {rate: 48000, channels: 2}, output: {channels: 2}, replies: {},
        delta: {frames: 1234.5, source: "measured", stale: false, measuring: false, rate: 48000, ratio: 5, quality: 0.9,
                message: "", level_db: -20, seconds: 1, input: 0},
        lockin: {rate: 100, means: 2, stats_window: 30, messages: {},
                 demods: Array.from({length: 8}, (_, j) => demodRow(j === 0, freq)),
                 plls: [0, 1].map(() => ({on: false, channel: 0, f_start: 1000, bandwidth: 10, lock_limit: 0.05,
                                          min_amplitude: 1e-4})),
                 fast: [fastRow(true), fastRow(false)],
                 ctl: {on: false, demod: 0, quantity: "r", actuator: "amplitude", tone: 0, setpoint: 0.01, kp: 0, ki: 1,
                       out_min: 0, out_max: 0.5, slew: 0}}});
    const lastSent = () => { const s = sentNow(); return s.length ? s[s.length - 1] : null; };
    const said = m => (m ? `${m.type} ${m.action} ${m.index} ${m.freq_hz}` : "nothing");
    const digitAt = p => ({closest: () => ({dataset: {p: String(p)}})});
    for (const id of ["li-freq", "li-tau", "li-harm", "li-pf", "li-f-freq"]) delete pageEls[id].dataset.edited;
    chooseIn("li-demod", "0");
    chooseIn("li-f-n", "0");
    stateK();
    sentNow();

    pageEls["li-freq-knob"].click();
    check("the demodulator's knob button opens the dialog, not as a modal one (1 = yes)", dlg.open ? 1 : 0, 1, 0);
    checkText("the dialog's title", text("knob-title"), "Demodulator 1: frequency");
    checkText("1000 Hz at 48 kHz: five digits above the point, three below", text("knob-digits"), "01000.000");
    checkText("the hertz digit chosen first", text("knob-step"), "Step 1 Hz");
    checkText("on a fixed oscillator, nothing else waiting: a step retunes at once", text("knob-note"),
              "Each step retunes the demodulator at once.");

    pageEls["knob-plus"].click();
    checkText("+: the field", pageEls["li-freq"].value, "1001.000");
    checkText("+: retune sent at once", said(lastSent()), "lockin retune 0 1001");
    check("+: the field not marked as edited (1 = marked)", pageEls["li-freq"].dataset.edited ? 1 : 0, 0, 0);
    checkText("+: nothing waits for Set", text("li-pending"), "");

    later(10);
    pageEls["knob-plus"].click();
    pageEls["knob-plus"].click();
    checkText("two more steps within 50 ms: nothing sent yet", said(lastSent()), "nothing");
    later(40);
    fireTimers();
    checkText("when the 50 ms are up: the last value sent, once", said(lastSent()), "lockin retune 0 1003");

    later(100);
    pageEls["knob-digits"].dispatch("click", {target: digitAt(-3)});
    checkText("a click on the millihertz digit chooses it", text("knob-step"), "Step 1 mHz");
    for (let i = 0; i < 3; ++i) pageEls["knob-digits"].dispatch("wheel", {target: digitAt(-3), deltaY: -100});
    fireTimers();
    checkText("the wheel up three times over it: the field", pageEls["li-freq"].value, "1003.003");
    checkText("  and the last value sent", said(lastSent()), "lockin retune 0 1003.003");
    pageEls["knob-digits"].dispatch("wheel", {target: digitAt(-2), deltaY: 100});
    fireTimers();
    checkText("the wheel down over the 10 mHz digit: chooses it and steps it", pageEls["li-freq"].value, "1002.993");
    check("  the digit chosen (power of ten)", page("Knob.chosen()"), -2, 0);
    dlg.dispatch("keydown", {key: "ArrowLeft"});
    checkText("ArrowLeft: the next digit up", text("knob-step"), "Step 100 mHz");
    later(100);
    dlg.dispatch("keydown", {key: "ArrowUp"});
    checkText("ArrowUp: one step of it", pageEls["li-freq"].value, "1003.093");
    later(100);
    dlg.dispatch("keydown", {key: "ArrowDown"});
    checkText("ArrowDown: one step back", pageEls["li-freq"].value, "1002.993");
    sentNow();

    stateK(1000);
    checkText("a state that has not caught up: the field keeps the knob's value", pageEls["li-freq"].value, "1002.993");
    later(2000);
    stateK(1002.993);
    checkText("1.5 s after the last step the field follows the state again", pageEls["li-freq"].value, "1002.993");
    stateK(1500);
    checkText("  a frequency set elsewhere comes into the field", String(pageEls["li-freq"].value), "1500");
    checkText("  and into the open dialog", text("knob-digits"), "01500.000");

    pageEls["knob-digits"].dispatch("click", {target: digitAt(4)});
    for (let i = 0; i < 3; ++i) { later(100); pageEls["knob-plus"].click(); }
    checkText("the 10 kHz digit up three times from 1500 Hz: stops at the largest value below 24 kHz",
              pageEls["li-freq"].value, "23999.999");
    checkText("  and says so", text("knob-note"), "At the largest value, 23999.999 Hz.");
    later(100);
    pageEls["knob-minus"].click();
    checkText("-: the note goes back to what a step does", text("knob-note"), "Each step retunes the demodulator at once.");
    sentNow();

    later(2000);
    stateK(1000);
    typeIn("li-tau", 0.2);
    later(100);
    pageEls["knob-digits"].dispatch("click", {target: digitAt(0)});
    pageEls["knob-plus"].click();
    checkText("another change of the form waiting: nothing sent", said(lastSent()), "nothing");
    check("  the field marked as edited (1 = yes)", pageEls["li-freq"].dataset.edited ? 1 : 0, 1, 0);
    checkText("  the panel says Set applies it", text("li-pending"), "not applied: press Set demodulator");
    checkText("  and so does the dialog", text("knob-note"), "Not applied: press Set demodulator.");
    chooseIn("li-ref", "pll");
    check("a PLL reference: the knob's button disabled with the field (1 = disabled)",
          pageEls["li-freq-knob"].disabled ? 1 : 0, 1, 0);
    chooseIn("li-ref", "oscillator");

    later(2000);
    pageEls["li-f-freq-knob"].click();
    checkText("the fast demodulator's button: the dialog's title", text("knob-title"), "Fast demodulator 1: frequency");
    checkText("  the hertz digit chosen again for another field", text("knob-step"), "Step 1 Hz");
    pageEls["knob-plus"].click();
    checkText("  +: fast_retune sent at once", said(lastSent()), "lockin fast_retune 0 1001");

    pageEls["li-pf-knob"].click();
    checkText("the PLL's start frequency: the dialog says Start PLL applies it", text("knob-note"),
              "Not applied: press Start PLL (0 Hz: the PLL finds the frequency).");
    later(100);
    pageEls["knob-plus"].click();
    checkText("  +: nothing sent", said(lastSent()), "nothing");
    checkText("  the field", pageEls["li-pf"].value, "1001.000");
    checkText("  the PLL panel says Start PLL applies it", text("li-p-pending"), "not applied: press Start PLL");
    pageEls["knob-close"].click();
    check("Close shuts the dialog (1 = open)", dlg.open ? 1 : 0, 0, 0);
}

'''

s = P.read_text(encoding="utf-8")
nl = "\r\n" if "\r\n" in s else "\n"
anchor = 'console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");'
if s.count(anchor) != 1:
    sys.exit("anchor not found once")
s = s.replace(anchor, BLOCK.replace("\n", nl) + anchor)
P.write_text(s, encoding="utf-8", newline="")
print("ok")
