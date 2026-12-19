"""frontend/checks/page_logic_check.js: checks of the linear Level axis (plan Section 96), after the density view's:
the conversions (linearOf, linSteps, linAutoTop, linPrefix, pctCell, ratioCell), the spectrum on the linear axis with
a signed cross row (Auto's top, the baseline at minus Top, the row kept linear and given in dB), Save CSV's query, the
view sent to the gateway, the largest tones and the measurements table, the spectrogram's scale and the 3D window's
context; then back to dB. Argument: the repository root.
"""
import sys
from pathlib import Path

p = Path(sys.argv[1] if len(sys.argv) > 1 else ".") / "frontend" / "checks" / "page_logic_check.js"
raw = p.read_bytes().decode("utf-8")
eol = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")

ANCHOR = """// Full scale takes no prefix: a small value stays in FS with its decimals, and the axis and the list read as before.
prefixReadout([0.0006, 0.0016], -138);"""

BLOCK = r"""// The linear Level axis (framework_plan.md, Section 96): a level L drawn and read as its rms amplitude
// A_ref 10^(L/20), A_ref = 1/sqrt 2 FS for dBFS (Eq. 364); ratios below 0 dB in per cent (Eq. 366), signal-to-noise
// ratios as plain ratios (Eq. 367).
{
    const same = (a, b) => JSON.stringify(a) === JSON.stringify(b) ? 1 : 0;
    check("linear: the units and references, rms (1 = FS rms 1/sqrt 2, V/√Hz 1, V rms sqrt 0.6, Pa rms 20e-6)",
          same(run("['dBFS', 'dBV/√Hz', 'dBu', 'dB SPL'].map(u => linearOf(u))"),
               [{unit: "FS rms", ref: Math.SQRT1_2}, {unit: "V/√Hz", ref: 1}, {unit: "V rms", ref: Math.sqrt(0.6)},
                {unit: "Pa rms", ref: 20e-6}]), 1, 0);
    const steps = run("linSteps(Math.SQRT1_2)");
    check(`linear: Top's steps from 1 FS down to 1e-9 FS, 1-2-5 (${steps.length} steps; 1 = 28, 1e-9 to 1)`,
          steps.length === 28 && steps[0] === 1e-9 && steps[27] === 1 && steps[26] === 0.5 ? 1 : 0, 1, 0);
    check("linear Auto: 0.34 under a top of 1 keeps it (a third and more)", run("linAutoTop(0.34, 1)"), 1, 0);
    check("  0.3 under 1 takes the step at or above it, 0.5", run("linAutoTop(0.3, 1)"), 0.5, 0);
    check("  1.2 over 1 takes 2", run("linAutoTop(1.2, 1)"), 2, 0);
    check("  0.0707 with none before takes 0.1", run("linAutoTop(0.0707, null)"), 0.1, 0);
    check("linear: full scale below 0.01 in powers of ten by three (1 = scale 1e-6, ×10⁻⁶ FS rms)",
          same(run("linPrefix(2e-6, 'FS rms')"), {scale: 1e-6, unit: "\u00d710\u207b\u2076 FS rms"}), 1, 0);
    check("  volts with their SI prefix (1 = mV rms)", run("linPrefix(0.002, 'V rms').unit") === "mV rms" ? 1 : 0, 1, 0);
    check("ratio below 0 dB: -100 dB is 100 x 10^(-100/20) = 0.001 %", run("pctCell(-100).v"), 0.001, 1e-15);
    check("  -140 dB in scientific notation (1 = 1.00e-05)", run("pctCell(-140).text") === "1.00e-05" ? 1 : 0, 1, 0);
    check("signal-to-noise ratio: 100 dB as 10^(100/20) in scientific notation (1 = 1.00e+05)",
          run("ratioCell(100).text") === "1.00e+05" ? 1 : 0, 1, 0);

    // the spectrum: channel 1 at -20 dBFS and the signed cross row at -0.01 FS^2 in bin 10, everything else low
    const pts = 64, df = 48000 / 64, vals = new Float32Array(3 * pts);
    for (let i = 0; i < pts; i++) { vals[i] = -140; vals[pts + i] = -140; vals[2 * pts + i] = 1e-14; }
    vals[10] = -20;
    vals[2 * pts + 10] = -0.01;
    elements["spec-laxis"].value = "lin"; fire("spec-laxis");
    deliver(frame(2, 3, pts, 2 | 4, 0, df, vals));  // flag 2: a cross row; flag 4: linear and signed
    texts("specPlot");
    check("signed cross row kept linear (FS^2)", run(`specFrame.crossLin[10]`), -0.01, 1e-9);
    check("  and given in dB as the real part's: -300 where not positive", run(`specFrame.data[2 * ${pts} + 10]`), -300, 0);
    check("  and 10 log10 of the positive values (dB)", run(`specFrame.data[2 * ${pts} + 11]`), -140, 1e-4);
    check("linear axis: Auto's top, the step above 0.0707 FS rms (FS rms)", run("specMap.top"), 0.1, 0);
    check("  the baseline at minus Top while the signed row is drawn (FS rms)", run("specMap.bottom"), -0.1, 0);
    check(`  the axis's unit (${run("specMap.rows[0][1]")}; 1 = FS rms)`, run("specMap.rows[0][1]") === "FS rms" ? 1 : 0, 1, 0);
    check(`linear: Save CSV asks for amplitudes ("${elements["spec-csv"].href}"; 1 = ?axis=linear)`,
          elements["spec-csv"].href === "/api/trace/spectrum.csv?axis=linear" ? 1 : 0, 1, 0);
    const view = sent.filter(m => m.type === "spectrum_view").pop();
    check("linear: the view sent to the gateway (1 = level_axis linear, sg_level_axis db)",
          view && view.level_axis === "linear" && view.sg_level_axis === "db" ? 1 : 0, 1, 0);
    calReadout();
    check(`linear: the largest tone as its rms amplitude ("${elements.peaks.textContent}"; 1 = 0.07071 FS rms)`,
          elements.peaks.textContent.includes("0.07071 FS rms") ? 1 : 0, 1, 0);
    check("linear: the level in the table, 10^(-20/20) / sqrt 2 (FS rms)", cellNum("m-spec", "Level (FS rms)", 0),
          0.07071, 0);
    check("  the second harmonic, -61.3 dBc, in per cent: 100 x 10^(-61.3/20) (%)", cellNum("m-spec", "Harmonic 2 (%)", 0),
          0.0861, 0);
    check(`  SNR 75 dB as the plain ratio ("${rowCells("m-spec", "SNR")[0]}"; 1 = 5.62e+03)`,
          rowCells("m-spec", "SNR")[0] === "5.62e+03" ? 1 : 0, 1, 0);
    check(`  the noise density, 10^(-138/20) / sqrt 2 FS/√Hz, in scientific notation ("${rowCells("m-spec", "Noise density (FS/√Hz)")[0]}"; 1 = 8.90e-08)`,
          rowCells("m-spec", "Noise density (FS/√Hz)")[0] === "8.90e-08" ? 1 : 0, 1, 0);
    check("  THD keeps its two rows, % and dB (1 = yes)",
          rowCells("m-spec", "THD (%)").length > 0 && rowCells("m-spec", "THD (dB)").length > 0 ? 1 : 0, 1, 0);

    // the spectrogram's own Level axis, and the 3D window's context
    elements["sg-laxis"].value = "lin"; fire("sg-laxis");
    const sgs = run("sgScale()");
    check("spectrogram linear: its scale (1 = linear, FS rms, reference 1/sqrt 2, a top above zero)",
          sgs.lin === true && sgs.linUnit === "FS rms" && sgs.ref === Math.SQRT1_2 && sgs.aTop > 0 ? 1 : 0, 1, 0);
    check("  the 3D window opens with it (1 = laxis lin)", run("wfContext().laxis") === "lin" ? 1 : 0, 1, 0);
    elements["sg-laxis"].value = "db"; fire("sg-laxis");
    check("spectrogram in dB again (1 = no linear scale)", run("sgScale().lin") ? 0 : 1, 1, 0);

    elements["spec-laxis"].value = "db"; fire("spec-laxis");
    deliver(frame(2, 3, 4097, 2, 0, 48000 / 8192, new Float32Array(3 * 4097).fill(-120)));
    texts("specPlot");
    calReadout();
    check("dB again: no linear axis, Save CSV as before, the level in dBFS (1 = yes)",
          !run("specMap.lin") && elements["spec-csv"].href === "/api/trace/spectrum.csv" &&
          cellNum("m-spec", "Level (dBFS)", 0) === -20 ? 1 : 0, 1, 0);
}
"""

if s.count(ANCHOR) != 1:
    sys.exit("anchor not found once")
s = s.replace(ANCHOR, BLOCK + ANCHOR)
p.write_bytes(s.replace("\n", eol).encode("utf-8"))
print("edited")
