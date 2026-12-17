"""engine/diagnostics/dsp_checks.cpp, "FRA dwell per point": the same run with a reference input, as the Impedance page
runs its sweeps (U1 the reference input, U2 the response, normalization off; impedance_plan.md, Section 9.7). Through
the loop, input 2 holds the output delayed and input 1 the same at gain 0.5, so H1 = 0.5 at 0 degrees at every point and
the coherence is 1. Checked: every point's H1 and coherence; that each window held its own tone, by the THD read
against the generated tone (H1 and the coherence would come out right on any window, both inputs carrying the same
signal); the result's shortest and longest dwell; and the output's end where the dwells put it.
Usage: python edit_dsp_check_paired_dwell.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
p = root / "engine/diagnostics/dsp_checks.cpp"
raw = p.read_bytes()
crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
s = raw.decode("utf-8").replace("\r\n", "\n")

old = """    check("dwell per point: silence after the last ramp, through the gap and 0.1 s more (largest |output|)",
          loop.peak(first + tone_end + ramp, first + at + 4800), 0.0, 0.0);
}
"""
new = """    check("dwell per point: silence after the last ramp, through the gap and 0.1 s more (largest |output|)",
          loop.peak(first + tone_end + ramp, first + at + 4800), 0.0, 0.0);

    // The same run with a reference input, as the Impedance page runs its sweeps (U1 the reference, U2 the response,
    // normalization off; impedance_plan.md, Section 9.7): each step's window is read on both inputs over its own dwell.
    FraSettings paired = cfg;
    paired.reference = 1;
    why = loop.stepped(run, paired, keys, &first);
    check("dwell per point, reference input 2 (as the Impedance page): started (1 = no refusal)",
          why == nullptr ? 1.0 : 0.0, 1.0, 0.0);
    check("dwell per point, reference input 2: complete (1 = yes)", run.state.load() == FRA_COMPLETE ? 1.0 : 0.0, 1.0,
          0.0);
    check_alignment_table("dwell per point, reference input 2", run, 0.5);
    double worst_coherence = 0.0;
    for (const auto& c : run.table)
        worst_coherence = std::max(worst_coherence, std::fabs(1.0 - static_cast<double>(c[5])));
    check("dwell per point, reference input 2: largest |1 - coherence| over the points", worst_coherence, 0.0, 1e-6);
    // H1 and the coherence compare the two inputs, which carry the same signal wherever a window lies; the THD reads
    // the response against the step's generated tone, so it shows that each window held its own tone at full level
    // (on another step's tone or on silence there is no fundamental to read, and the row stays empty)
    double worst_thd = -1e9;
    int thd_read = 0;
    for (const auto& c : run.table)
        if (std::isfinite(c[6])) {
            worst_thd = std::max(worst_thd, static_cast<double>(c[6]));
            ++thd_read;
        }
    check("dwell per point, reference input 2: points whose window held its tone (THD read)", thd_read, 5.0, 0.0);
    char thd_name[160];
    std::snprintf(thd_name, sizeof thd_name, "dwell per point, reference input 2: largest THD over the points, %.1f dBc, "
                  "below -100 dBc (a pure tone; 1 = yes)", worst_thd);
    check(thd_name, worst_thd < -100.0 ? 1.0 : 0.0, 1.0, 0.0);
    check("dwell per point, reference input 2: the result's shortest dwell (s)", run.info.dwell_s, 0.24, 1e-12);
    check("dwell per point, reference input 2: the result's longest dwell, 16 periods of 20 Hz (s)",
          run.info.dwell_max_s, 0.8, 1e-12);
    check("dwell per point, reference input 2: the last step's tone at full level just before its ramp (largest "
          "|output|)", loop.peak(first + tone_end - 480, first + tone_end), 0.1, 0.002);
    check("dwell per point, reference input 2: silence after the last ramp, through the gap and 0.1 s more (largest "
          "|output|)", loop.peak(first + tone_end + ramp, first + at + 4800), 0.0, 0.0);
}
"""
if s.count(old) != 1:
    raise SystemExit(f"{s.count(old)} occurrences of the end of check_fra_dwell_per_point")
s = s.replace(old, new)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("engine/diagnostics/dsp_checks.cpp edited;", "CRLF" if crlf else "LF")
