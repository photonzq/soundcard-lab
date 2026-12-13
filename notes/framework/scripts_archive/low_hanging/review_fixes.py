"""Fixes from the screenshots of render_low_hanging.py (framework_plan.md, Section 51).

- The pulse rows: a trace counts as a pulse train only when at least half of its samples lie within a tenth of the
  step from the low or the high level; otherwise every pulse value, the levels included, is none. Through the air the
  rows gave a 137 % overshoot and a rise time for noise and hum. In the gateway (measure.cpp), in the Python reference
  of reference_pulse_reject.py, and in the Measurements bubble (index.html, and main_page_features.py's text).
- The correlation's delay line on two lines (it was cut in the side panel), the band's rms to four significant figures
  (0.0006 FS said little), and shorter labels for two check boxes, which wrapped.

Each edit replaces text that must occur exactly once, unless its new text is there already: a second run changes
nothing. The files keep their line ends.

Usage: python review_fixes.py <repository root>
"""
import sys
from pathlib import Path

OLD_BUBBLE = (
    "Where the \"\n    \"two levels lie less than a tenth of the peak to peak apart the trace has no edges and the rows show \\\"-\\\"; on a \"\n"
    "    \"sine the levels lie near its peaks and the edges are the slopes of the sine. ")
NEW_BUBBLE = (
    "The trace \"\n    \"counts as a pulse train only when at least half of its samples lie within \" + inline(mn(\"0.1\"), AV) + \" of \"\n"
    "    \"one of the two levels (a square wave or a train of pulses, not a sine or noise); otherwise every pulse row \"\n"
    "    \"shows \\\"-\\\". ")
HTML_OLD = ("Where the two levels lie less than a tenth of the peak to peak apart the trace has no edges and the rows show "
            "\"-\"; on a sine the levels lie near its peaks and the edges are the slopes of the sine. ")
HTML_NEW = ("The trace counts as a pulse train only when at least half of its samples lie within "
            '<math xmlns="http://www.w3.org/1998/Math/MathML" display="inline"><mrow><mn>0.1</mn><mi>A</mi></mrow></math>'
            " of one of the two levels (a square wave or a train of pulses, not a sine or noise); otherwise every pulse "
            "row shows \"-\". ")

EDITS = {
    "gateway/src/measure.cpp": [
        ("// interpolated between frames; the width runs from the first rising crossing of 50 % to the next falling one.\n",
         "// interpolated between frames; the width runs from the first rising crossing of 50 % to the next falling one. A\n"
         "// trace is a pulse train only when at least half of its samples lie within a tenth of the step from one of the two\n"
         "// levels (a square wave or pulses, not a sine or noise); otherwise every value, the levels too, is none.\n"),
        ("    const double low = w->min + (lo + 0.5) * w->pp / bins, high = w->min + (hi + 0.5) * w->pp / bins;\n"
         "    w->low = low;\n"
         "    w->high = high;\n"
         "    const double step = high - low;\n"
         "    if (!(step > 0.1 * w->pp)) return;  // no two states: not a pulse\n",
         "    const double low = w->min + (lo + 0.5) * w->pp / bins, high = w->min + (hi + 0.5) * w->pp / bins;\n"
         "    const double step = high - low;\n"
         "    if (!(step > 0.1 * w->pp)) return;  // no two states: not a pulse\n"
         "    uint64_t settled = 0;\n"
         "    for (uint64_t i = 0; i < n; ++i)\n"
         "        if (std::fabs(y[i] - low) <= 0.1 * step || std::fabs(y[i] - high) <= 0.1 * step) ++settled;\n"
         "    if (2 * settled < n) return;  // mostly between the levels: not a pulse train\n"
         "    w->low = low;\n"
         "    w->high = high;\n"),
    ],
    "notes/framework/scripts_archive/low_hanging/reference_pulse_reject.py": [
        ("    low, high = mn + (lo + 0.5) * pp / 100, mn + (hi + 0.5) * pp / 100\n"
         "    out[\"low\"], out[\"high\"] = low, high\n"
         "    step = high - low\n"
         "    if not step > 0.1 * pp:\n"
         "        return out\n",
         "    low, high = mn + (lo + 0.5) * pp / 100, mn + (hi + 0.5) * pp / 100\n"
         "    step = high - low\n"
         "    if not step > 0.1 * pp:\n"
         "        return out\n"
         "    settled = np.count_nonzero((np.abs(y - low) <= 0.1 * step) | (np.abs(y - high) <= 0.1 * step))\n"
         "    if 2 * settled < len(y):  # mostly between the levels: not a pulse train\n"
         "        return out\n"
         "    out[\"low\"], out[\"high\"] = low, high\n"),
        ("   (none beyond 100 %, where the two do not belong to one pulse train).\n",
         "   (none beyond 100 %, where the two do not belong to one pulse train). A trace with fewer than half of its samples\n"
         "   within a tenth of the step from one of the two levels is no pulse train: every value is none.\n"),
    ],
    "frontend/web/index.html": [
        (HTML_OLD, HTML_NEW),
        ('<p id="corr-info" class="small value msg-line"></p>', '<p id="corr-info" class="small value msg-line-2"></p>'),
        ('<label for="avg-reject">Leave out clipped FFT frames<button', '<label for="avg-reject">Skip clipped frames<button'),
        ('<label for="band-on">Show the band\'s power</label>', '<label for="band-on">Measure the band</label>'),
    ],
    "notes/framework/scripts_archive/low_hanging/main_page_features.py": [
        (OLD_BUBBLE, NEW_BUBBLE),
        ('<p id="corr-info" class="small value msg-line"></p>', '<p id="corr-info" class="small value msg-line-2"></p>'),
        ('<label for="avg-reject">Leave out clipped FFT frames<button', '<label for="avg-reject">Skip clipped frames<button'),
        ('<label for="band-on">Show the band\'s power</label>', '<label for="band-on">Measure the band</label>'),
        ("`${fnum(rms.value, 3, 4, false)} ${rms.unit} rms</div>`;",
         "`${fnum(rms.value, 3, sigDecimals(rms.value), false)} ${rms.unit} rms</div>`;"),
    ],
    "frontend/web/app.js": [
        ("`${fnum(rms.value, 3, 4, false)} ${rms.unit} rms</div>`;",
         "`${fnum(rms.value, 3, sigDecimals(rms.value), false)} ${rms.unit} rms</div>`;"),
    ],
}


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    root = Path(sys.argv[1])
    for rel, edits in EDITS.items():
        p = root / rel
        raw = p.read_text(encoding="utf-8")
        crlf = "\r\n" in raw
        s = raw.replace("\r\n", "\n")
        done = 0
        for old, new in edits:
            if new in s:
                continue
            if s.count(old) != 1:
                sys.exit(f"{rel}: {s.count(old)} places for {old[:60]!r}; stopped")
            s = s.replace(old, new)
            done += 1
        if done:
            p.write_text(s.replace("\n", "\r\n") if crlf else s, encoding="utf-8", newline="")
        print(f"{rel}: {done} edits")


if __name__ == "__main__":
    main()
