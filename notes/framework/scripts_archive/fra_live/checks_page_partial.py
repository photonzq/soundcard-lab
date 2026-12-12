"""fra_page_check.js: the FRA page with partial results (interfaces.md, Section 13.2): a stepped run's points so far
shown as measuring, not yet normalized until its 1 kHz point (then normalized); after a cancel the status line says
the points measured are kept and the result bar calls the result incomplete; a run cancelled before its 1 kHz point
says that it was not normalized; a complete result has no such note.

Argument: the repository root.
"""
import sys
from pathlib import Path

P = Path(sys.argv[1]) / "frontend/checks/fra_page_check.js"
BLOCK = r'''    // ---- results so far (interfaces.md, Section 13.2) ----------------------------------------------------------------
    console.log("results so far: a stepped run measuring, then cancelled");
    {
        $("method").value = "stepped";
        $("method").dispatch("change");
        $("normalize").checked = true;
        const info = () => $("result-info").textContent;
        const rowsOf = freqs => [freqs, freqs.map(() => -1), freqs.map(() => 10), freqs.map(() => null),
                                 freqs.map(() => null), freqs.map(() => null), freqs.map(() => -80), freqs.map(() => -85),
                                 freqs.map(() => -90), freqs.map(() => -95)];
        const part = (run, normalized, freqs) => ({type: "fra_result", run, method: "stepped", output: 0, response: 0,
            reference: -1, normalized, partial: true, level_dbfs: -20, settle_ms: 70, dwell_ms: 240, sample_rate: 48000,
            filtered: false, rows: rowsOf(freqs)});
        deliver({type: "fra_reply", action: "start", ok: true, run: 60, total: 5, message: "Aligning output and input.",
                 warning: ""});
        deliver({type: "fra_status", run: 60, phase: "measuring", done: 2, total: 5, message: ""});
        deliver(part(60, false, [100, 300]));
        check(`two points so far: the bar says measuring, not yet normalized (1 = yes; "${info()}")`,
              info().includes(" · measuring: the result so far") &&
              info().includes("Input 1 / stimulus, normalized at 1 kHz once that point is measured") ? 1 : 0, 1, 0);
        deliver({type: "fra_status", run: 60, phase: "measuring", done: 3, total: 5, message: ""});
        deliver(part(60, true, [100, 300, 1000]));
        check(`the 1 kHz point measured: normalized, still measuring (1 = yes; "${info()}")`,
              info().includes("Input 1 · normalized at 1 kHz") && info().includes("measuring: the result so far") ? 1 : 0,
              1, 0);
        deliver({type: "fra_status", run: 60, phase: "cancelled", done: 3, total: 5, message: "Measurement cancelled."});
        checkText("cancelled: the status line says the points measured are kept", $("message").textContent,
                  "Measurement cancelled. The 3 points measured are kept.");
        check(`cancelled: the bar calls the result incomplete (1 = yes; "${info()}")`,
              info().includes(" · incomplete: what was measured before the run ended") &&
              !info().includes("measuring") ? 1 : 0, 1, 0);

        deliver({type: "fra_reply", action: "start", ok: true, run: 61, total: 5, message: "Aligning output and input.",
                 warning: ""});
        deliver({type: "fra_status", run: 61, phase: "measuring", done: 1, total: 5, message: ""});
        deliver(part(61, false, [100]));
        deliver({type: "fra_status", run: 61, phase: "cancelled", done: 1, total: 5, message: "Measurement cancelled."});
        check(`cancelled before the 1 kHz point: not normalized, and so said (1 = yes; "${info()}")`,
              info().includes(", not normalized: its 1 kHz point was not measured") ? 1 : 0, 1, 0);
        checkText("  and one point kept", $("message").textContent, "Measurement cancelled. The point measured is kept.");

        deliver({type: "fra_reply", action: "start", ok: true, run: 62, total: 2, message: "Aligning output and input.",
                 warning: ""});
        deliver({type: "fra_status", run: 62, phase: "complete", done: 2, total: 2, message: "Measurement complete."});
        const whole = part(62, true, [100, 1000]);
        delete whole.partial;
        deliver(whole);
        check(`a complete result: no note of a partial one (1 = yes; "${info()}")`,
              !info().includes("measuring:") && !info().includes("incomplete") ? 1 : 0, 1, 0);
    }

'''
s = P.read_text(encoding="utf-8")
nl = "\r\n" if "\r\n" in s else "\n"
anchor = '    console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");'
if s.count(anchor) != 1:
    sys.exit("anchor not found once")
s = s.replace(anchor, BLOCK.replace("\n", nl) + anchor)
P.write_text(s, encoding="utf-8", newline="")
print("ok")
