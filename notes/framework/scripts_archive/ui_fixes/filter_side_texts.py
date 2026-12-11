"""The Filters page's type descriptions per side, and the Gaussian FIR's unused Order row hidden (ui_audit.md, FLT-19;
hiding was the user's choice). The high-pass descriptions said what a low-pass step does ("16 % at order 8"); a
high-pass step is followed by an undershoot instead. Its numbers, from SciPy's digital designs at 48 kHz (Butterworth;
Bessel normalised to -3 dB at the corner as the gateway's besselap_mag), with the step's undershoot below zero and the
time after which the output stays within 1 % of zero:

    Butterworth  order 2: 20.8 %, 0.82 periods of the corner; order 4: 35.0 %, 1.85 periods (92.6 ms at 20 Hz)
    Bessel       order 2: 16.3 %, 1.16 periods;               order 4: 29.2 %, 2.11 periods (105.7 ms at 20 Hz)

(the same at 1 Hz in periods: far below the sample rate the bilinear transform changes nothing). Edits filters.js,
filters.html and the page's check, each by exact text replacement in the file's own line endings.
Run from the repository root:

    python notes/framework/scripts_archive/ui_fixes/filter_side_texts.py
"""
import sys

HP_BUTTER = ("The flattest passband for its order, with a monotonic response. After a step, such as an offset that "
             "appears, the output falls through zero and undershoots by 35 % of the step at order 4 (21 % at order 2), "
             "and stays within 1 % of zero after about 1.9 periods of the corner (93 ms at 20 Hz). The usual band "
             "limit of an audio analyser.")
HP_BESSEL = ("The analog Bessel imitated by the bilinear transform: its response falls more gradually around the corner "
             "than the Butterworth's, so the passband just above the corner is lower. After a step the output still "
             "falls through zero and undershoots by 29 % at order 4 (16 % at order 2), and stays within 1 % of zero "
             "after about 2.1 periods of the corner (106 ms at 20 Hz).")


def js_lines(text, indent, width=120):
    """A JavaScript string literal split over lines joined with +, each at most width characters."""
    words, lines, cur = text.split(" "), [], ""
    room = width - indent - 4
    for w in words:
        if cur and len(cur) + 1 + len(w) > room:
            lines.append(cur + " ")
            cur = w
        else:
            cur = f"{cur} {w}" if cur else w
    lines.append(cur)
    pad = " " * indent
    return (" +\n" + pad).join('"' + s.replace('"', '\\"') + '"' for s in lines)


EDITS = {
    "frontend/web/filters.js": [
        ("const DESCRIPTIONS = {\n",
         "// The types' descriptions, per side (ui_audit.md, FLT-19): a high-pass step undershoots where a low-pass step\n"
         "// overshoots (the numbers in scripts_archive/ui_fixes/filter_side_texts.py).\n"
         "const DESCRIPTIONS = {highpass: {\n"
         "    butterworth: " + js_lines(HP_BUTTER, 8) + ",\n"
         "    bessel: " + js_lines(HP_BESSEL, 8) + ",\n"
         "}, lowpass: {\n"),
        ('        "stopband is gentle; at most 255 taps, so its corner must be at least about the sample rate over 240.",\n'
         "};\n",
         '        "stopband is gentle; at most 255 taps, so its corner must be at least about the sample rate over 240.",\n'
         "}};\n"),
        ("    $(`f-${side}-order`).disabled = !on || type === \"gaussian\";\n",
         "    // the Gaussian FIR has no order: its row is hidden, and the corner's row moves up (FLT-19)\n"
         "    $(`f-${side}-order`).disabled = !on;\n"
         "    $(`f-${side}-order`).hidden = type === \"gaussian\";\n"
         "    $(`f-${side}-order-label`).hidden = type === \"gaussian\";\n"),
        ("    $(`f-${side}-desc`).textContent = DESCRIPTIONS[type] || \"\";\n",
         "    $(`f-${side}-desc`).textContent = DESCRIPTIONS[side][type] || \"\";\n"),
    ],
    "frontend/web/filters.html": [
        ('<span id="f-highpass-desc" class="info-pop" popover="manual">The flattest passband for its order, with a '
         'monotonic response; a step overshoots (16 % at order 8, more near half the sample rate). The usual band limit '
         'of an audio analyser.</span>',
         '<span id="f-highpass-desc" class="info-pop" popover="manual">' + HP_BUTTER + '</span>'),
        ('<label for="f-highpass-order">Order</label>', '<label for="f-highpass-order" id="f-highpass-order-label">Order</label>'),
        ('<label for="f-lowpass-order">Order</label>', '<label for="f-lowpass-order" id="f-lowpass-order-label">Order</label>'),
    ],
    "frontend/checks/filters_page_check.js": [
        ('console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");\n',
         '// FLT-19: the descriptions per side, and the Gaussian FIR\'s Order row hidden\n'
         'elements["f-highpass-on"].checked = true;\n'
         'elements["f-highpass-type"].value = "butterworth";\n'
         'fire("f-highpass-type", "change");\n'
         'check("FLT-19: the high-pass Butterworth\'s description gives its undershoot, not a low-pass overshoot (1 = yes)",\n'
         '      /undershoots by 35 % of the step at order 4/.test(elements["f-highpass-desc"].textContent) &&\n'
         '          !/16 %/.test(elements["f-highpass-desc"].textContent) ? 1 : 0, 1, 0);\n'
         'elements["f-lowpass-on"].checked = true;\n'
         'elements["f-lowpass-type"].value = "butterworth";\n'
         'fire("f-lowpass-type", "change");\n'
         'check("FLT-19: the low-pass Butterworth\'s keeps its overshoot (1 = yes)",\n'
         '      /16 % at order 8/.test(elements["f-lowpass-desc"].textContent) ? 1 : 0, 1, 0);\n'
         'check("FLT-19: with Butterworth the Order row shows (1 = yes)",\n'
         '      !elements["f-lowpass-order"].hidden && !elements["f-lowpass-order-label"].hidden ? 1 : 0, 1, 0);\n'
         'elements["f-lowpass-type"].value = "gaussian";\n'
         'fire("f-lowpass-type", "change");\n'
         'check("FLT-19: with the Gaussian FIR the Order row is hidden, list and label (1 = yes)",\n'
         '      elements["f-lowpass-order"].hidden && elements["f-lowpass-order-label"].hidden ? 1 : 0, 1, 0);\n'
         'elements["f-lowpass-type"].value = "butterworth";\n'
         'fire("f-lowpass-type", "change");\n'
         '\n'
         'console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");\n'),
    ],
}


def main():
    texts = {}
    for path, edits in EDITS.items():
        text = open(path, encoding="utf-8", newline="").read()
        eol = "\r\n" if "\r\n" in text else "\n"
        for old, new in edits:
            old, new = old.replace("\n", eol), new.replace("\n", eol)
            if text.count(old) != 1:
                sys.exit(f"{path}: {text.count(old)} matches of {old[:70]!r}; nothing written")
            text = text.replace(old, new)
        texts[path] = text
    for path, text in texts.items():
        open(path, "w", encoding="utf-8", newline="").write(text)
        print(f"{path}: {len(EDITS[path])} edits")


if __name__ == "__main__":
    main()
