r"""page_logic_check.js: checks of the spectrum's density view (framework_plan.md, Section 58), after "full scale
again": with Units at dBFS/sqrt(Hz) the spectrum's shift is -10 log10(ENBW x bin width), the scale's top the shift
rounded up to 10 dB, the axis and the scale lists per sqrt(Hz), the Save CSV link asks for ?units=density, the
spectrogram's offset takes its own window and bin width, and the peak list reads the shifted level per sqrt(Hz); back
at dBFS per bin everything reads as before. Run once from the repository's root:

    python notes/framework/scripts_archive/spectrum_density/density_view_check.py"""
from pathlib import Path

p = Path.cwd() / "frontend/checks/page_logic_check.js"
s = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in s else "\n"
s = s.replace("\r\n", "\n")
anchor = """check("full scale again: the density in dBFS/sqrt(Hz) as before (channel 1)",
      cellNum("m-spec", "Noise density (dBFS/\\u221aHz)", 0), -138, 0);
"""
add = r"""// The spectrum's density view (framework_plan.md, Section 58): dBFS/sqrt(Hz), each value less 10 log10(ENBW x bin).
{
    const enbw = run("spectrumEnbw()"), bin = run("state.spectrum.bin_hz"), shift = -10 * Math.log10(enbw * bin);
    const top = 10 * Math.ceil(shift / 10 - 1e-9) + 0;
    const sgPower = run("sgScale().off");
    elements["spec-units"].value = "density"; fire("spec-units");
    texts("specPlot");
    check(`density: the spectrum's shift, -10 log10(ENBW ${enbw.toFixed(4)} x ${bin} Hz) (dB)`,
          run("specScale().shift"), shift, 1e-12);
    check("density: the scale's top, the shift rounded up to 10 dB (dB)", run("specMap.top"), top, 0);
    check("density: the axis's unit (1 = dBFS/√Hz)", run("specScale().rows[0][1]") === "dBFS/√Hz" ? 1 : 0, 1, 0);
    check(`density: the scale list's text (1 = ${-160 + top} dBFS/√Hz)`,
          elements.ybottom.options.find(o => o.value === "-160").text === `${-160 + top} dBFS/√Hz` ? 1 : 0, 1, 0);
    check(`density: Save CSV asks the gateway for the density ("${elements["spec-csv"].href}"; 1 = ?units=density)`,
          elements["spec-csv"].href === "/api/trace/spectrum.csv?units=density" ? 1 : 0, 1, 0);
    const sgBin = run("sg.dx || inputRate() / (parseInt($('sg-nfft').value, 10) || 8192)");
    const sgEnbw = run("FftDialog.enbwBins(state.spectrogram.window)");
    check(`density: the spectrogram's offset, -10 log10(ENBW ${sgEnbw.toFixed(4)} x ${sgBin} Hz) more (dB)`,
          run("sgScale().off") - sgPower, -10 * Math.log10(sgEnbw * sgBin), 1e-12);
    check("density: the spectrogram's unit (1 = dBFS/√Hz)", run("sgScale().unit") === "dBFS/√Hz" ? 1 : 0, 1, 0);
    deliver(JSON.stringify({type: "readout", peaks: [{channel: 0, freq_hz: 1000, level_dbfs: -20}], triggered: true,
        missed_frames: 0, segments: 8, target: 0, run_state: "running"}));
    const want = (-20 + shift).toFixed(2) + " dBFS/√Hz";
    check(`density: the peak list reads the shifted level ("${elements.peaks.textContent}"; 1 = ${want})`,
          elements.peaks.textContent.includes(want) ? 1 : 0, 1, 0);
    elements["spec-units"].value = "power"; fire("spec-units");
    texts("specPlot");
    check("dBFS per bin again: no shift (dB)", run("specScale().shift"), 0, 0);
    check("dBFS per bin again: spectrum top 0 dBFS (dBFS)", run("specMap.top"), 0, 0);
    check("dBFS per bin again: the list's text and the link as before (1 = -160 dBFS, no query)",
          elements.ybottom.options.find(o => o.value === "-160").text === "-160 dBFS" &&
          elements["spec-csv"].href === "/api/trace/spectrum.csv" ? 1 : 0, 1, 0);
    check("dBFS per bin again: the spectrogram's offset as before (dB)", run("sgScale().off"), sgPower, 0);
}
"""
if s.count(anchor) != 1:
    raise SystemExit("anchor not found once")
s = s.replace(anchor, anchor + add)
p.write_bytes(s.replace("\n", nl).encode("utf-8"))
print("edited", p)
