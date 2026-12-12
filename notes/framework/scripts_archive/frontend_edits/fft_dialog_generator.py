"""The Generator page's script for the FFT length and window dialog (web/fftdialog.js): the preview of the output as
the dialog's target (the output's rate, the preview's fixed overlap of 50 %), the buttons' text and the resolution
line, updated wherever the preview's settings are shown (previewFields), and the points and noise bandwidth in the
output spectrum's heading and the preview settings' summary.

Argument: the repository root.
"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "frontend" / "web" / "generator.js"
s = p.read_text(encoding="utf-8")
edits = [
    # the summary and the buttons, wherever the preview's settings are shown
    ("""        `; FFT ${$("pv-nfft").value}, ${WINDOW_NAMES[$("pv-window").value]}; ` +
        (avg > 0 ? `exponential average of ${avg}` : "no average");
    $("pv-sum").title = $("pv-sum").textContent;
}""",
     """        `; FFT ${$("pv-nfft").value} points, ${WINDOW_NAMES[$("pv-window").value]}` + pvEnbwText() + "; " +
        (avg > 0 ? `exponential average of ${avg}` : "no average");
    $("pv-sum").title = $("pv-sum").textContent;
    showPvFft();
}

// The preview's FFT length and window, chosen in the dialog of fftdialog.js (interfaces.md, Section 8.6): the output's
// rate; the preview's frames overlap by half, a fixed setting of the gateway (preview.cpp). The lists stay in the page,
// hidden, as the settings' store.
const outputRateKnown = () => (state && state.output && state.output.rate > 0 ? state.output.rate : 0);
const PV_FFT = {title: "Output spectrum: FFT length and window", length: $("pv-nfft"), window: $("pv-window"),
                changed: () => {
                    previewFields();
                    timeFrame = null;
                    specFrame = null;
                    sendPreview();
                    requestDraw();
                },
                rate: outputRateKnown, overlap: () => 0.5, overlapFixed: true, source: "output", frameWord: "frame"};

function pvEnbwText() {
    const rate = outputRateKnown(), n = parseInt($("pv-nfft").value, 10);
    return rate > 0 && n > 0 ? `, ENBW ${FftDialog.fmtHz(FftDialog.enbwBins($("pv-window").value) * rate / n)}` : "";
}

// The buttons' text and the line under them (bin spacing and noise bandwidth); an open dialog follows.
function showPvFft() {
    $("pv-nfft-pick").textContent = `${$("pv-nfft").value} points`;
    const w = $("pv-window"), o = Array.from(w.options || []).find(x => x.value === w.value);
    $("pv-window-pick").textContent = o ? (o.text || o.textContent || w.value) : w.value;
    $("pv-window-pick").title = $("pv-window-pick").textContent;
    $("pv-res").textContent = FftDialog.resolutionText(parseInt($("pv-nfft").value, 10), w.value, outputRateKnown());
    FftDialog.refresh();
}"""),
    # the output spectrum's heading
    ("""        const fi = `bin width ${m.bin_hz.toFixed(3)} Hz, ${fnum(m.segments, 6, 0, false)} FFT frames averaged`;""",
     """        const n = Math.round(outputRate() / m.bin_hz);
        const fi = `${n} points \\u00b7 bin ${FftDialog.fmtHz(m.bin_hz)} \\u00b7 ` +
            `ENBW ${FftDialog.fmtHz(FftDialog.enbwBins($("pv-window").value) * m.bin_hz)}, ` +
            `${fnum(m.segments, 6, 0, false)} FFT frames averaged`;"""),
    # the buttons open the dialog
    ("""$("pv-vrange").addEventListener("change", requestDraw);""",
     """$("pv-vrange").addEventListener("change", requestDraw);
$("pv-nfft-pick").addEventListener("click", () => FftDialog.open(PV_FFT, $("pv-nfft-pick")));
$("pv-window-pick").addEventListener("click", () => FftDialog.open(PV_FFT, $("pv-window-pick")));"""),
]
for old, new in edits:
    if s.count(old) != 1:
        sys.exit(f"generator.js: expected one match: {old[:70]!r}")
    s = s.replace(old, new)
p.write_text(s, encoding="utf-8", newline="")
print("generator.js: edits applied")
