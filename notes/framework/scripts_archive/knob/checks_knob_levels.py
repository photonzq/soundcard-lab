"""page_logic_check.js and generator_page_check.js: the level knobs (knob.js; interfaces.md, Section 8.8).
Main page: the tone generator's level in dBFS with its sign and three digits above the point, a step while the tone
is off (kept for Start tone) and while it plays (sent), the smallest value 160 dB below full scale and the largest,
0 dBFS shown with a blank sign. Generator page: source 3's level in dBFS sent with the source's settings; with output 1
calibrated (K = 2), the tone dialog's level in dBV (the step sent in dBFS, less 20 log10(2/sqrt 2)) and its field in
V rms stepped by 1 uV and kept to the microvolt (not written back with four significant figures), sent as
20 log10(V / (K / sqrt 2)) dBFS, the dBV field written from it. In these blocks the stand-in's timers run at once.

Argument: the repository root.
"""
import sys
from pathlib import Path

C = Path(sys.argv[1]) / "frontend/checks"

MAIN = r'''// ---- the tone generator's level knob (knob.js; interfaces.md, Section 8.8) -------------------------------------------
console.log("the tone generator's level knob");
{
    run("globalThis.__setTimeout = setTimeout; setTimeout = f => { f(); return 1; }");
    deliver(JSON.stringify(state0));  // the tone off at -20 dBFS
    elements["level"].dataset = {};
    elements["level"].value = "-20";
    fire("level-knob");
    const kt = id => elements[id].textContent;
    check(`the level's dialog: title, unit, digits with their sign ("${kt("knob-title")}", "${kt("knob-unit")}", "${kt("knob-digits")}")`,
          kt("knob-title") === "Tone 1: peak level" && kt("knob-unit") === "dBFS" && kt("knob-digits") === "−020.00" ? 1 : 0,
          1, 0);
    check(`the step's words in the unit ("${kt("knob-step")}")`, kt("knob-step") === "Step 1 dBFS" ? 1 : 0, 1, 0);
    let n0 = sent.length;
    fire("knob-plus");
    check(`the tone off, +: -19.00 kept for Start tone, nothing sent, marked as edited ("${elements["level"].value}")`,
          elements["level"].value === "-19.00" && sent.length === n0 && elements["level"].dataset.edited ? 1 : 0, 1, 0);
    deliver(JSON.stringify(Object.assign({}, state0, {tone: {on: true, freq_hz: 1000, dbfs: -19, channels: 1,
                                                             applied_dbfs: -19, message: ""}})));
    queryAll["#outs input"] = [{checked: true}, {checked: false}];
    n0 = sent.length;
    fire("knob-plus");
    let m = sent[sent.length - 1];
    check("the tone playing, +: the tone message with -18 dBFS (1 = yes)",
          sent.length - n0 === 1 && m.type === "tone" && m.dbfs === -18 ? 1 : 0, 1, 0);
    run("Knob.choose(2)");
    fire("knob-minus");
    fire("knob-minus");
    m = sent[sent.length - 1];
    check(`the 100 dB digit down twice from -18: stops at -160 dBFS and says so ("${kt("knob-note")}")`,
          elements["level"].value === "-160.00" && m.dbfs === -160 &&
          kt("knob-note") === "At the smallest value, -160.00 dBFS." ? 1 : 0, 1, 0);
    elements["level"].value = "-0.5";
    run("Knob.choose(0)");
    fire("knob-plus");
    check(`from -0.5 dBFS, +1 dB: stops at 0 dBFS, its sign blank ("${kt("knob-digits")}")`,
          elements["level"].value === "0.00" && kt("knob-digits") === " 000.00" &&
          kt("knob-note") === "At the largest value, 0.00 dBFS." ? 1 : 0, 1, 0);
    delete queryAll["#outs input"];
    fire("knob-close");
    run("setTimeout = globalThis.__setTimeout");
}

'''

GEN_SOURCE_ANCHOR = '''fire(btnU[4], "click");
check("source 4's DC value in V: K x 0.25 FS", parseFloat(elements["d-value"].value), 0.5, 1e-12);'''
GEN_SOURCE = r'''// the source dialog's level knob, in dBFS (knob.js; interfaces.md, Section 8.8)
{
    run("globalThis.__setTimeout = setTimeout; setTimeout = f => { f(); return 1; }");
    fire(elements["d-level-knob"], "click");
    check(`source 3's level knob: unit dBFS, digits "−020.00" ("${elements["knob-unit"].textContent}", "${elements["knob-digits"].textContent}")`,
          elements["knob-unit"].textContent === "dBFS" && elements["knob-digits"].textContent === "−020.00" ? 1 : 0, 1, 0);
    const n0 = sentOf("source");
    fire(elements["knob-plus"], "click");
    check("+: source 3's settings sent with -19 dB (1 = yes)",
          sentOf("source") === n0 + 1 && last("source").level_db === -19 ? 1 : 0, 1, 0);
    fire(elements["knob-close"], "click");
    run("setTimeout = globalThis.__setTimeout");
}
'''

GEN_TONE_ANCHOR = '''elements["t-volts"].value = "0.5";
fire(elements["t-volts"], "change");'''
GEN_TONE = r'''// the tone dialog's level knobs in dBV and in volts (knob.js; interfaces.md, Section 8.8)
{
    run("globalThis.__setTimeout = setTimeout; setTimeout = f => { f(); return 1; }");
    fire(elements["t-level-knob"], "click");
    const lv0 = parseFloat(elements["t-level"].value);
    const signedDigits = (v, ints, d) => (v < 0 ? "−" : v > 0 ? "+" : " ") + Math.abs(v).toFixed(d).padStart(ints + 1 + d, "0");
    check(`the level knob in dBV: unit and digits ("${elements["knob-unit"].textContent}", "${elements["knob-digits"].textContent}")`,
          elements["knob-unit"].textContent === "dBV" && elements["knob-digits"].textContent === signedDigits(lv0, 3, 2) ? 1 : 0,
          1, 0);
    fire(elements["knob-plus"], "click");
    check(`+1 dB in dBV: the field ("${elements["t-level"].value}")`, parseFloat(elements["t-level"].value), lv0 + 1, 1e-9);
    check("  sent in dBFS, less 20 log10(2/sqrt 2) dB (dBFS)", last("tone").dbfs, lv0 + 1 - DBV1, 1e-9);
    fire(elements["t-volts-knob"], "click");
    check(`the volts knob: unit "V rms" ("${elements["knob-unit"].textContent}")`,
          elements["knob-unit"].textContent === "V rms" ? 1 : 0, 1, 0);
    run("Knob.choose(-6)");
    check(`  the microvolt digit ("${elements["knob-step"].textContent}")`, elements["knob-step"].textContent === "Step 1 µV" ? 1 : 0,
          1, 0);
    const v0 = parseFloat(elements["t-volts"].value), want = Math.round((v0 + 1e-6) * 1e6) / 1e6;
    fire(elements["knob-plus"], "click");
    check(`  +1 uV: the field kept to the microvolt ("${elements["t-volts"].value}")`,
          elements["t-volts"].value === want.toFixed(6) ? 1 : 0, 1, 0);
    check("  sent as 20 log10(V / (K / sqrt 2)) dBFS", last("tone").dbfs, 20 * Math.log10(want / (2 / Math.SQRT2)), 1e-9);
    check("  the dBV field written from it (dBV)", parseFloat(elements["t-level"].value),
          20 * Math.log10(want / (2 / Math.SQRT2)) + DBV1, 0.005);
    fire(elements["knob-close"], "click");
    run("setTimeout = globalThis.__setTimeout");
}
'''

for name, anchor, block in [
    ("page_logic_check.js", 'console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");', MAIN),
    ("generator_page_check.js", GEN_SOURCE_ANCHOR, GEN_SOURCE),
    ("generator_page_check.js", GEN_TONE_ANCHOR, GEN_TONE),
]:
    p = C / name
    s = p.read_text(encoding="utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    a = anchor.replace("\n", nl)
    if s.count(a) != 1:
        sys.exit(f"{name}: anchor not found once: {anchor[:50]!r}")
    s = s.replace(a, block.replace("\n", nl) + a)
    p.write_text(s, encoding="utf-8", newline="")
    print("patched", name)
