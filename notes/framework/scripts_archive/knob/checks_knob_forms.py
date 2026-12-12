"""Checks of the level knobs' other form (knob.js; interfaces.md, Section 8.8). page_logic_check.js: the main page's
tone level offers dBFS and FS in the Unit list; in FS, 0 dBFS reads 1.000000 and -20 dBFS 0.100000, the first digit
chosen is 0.001 FS, a step of 1e-6 FS writes the dBFS field as 20 log10(0.100001) to six decimals and sends it, and
back in dBFS the digits read -20.00 again. generator_page_check.js: with output 1 calibrated, the tone's dBV field
offers V rms, a step of 1 mV there is sent as 20 log10(V) - 20 log10(2/sqrt 2) dBFS; the field in volts offers dBV.
lockin_units_check.js: no Unit list for a frequency.

Argument: the repository root.
"""
import sys
from pathlib import Path

C = Path(sys.argv[1]) / "frontend/checks"

MAIN_ANCHOR = '''    delete queryAll["#outs input"];
    fire("knob-close");
    run("setTimeout = globalThis.__setTimeout");
}'''
MAIN = r'''    // the Unit list: the level as its absolute value in FS
    check(`the level offers dBFS and FS in the Unit list (1 = yes)`,
          !elements["knob-form"].hidden && elements["knob-unit"].hidden &&
          elements["knob-form"].innerHTML === '<option value="0">dBFS</option><option value="1">FS</option>' ? 1 : 0, 1, 0);
    elements["knob-form"].value = "1";
    fire("knob-form");
    check(`in FS: 0 dBFS reads 1.000000, the 0.001 FS digit chosen ("${kt("knob-digits")}", "${kt("knob-step")}")`,
          kt("knob-digits") === "1.000000" && kt("knob-step") === "Step 0.001 FS" ? 1 : 0, 1, 0);
    elements["level"].value = "-20";
    run("Knob.refresh()");
    check(`in FS: -20 dBFS reads 0.100000 ("${kt("knob-digits")}")`, kt("knob-digits") === "0.100000" ? 1 : 0, 1, 0);
    run("Knob.choose(-6)");
    n0 = sent.length;
    fire("knob-plus");
    const lin = +(20 * Math.log10(0.100001)).toFixed(6);
    m = sent[sent.length - 1];
    check(`+1e-6 FS: the dBFS field holds 20 log10(0.100001) to six decimals ("${elements["level"].value}")`,
          elements["level"].value === String(lin) ? 1 : 0, 1, 0);
    check("  and it is sent (dBFS)", sent.length - n0 === 1 ? m.dbfs : NaN, 20 * Math.log10(0.100001), 1e-6);
    elements["knob-form"].value = "0";
    fire("knob-form");
    check(`back in dBFS: the digits ("${kt("knob-digits")}")`, kt("knob-digits") === "−020.00" ? 1 : 0, 1, 0);
'''

GEN_ANCHOR = '''    fire(elements["t-volts-knob"], "click");
    check(`the volts knob: unit "V rms" ("${elements["knob-unit"].textContent}")`,'''
GEN = r'''    // the Unit list: the dBV field as V rms
    check("the dBV field offers V rms in the Unit list (1 = yes)",
          elements["knob-form"].innerHTML === '<option value="0">dBV</option><option value="1">V rms</option>' ? 1 : 0, 1, 0);
    elements["knob-form"].value = "1";
    fire(elements["knob-form"], "change");
    const x0 = Number(elements["knob-digits"].textContent);
    check(`  in V rms: 10^(L/20) V, the 1 mV digit chosen ("${elements["knob-digits"].textContent}", "${elements["knob-step"].textContent}")`,
          Math.abs(x0 - 10 ** (parseFloat(elements["t-level"].value) / 20)) < 5e-7 &&
          elements["knob-step"].textContent === "Step 1 mV" ? 1 : 0, 1, 0);
    fire(elements["knob-plus"], "click");
    check("  +1 mV: sent as 20 log10(V) - 20 log10(2/sqrt 2) dBFS", last("tone").dbfs, 20 * Math.log10(x0 + 0.001) - DBV1, 1e-5);
    elements["knob-form"].value = "0";
    fire(elements["knob-form"], "change");
'''
GEN_V_ANCHOR = '''    run("Knob.choose(-6)");
    check(`  the microvolt digit ("${elements["knob-step"].textContent}")`'''
GEN_V = r'''    check("the volts field offers dBV in the Unit list (1 = yes)",
          elements["knob-form"].innerHTML === '<option value="0">V rms</option><option value="1">dBV</option>' ? 1 : 0, 1, 0);
'''

LI_ANCHOR = '''    checkText("the hertz digit chosen first", text("knob-step"), "Step 1 Hz");'''
LI = '''    check("a frequency: no Unit list (1 = hidden)", pageEls["knob-form"].hidden ? 1 : 0, 1, 0);
'''

for name, anchor, block in [("page_logic_check.js", MAIN_ANCHOR, MAIN), ("generator_page_check.js", GEN_ANCHOR, GEN),
                            ("generator_page_check.js", GEN_V_ANCHOR, GEN_V), ("lockin_units_check.js", LI_ANCHOR, LI)]:
    p = C / name
    s = p.read_text(encoding="utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    a = anchor.replace("\n", nl)
    if s.count(a) != 1:
        sys.exit(f"{name}: anchor not found once: {anchor[:50]!r}")
    s = s.replace(a, block.replace("\n", nl) + a)
    p.write_text(s, encoding="utf-8", newline="")
    print("patched", name)
