"""The main page's script for the FFT length and window dialog (web/fftdialog.js): the dialog's two targets (the
spectrum and the spectrogram), the buttons' text and the resolution line under them, the dialog kept up to date with
the state, and the points and noise bandwidth in the plots' headings and the folded boxes' summaries. The windows'
noise bandwidths come from fftdialog.js, no longer from a table of app.js's own.

Argument: the repository root.
"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "frontend" / "web" / "app.js"
s = p.read_text(encoding="utf-8")
edits = [
    # one table of the windows' noise bandwidths, fftdialog.js's
    ("""const WINDOW_ENBW = {rect: 1.0, hann: 1.5, blackmanharris: 2.004352935723232,
                     flattop: 3.770290104008657, blackmanharris7: 2.631905310326395};

function spectrumEnbw() {
    if (state && state.spectrum && state.spectrum.enbw_bins > 0) return state.spectrum.enbw_bins;
    return WINDOW_ENBW[$("window").value] || 1.5;
}
""",
     """function spectrumEnbw() {
    if (state && state.spectrum && state.spectrum.enbw_bins > 0) return state.spectrum.enbw_bins;
    return FftDialog.enbwBins($("window").value);
}

// The FFT length and window of the spectrum and the spectrogram, chosen in the dialog of fftdialog.js
// (interfaces.md, Section 8.6). Their lists stay in the page, hidden, as the settings' store; changed() sends them as
// the lists' change events did.
const inputRateKnown = () => (state && state.input && state.input.rate > 0 ? state.input.rate : 0);
const FFT_TARGETS = {
    spectrum: {title: "Spectrum: FFT length and window", length: $("nfft"), window: $("window"),
               changed: () => { sendSpectrum(); showFftPicks(); }, rate: inputRateKnown,
               overlap: () => parseFloat($("overlap").value) || 0, source: "input", frameWord: "frame",
               ids: ["nfft-pick", "window-pick", "spec-res"]},
    spectrogram: {title: "Spectrogram: FFT length and window", length: $("sg-nfft"), window: $("sg-window"),
                  changed: () => { sendSpectrogram(); showFftPicks(); }, rate: inputRateKnown,
                  overlap: () => parseFloat($("sg-overlap").value) || 0, source: "input", frameWord: "row",
                  ids: ["sg-nfft-pick", "sg-window-pick", "sg-res"]},
};

// The buttons' text (the length, the window) and the line under them (bin spacing and noise bandwidth).
function showFftPicks() {
    for (const t of Object.values(FFT_TARGETS)) {
        const [lengthId, windowId, resId] = t.ids;
        $(lengthId).textContent = `${t.length.value} points`;
        $(windowId).textContent = optText(t.window.id);
        $(windowId).title = $(windowId).textContent;
        $(resId).textContent = FftDialog.resolutionText(parseInt(t.length.value, 10), t.window.value, t.rate());
    }
    FftDialog.refresh();
}
"""),
    # the spectrum's heading: points, bin spacing and noise bandwidth
    ("""    if ($("rta-on").checked) {
        const b = parseInt($("rta-bands").value, 10) || 3;
        $("spec-info").textContent = (bin ? `1/${b} octave bands (bin width ${bin.toFixed(3)} Hz)` : `1/${b} octave bands`) + trig;
    } else if (bin) {
        $("spec-info").textContent = `bin width ${bin.toFixed(3)} Hz` + trig;""",
     """    const n = state && state.spectrum ? state.spectrum.nfft : 0;
    if ($("rta-on").checked) {
        const b = parseInt($("rta-bands").value, 10) || 3;
        $("spec-info").textContent = (bin ? `1/${b} octave bands \\u00b7 ${n} points, bin ${FftDialog.fmtHz(bin)}`
                                          : `1/${b} octave bands`) + trig;
    } else if (bin) {
        $("spec-info").textContent = `${n} points \\u00b7 bin ${FftDialog.fmtHz(bin)} \\u00b7 ` +
            `ENBW ${FftDialog.fmtHz(spectrumEnbw() * bin)}` + trig;"""),
    # the spectrogram's heading
    ("""        $("sgram-info").textContent = `channel ${sg.channel + 1}, a row every ${(sg.rowInterval * 1e3).toFixed(1)} ms, ` +
            `bin width ${sg.dx.toFixed(2)} Hz, ${span.toFixed(1)} s shown`;""",
     """        const sgN = state && state.spectrogram ? state.spectrogram.nfft : Math.round(inputRate() / sg.dx);
        const sgWin = state && state.spectrogram ? state.spectrogram.window : $("sg-window").value;
        $("sgram-info").textContent = `channel ${sg.channel + 1}, ${sgN} points \\u00b7 bin ${FftDialog.fmtHz(sg.dx)} ` +
            `\\u00b7 ENBW ${FftDialog.fmtHz(FftDialog.enbwBins(sgWin) * sg.dx)}, a row every ` +
            `${(sg.rowInterval * 1e3).toFixed(1)} ms, ${span.toFixed(1)} s shown`;"""),
    # the folded boxes' summaries
    ("""    $("sum-spectrum").textContent = `${optText("nfft")} points \\u00b7 ${optText("window")}`;
    $("sum-spectrogram").textContent = `${optText("sg-nfft")} points, ${optText("sg-history")}`;""",
     """    const enbwOf = t => {
        const rate = t.rate(), n = parseInt(t.length.value, 10);
        return rate > 0 && n > 0 ? ` \\u00b7 ENBW ${FftDialog.fmtHz(FftDialog.enbwBins(t.window.value) * rate / n)}` : "";
    };
    $("sum-spectrum").textContent = `${optText("nfft")} points \\u00b7 ${optText("window")}` + enbwOf(FFT_TARGETS.spectrum);
    $("sum-spectrogram").textContent = `${optText("sg-nfft")} points` + enbwOf(FFT_TARGETS.spectrogram) +
        `, ${optText("sg-history")}`;"""),
    # the buttons follow every state; the overlaps change the dialog's last column
    ("""$("xaxis").addEventListener("change", requestDraw);
$("ybottom").addEventListener("change", requestDraw);""",
     """$("xaxis").addEventListener("change", requestDraw);
$("ybottom").addEventListener("change", requestDraw);
$("nfft-pick").addEventListener("click", () => FftDialog.open(FFT_TARGETS.spectrum, $("nfft-pick")));
$("window-pick").addEventListener("click", () => FftDialog.open(FFT_TARGETS.spectrum, $("window-pick")));
$("sg-nfft-pick").addEventListener("click", () => FftDialog.open(FFT_TARGETS.spectrogram, $("sg-nfft-pick")));
$("sg-window-pick").addEventListener("click", () => FftDialog.open(FFT_TARGETS.spectrogram, $("sg-window-pick")));
["overlap", "sg-overlap"].forEach(id => $(id).addEventListener("change", showFftPicks));"""),
]
for old, new in edits:
    if s.count(old) != 1:
        sys.exit(f"app.js: expected one match: {old[:70]!r}")
    s = s.replace(old, new)

# showFftPicks after every state message, before the summaries
anchor = """    showSummaries(m);"""
if s.count(anchor) != 1:
    sys.exit("app.js: showState anchor")
s = s.replace(anchor, """    showFftPicks();  // the length and window buttons, their line and an open dialog follow the state (fftdialog.js)
    showSummaries(m);""")
print("app.js: edits applied")
p.write_text(s, encoding="utf-8", newline="")
