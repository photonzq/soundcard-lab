// Checks of the FRA page's reader of a response from a file (web/fra_import.js; framework_plan.md, Section 169;
// interfaces.md, Section 30.6): an FRD file with comments and a header, a file of two columns (no phase), this page's
// own CSV files of Save (gain_db, relative_gain_db with relative_phase_deg, h1_db with h1_phase_deg, with snr_db and a
// text column of the calibration) and Save norm., a semicolon file, a file of more than three columns, points out of
// order and repeated, a missing gain and a missing phase, a wrapped phase unwrapped, a byte-order mark, the refusals
// (a decimal comma, text where a number belongs, a frequency not above 0 Hz, one column, fewer than two points), and
// the history entry's result it makes. Each check prints ok or FAIL, its name, the value and the reference.
//
//     node frontend/checks/fra_import_check.js
"use strict";
const path = require("path");
const FraImport = require(path.join(__dirname, "..", "web", "fra_import.js"));

const failed = [];
function checkText(name, value, reference) {
    const ok = value === reference;
    if (!ok) failed.push(name);
    console.log(`  ${ok ? "ok  " : "FAIL"} ${name}: value ${value}, reference ${reference}`);
}
const j = v => JSON.stringify(v);
const read = (text, name = "x.txt") => FraImport.parse(text, name);
// a parse as its frequencies, gains, phases, SNR, format and points left out
const brief = p => (p.ok ? j([p.f, p.db, p.deg, p.snr, p.format, p.skipped]) : "refused: " + p.error);

console.log("the layouts read");
checkText("an FRD file: comments, a header, spaces and tabs",
          brief(read("* measured by a loudspeaker program\n; a comment\nFreq  SPL  Phase\n20\t80.5\t10\n" +
                     "100 85 -20\r\n1000  90  -170\n", "woofer.frd")),
          j([[20, 100, 1000], [80.5, 85, 90], [10, -20, -170], null, "FRD", 0]));
checkText("two columns: no phase (the minimum phase fills it)", brief(read("20,1\n200,-3\n2000,-20\n")),
          j([[20, 200, 2000], [1, -3, -20], null, null, "text", 0]));
checkText("a wrapped phase unwrapped along the frequency", brief(read("100 0 170\n200 0 -170\n400 0 160\n800 0 -150\n")),
          j([[100, 200, 400, 800], [0, 0, 0, 0], [170, 190, 160, 210], null, "text", 0]));
checkText("out of order, a frequency repeated: sorted, its first line kept",
          brief(read("1000 3 30\n100 1 10\n1000 9 90\n10 0 0\n")),
          j([[10, 100, 1000], [0, 1, 3], [0, 10, 30], null, "text", 1]));
checkText("a gain missing (empty, NaN): the point left out",
          brief(read("100,1,10\n200,,20\n300,NaN,30\n400,4,40\n")), j([[100, 400], [1, 4], [10, 40], null, "text", 2]));
checkText("a phase missing where others have one: the point left out",
          brief(read("100,1,10\n200,2,\n300,3,30\n")), j([[100, 300], [1, 3], [10, 30], null, "text", 1]));
checkText("semicolons", brief(read("100;1;10\n200;2;20\n")), j([[100, 200], [1, 2], [10, 20], null, "text", 0]));
checkText("more than three columns: the first three",
          brief(read("100 1 10 99 98\n200 2 20 97 96\n")),
          j([[100, 200], [1, 2], [10, 20], null, "text, the first three columns", 0]));
checkText("a UTF-8 byte-order mark left out", brief(read("\uFEFF100 1 10\n200 2 20\n")),
          j([[100, 200], [1, 2], [10, 20], null, "text", 0]));
checkText("numbers with exponents, signs and a leading point", brief(read("1e2 -.5 +3\n2.0E3 1. -45\n")),
          j([[100, 2000], [-0.5, 1], [3, -45], null, "text", 0]));

console.log("this page's own CSV files");
const time = "# written: 2026-12-27T20:00:00.000-05:00\n# written_unix: 1798419600.000\n";
checkText("Save: gain_db and phase_deg, with snr_db and the calibration's text column",
          brief(read(time + "frequency_hz,gain_db,phase_deg,snr_db,gain_db_re_1_V,calibration\n" +
                     "100,-3,-10,40,17,Input 1: 10 mV per Pa\n1000,-6,-45,,14,Input 1: 10 mV per Pa\n", "fra-12.csv")),
          j([[100, 1000], [-3, -6], [-10, -45], [40, null], "this page's CSV", 0]));
checkText("Save normalized: relative_gain_db and relative_phase_deg",
          brief(read(time + "# normalized at 1 kHz\nfrequency_hz,relative_gain_db,relative_phase_deg\n" +
                     "100,1,5\n1000,0,0\n")),
          j([[100, 1000], [1, 0], [5, 0], null, "this page's CSV", 0]));
checkText("Save with a reference input: H1's columns",
          brief(read("frequency_hz,h1_db,h1_phase_deg,h2_db,h2_phase_deg,coherence\n100,-1,-2,-3,-4,0.99\n" +
                     "200,-5,-6,-7,-8,0.98\n")),
          j([[100, 200], [-1, -5], [-2, -6], null, "this page's CSV", 0]));
checkText("Save norm.: gain_db_re_ref and phase_deg_re_ref, not the ratio",
          brief(read("frequency_hz,gain_db_re_ref,gain_ratio_re_ref,phase_deg_re_ref\n100,6,1.995,12\n200,0,1,0\n")),
          j([[100, 200], [6, 0], [12, 0], null, "this page's CSV", 0]));
checkText("a gain column without a phase column: no phase",
          brief(read("frequency_hz,gain_db\n100,1\n200,2\n")), j([[100, 200], [1, 2], null, null, "this page's CSV", 0]));

console.log("the files refused");
for (const [name, text, why] of [
    ["a decimal comma, spaced", "100,5 8,25 10,0\n200,5 9 5\n", "line 1 writes a decimal comma: the reader takes a decimal point"],
    ["a decimal comma, semicolons", "100;8,25;10\n200;9;5\n", "line 1 writes a decimal comma: the reader takes a decimal point"],
    ["text where a number belongs", "100 8 0\n200 x 5\n", "line 2 holds text where a number belongs (field 2)"],
    ["a frequency not above 0 Hz", "0 8 0\n200 9 5\n", "line 1 has a frequency that is not above 0 Hz"],
    ["one column", "100\n200\n", "line 1 holds a frequency but no gain"],
    ["one point", "100 8 0\n", "the file holds fewer than two points of a frequency and a gain"],
    ["no number at all", "frequency,gain\n", "the file holds fewer than two points of a frequency and a gain"],
    ["empty", "", "the file holds fewer than two points of a frequency and a gain"],
])
    checkText(`refused: ${name}`, brief(read(text)), "refused: " + why);

console.log("the history entry's result");
const p = read("100 1 170\n200 2 -170\n", "a.frd");
const r = FraImport.result(p, "a.frd", p.deg, false);
checkText("drawn as a line, kept only, marked imported, run 0",
          j([r.type, r.method, r.stored_only, r.run, r.reference, r.normalized, r.imported]),
          j(["fra_result", "impulse", true, 0, -1, false,
             {name: "a.frd", format: "FRD", min_phase: false, points: 2, skipped: 0}]));
checkText("  its rows and unwrapped phase, its band", j([r.rows, r.unwrapped_phase_deg, r.low_hz, r.high_hz]),
          j([[[100, 200], [1, 2], [170, 190]], [170, 190], 100, 200]));
checkText("  no SNR without one in the file (1 = none)", String("snr_db" in r ? 0 : 1), "1");
const q = read("frequency_hz,gain_db,phase_deg,snr_db\n100,1,0,30\n200,2,0,\n");
checkText("  the file's SNR where it has one", j(FraImport.result(q, "b.csv", q.deg, false).snr_db), j([30, null]));
checkText("  a minimum phase marked so", String(FraImport.result(p, "a.frd", [0, -5], true).imported.min_phase), "true");

console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
process.exitCode = failed.length ? 1 : 0;
