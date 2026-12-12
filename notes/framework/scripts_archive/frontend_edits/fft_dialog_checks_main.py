"""Checks of the FFT length and window dialog on the main page (page_logic_check.js): the spectrum's and the
spectrogram's buttons and resolution lines at the state's 48 kHz input, the dialog's table and basis line for each
(the overlaps set on the page; "row" for the spectrogram), a row and the dialog's window list applying their choice
(sent with the spectrum's or the spectrogram's settings), the spectrum's heading with points, bin and ENBW, and Close.

Argument: the repository root.
"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "frontend" / "checks" / "page_logic_check.js"
s = p.read_text(encoding="utf-8")
anchor = """console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");"""
block = r"""// ---- the FFT length and window in their dialog (fftdialog.js; interfaces.md, Section 8.6) -----------------------------
console.log("FFT length and window");
{
    // the stand-in's elements have no dialog methods: the dialog's own, as a browser gives them
    elements["fft-dialog"].show = function () { this.open = true; };
    elements["fft-dialog"].close = function () { this.open = false; };
    deliver(JSON.stringify(state0));  // 48 kHz input; spectrum 8192 points, flat top, overlap 50 %; spectrogram 2048, Hann, 75 %
    elements["rta-on"].checked = false;
    run("updateSpecInfo()");
    check(`the spectrum's length button reads "8192 points" ("${elements["nfft-pick"].textContent}")`,
          elements["nfft-pick"].textContent === "8192 points" ? 1 : 0, 1, 0);
    check(`the spectrum's line: bin 5.859 Hz, ENBW 22.09 Hz (flat top, 3.770 bins) ("${elements["spec-res"].textContent}")`,
          elements["spec-res"].textContent === "bin 5.859 Hz · ENBW 22.09 Hz" ? 1 : 0, 1, 0);
    check(`the spectrogram's line: bin 23.44 Hz, ENBW 35.16 Hz (Hann, 1.5 bins) ("${elements["sg-res"].textContent}")`,
          elements["sg-res"].textContent === "bin 23.44 Hz · ENBW 35.16 Hz" ? 1 : 0, 1, 0);
    check(`the spectrum's heading: points, bin and ENBW ("${elements["spec-info"].textContent}")`,
          elements["spec-info"].textContent.startsWith("8192 points · bin 5.859 Hz · ENBW 22.09 Hz") ? 1 : 0, 1, 0);
    check(`the folded spectrum box's summary gives the ENBW ("${elements["sum-spectrum"].textContent}")`,
          elements["sum-spectrum"].textContent.endsWith("· ENBW 22.09 Hz") ? 1 : 0, 1, 0);

    fire("nfft-pick");
    check("the length button opens the dialog (1 = yes)", elements["fft-dialog"].open ? 1 : 0, 1, 0);
    let tbl = elements["fft-table"].innerHTML;
    check("the spectrum's table: a row per length, 1024 to 262144", (tbl.match(/<tr data-n=/g) || []).length, 9, 0);
    check("the 262144 row: bin 0.1831 Hz, ENBW 0.6904 Hz, segment 5.46 s, a new frame every 2.73 s (1 = yes)",
          /<tr data-n="262144">.*?0\.1831 Hz.*?0\.6904 Hz.*?5\.46 s.*?2\.73 s/.test(tbl) ? 1 : 0, 1, 0);
    check(`the basis line: the input's rate and the overlap set on the page ("${elements["fft-basis"].textContent}")`,
          /^At 48000 Hz \(input\); .*ENBW 3\.77 bins; overlap 50 %\.$/.test(elements["fft-basis"].textContent) ? 1 : 0, 1, 0);
    check("the spectrum's table heads its last column 'New frame every' (1 = yes)",
          tbl.includes("<th>New frame every</th>") ? 1 : 0, 1, 0);
    let n0 = sent.length;
    run("FftDialog.pick(65536)");
    let sm = sent.filter(m => m.type === "spectrum").pop();
    check("a row applies its length: the spectrum's settings sent with 65536 points (1 = yes)",
          sent.length === n0 + 1 && sm.nfft === 65536 && elements["nfft"].value === "65536" ? 1 : 0, 1, 0);
    check(`the button follows ("${elements["nfft-pick"].textContent}")`,
          elements["nfft-pick"].textContent === "65536 points" ? 1 : 0, 1, 0);
    elements["fft-window"].value = "hann";
    fire("fft-window");
    sm = sent.filter(m => m.type === "spectrum").pop();
    check("the dialog's window list applies a window: the spectrum sent with Hann (1 = yes)",
          sm.window === "hann" && elements["window"].value === "hann" ? 1 : 0, 1, 0);
    check(`the line follows: 65536 points with Hann, bin 0.7324 Hz, ENBW 1.099 Hz ("${elements["spec-res"].textContent}")`,
          elements["spec-res"].textContent === "bin 0.7324 Hz · ENBW 1.099 Hz" ? 1 : 0, 1, 0);

    fire("sg-nfft-pick");
    tbl = elements["fft-table"].innerHTML;
    check("the spectrogram's button retargets the open dialog: a row per length, 256 to 16384",
          (tbl.match(/<tr data-n=/g) || []).length, 7, 0);
    check("the spectrogram's table heads its last column 'New row every' (1 = yes)",
          tbl.includes("<th>New row every</th>") ? 1 : 0, 1, 0);
    check("the 2048 row is marked current and a new row comes every 10.7 ms at 75 % overlap (1 = yes)",
          /<tr data-n="2048" class="current".*?10\.7 ms/.test(tbl) ? 1 : 0, 1, 0);
    check(`the spectrogram's basis line: overlap 75 % ("${elements["fft-basis"].textContent}")`,
          elements["fft-basis"].textContent.endsWith("overlap 75 %.") ? 1 : 0, 1, 0);
    n0 = sent.length;
    run("FftDialog.pick(4096)");
    const gm = sent.filter(m => m.type === "spectrogram").pop();
    check("a row applies its length: the spectrogram's settings sent with 4096 points (1 = yes)",
          sent.length === n0 + 1 && gm.nfft === 4096 && elements["sg-nfft"].value === "4096" ? 1 : 0, 1, 0);
    docEvent("keydown", {key: "Escape"});
    check("Escape shuts the dialog (1 = yes)", elements["fft-dialog"].open ? 0 : 1, 1, 0);
}

"""
if s.count(anchor) != 1:
    sys.exit("page_logic_check.js: anchor")
p.write_text(s.replace(anchor, block + anchor), encoding="utf-8", newline="")
print("page_logic_check.js: FFT dialog checks added")
