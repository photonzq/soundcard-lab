"""Checks of the FFT length and window dialog (web/fftdialog.js): the Generator page's check takes the new heading and
summary (points, bin, ENBW) and checks the preview's buttons, the resolution line, the dialog's table and basis line
(the output's rate, the fixed overlap), a row applying its length (sent with the preview's settings) and the dialog's
window list applying a window; the main page's check does the same for the spectrum and the spectrogram (the input's
rate, the overlaps set on the page, "row" for the spectrogram).

Argument: the repository root.
"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1]) / "frontend" / "checks"


def patch(rel, edits):
    p = root / rel
    s = p.read_text(encoding="utf-8")
    for old, new in edits:
        if s.count(old) != 1:
            sys.exit(f"{rel}: expected one match: {old[:70]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8", newline="")
    print(f"{rel}: {len(edits)} edits")


patch("generator_page_check.js", [
    ("""check("the spectrum's line gives the bin width (1 = yes)", /^bin width 5\\.859 Hz/.test(elements["pf-info"].textContent) ? 1 : 0,
      1, 0);""",
     """check(`the spectrum's line gives points, bin and ENBW (1 = yes; "${elements["pf-info"].textContent}")`,
      /^8192 points \\u00b7 bin 5\\.859 Hz \\u00b7 ENBW 15\\.42 Hz, /.test(elements["pf-info"].textContent) ? 1 : 0, 1, 0);"""),
    ("""      elements["pv-sum"].textContent.includes("; FFT 8192, Blackman-Harris, 7 terms; ") ? 1 : 0, 1, 0);""",
     """      elements["pv-sum"].textContent.includes("; FFT 8192 points, Blackman-Harris, 7 terms, ENBW 15.42 Hz; ") ? 1 : 0, 1, 0);
// The FFT length and window in their dialog (fftdialog.js; interfaces.md, Section 8.6): 48 kHz output, 8192 points,
// Blackman-Harris with 7 terms (ENBW 2.6319 bins), the preview's fixed overlap of one half.
check(`the length button reads "8192 points" ("${elements["pv-nfft-pick"].textContent}")`,
      elements["pv-nfft-pick"].textContent === "8192 points" ? 1 : 0, 1, 0);
check(`the window button reads the window's name ("${elements["pv-window-pick"].textContent}")`,
      elements["pv-window-pick"].textContent === "Blackman-Harris, 7 terms" ? 1 : 0, 1, 0);
check(`the line under them: bin and ENBW ("${elements["pv-res"].textContent}")`,
      elements["pv-res"].textContent === "bin 5.859 Hz \\u00b7 ENBW 15.42 Hz" ? 1 : 0, 1, 0);
fire(elements["pv-nfft-pick"], "click");
check("the length button opens the dialog, not as a modal one (1 = yes)",
      elements["fft-dialog"].open && !elements["fft-dialog"].modal ? 1 : 0, 1, 0);
{
    const tbl = elements["fft-table"].innerHTML;
    const rows = (tbl.match(/<tr data-n=/g) || []).length;
    check("the table has a row per length the preview offers (1024 to 65536)", rows, 7, 0);
    check("the current length's row is marked (1 = yes)", /<tr data-n="8192" class="current"/.test(tbl) ? 1 : 0, 1, 0);
    check("the 65536 row: bin 0.7324 Hz, ENBW 1.928 Hz, segment 1.37 s, a new frame every 683 ms (1 = yes)",
          /<tr data-n="65536">.*?0\\.7324 Hz.*?1\\.928 Hz.*?1\\.37 s.*?683 ms/.test(tbl) ? 1 : 0, 1, 0);
    check(`the basis line names the output's rate and the fixed overlap ("${elements["fft-basis"].textContent}")`,
          elements["fft-basis"].textContent.startsWith("At 48000 Hz (output); Blackman-Harris, 7 terms, ENBW 2.63 bins; " +
                                                       "overlap 50 % (fixed)") ? 1 : 0, 1, 0);
}
{
    const n0 = sent.length;
    run("FftDialog.pick(16384)");
    const m = last("preview");
    check("a row applies its length: the preview's settings sent with 16384 points (1 = yes)",
          sent.length === n0 + 1 && m.nfft === 16384 && elements["pv-nfft"].value === "16384" ? 1 : 0, 1, 0);
    check("the dialog stays open and marks the new length (1 = yes)",
          elements["fft-dialog"].open && /<tr data-n="16384" class="current"/.test(elements["fft-table"].innerHTML) ? 1 : 0,
          1, 0);
    check(`the button follows ("${elements["pv-nfft-pick"].textContent}")`,
          elements["pv-nfft-pick"].textContent === "16384 points" ? 1 : 0, 1, 0);
    elements["fft-window"].value = "hann";
    fire(elements["fft-window"], "change");
    const w = last("preview");
    check("the dialog's window list applies a window: sent with Hann (1 = yes)",
          w.window === "hann" && elements["pv-window"].value === "hann" ? 1 : 0, 1, 0);
    check(`the line follows: 16384 points with Hann, bin 2.930 Hz, ENBW 4.395 Hz ("${elements["pv-res"].textContent}")`,
          elements["pv-res"].textContent === "bin 2.930 Hz \\u00b7 ENBW 4.395 Hz" ? 1 : 0, 1, 0);
    fire(elements["fft-close"], "click");
    check("Close shuts the dialog (1 = yes)", elements["fft-dialog"].open ? 0 : 1, 1, 0);
    // back to the settings the later checks expect
    run("FftDialog.open(PV_FFT, null)");
    run("FftDialog.pick(8192)");
    elements["fft-window"].value = "blackmanharris7";
    fire(elements["fft-window"], "change");
    fire(elements["fft-close"], "click");
}"""),
])
