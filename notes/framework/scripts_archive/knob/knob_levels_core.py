"""knob.js for levels as well as frequencies (the user's request: the knob also for levels, in full scale or in a
calibrated unit): a target's unit may be a function (the field's label gives dBFS, dBV, dBu or V rms); a signed range
shows a sign before the digits (minus, plus, or a figure space at zero); the digits above the point follow the larger
of the bounds' magnitudes; the step's words are in kHz, Hz and mHz for Hz, in V, mV and uV for a unit in volts, and
in the unit itself otherwise (10 dBFS, 0.01 dBFS); the notes name the unit.

Argument: the repository root.
"""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "frontend/web/knob.js"
s = p.read_text(encoding="utf-8")
nl = "\r\n" if "\r\n" in s else "\n"
pairs = [
("""// A frequency stepped digit by digit, as with a knob (notes/framework/interfaces.md, Section 8.8): a small button
// beside a frequency field opens this dialog, which shows the field's value digit by digit down to 1 mHz. A digit is""",
 """// A frequency or a level stepped digit by digit, as with a knob (notes/framework/interfaces.md, Section 8.8): a small
// button beside the field opens this dialog, which shows the field's value digit by digit in the field's unit (down to
// 1 mHz for a frequency, 0.01 dB for a level in dB, 1 uV for a level in volts). A digit is"""),
("""    const decimals = () => (cfg && Number.isInteger(cfg.decimals) ? cfg.decimals : 3);""",
 """    const decimals = () => (cfg && Number.isInteger(cfg.decimals) ? cfg.decimals : 3);
    const unit = () => (cfg && (typeof cfg.unit === "function" ? cfg.unit() : cfg.unit)) || "Hz";"""),
("""    // The digits shown above the point: as many as the largest value has, at least one.
    const intDigits = () => String(Math.max(1, Math.floor(hi() / scale()))).length;
    const text = n => (n / scale()).toFixed(decimals());

    // The step of the chosen digit in words: 1 kHz, 100 Hz, 1 Hz, 10 mHz.
    function stepText(p) {
        if (p >= 3) return `${10 ** (p - 3)} kHz`;
        if (p >= 0) return `${10 ** p} Hz`;
        return `${10 ** (p + 3)} mHz`;
    }""",
 """    // The digits shown above the point: as many as the bound of larger magnitude has, at least one; a sign before them
    // where the range reaches below 0.
    const intDigits = () => String(Math.max(1, Math.floor(Math.max(Math.abs(hi()), Math.abs(lo())) / scale()))).length;
    const signed = () => lo() < 0;
    const text = n => (n / scale()).toFixed(decimals());

    // The step of the chosen digit in words: 1 kHz, 100 Hz, 10 mHz for a frequency; 1 V, 1 mV, 10 uV for volts; and in
    // the unit itself otherwise: 10 dBFS, 0.01 dBV.
    function stepText(p) {
        const u = unit();
        if (u === "Hz") {
            if (p >= 3) return `${10 ** (p - 3)} kHz`;
            if (p >= 0) return `${10 ** p} Hz`;
            return `${10 ** (p + 3)} mHz`;
        }
        if (u[0] === "V") {
            if (p >= 0) return `${10 ** p} V`;
            if (p >= -3) return `${10 ** (p + 3)} mV`;
            return `${10 ** (p + 6)} µV`;
        }
        return `${p >= 0 ? 10 ** p : (10 ** p).toFixed(-p)} ${u}`;
    }"""),
("""        const digits = String(count()).padStart(n + d, "0");
        let html = "", lead = true;""",
 """        const c = count(), digits = String(Math.abs(c)).padStart(n + d, "0");
        let html = signed() ? `<span class="knob-sign">${c < 0 ? "−" : c > 0 ? "+" : "\\u2007"}</span>` : "", lead = true;"""),
("""        $("knob-unit").textContent = cfg.unit || "Hz";""",
 """        $("knob-unit").textContent = unit();"""),
("""            limitNote = `At the largest value, ${text(n)} ${cfg.unit || "Hz"}.`;""",
 """            limitNote = `At the largest value, ${text(n)} ${unit()}.`;"""),
("""            limitNote = `At the smallest value, ${text(n)} ${cfg.unit || "Hz"}.`;""",
 """            limitNote = `At the smallest value, ${text(n)} ${unit()}.`;"""),
("""    // field and its panel stay in view. c: {title, input (the field), min (), max () (the bounds, in the field's unit),
    // decimals (3: down to 1 mHz), unit, apply (value) (the page's: retune or leave pending), status () (the line under
    // the digits: what a step does now)}.""",
 """    // field and its panel stay in view. c: {title, input (the field), min (), max () (the bounds, in the field's unit),
    // decimals (the finest digit: 3 for 1 mHz, 2 for 0.01 dB, 6 for 1 uV), unit (text, or a function giving it), apply
    // (value) (the page's: send, retune or leave pending), status () (the line under the digits: what a step does now)}."""),
]
for a, b in pairs:
    a, b = a.replace("\n", nl), b.replace("\n", nl)
    if s.count(a) != 1:
        sys.exit(f"not found once: {a[:70]!r}")
    s = s.replace(a, b)
p.write_text(s, encoding="utf-8", newline="")
print("ok")
