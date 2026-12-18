"""engine/diagnostics/dsp_checks.cpp: a whole stepped FRA run whose points dwell differently (framework_plan.md,
Section 90), through the loop of the delay-alignment checks (FraLoop: gain 0.5, a delay of 137 frames, no noise).
The run goes from 20 Hz to 2 kHz in 5 points with a minimum dwell of 240 ms, so that by Eq. 335 the 20 Hz point dwells
0.8 s, the 63.2 Hz point 16 of its periods (0.253 s) and the three others 240 ms. Checked: every point at the loop's
gain and 0 degrees (each window read where its own tone played), the result's shortest and longest dwell, and the
output: the last step's tone where the dwells before it put it, and silence after its ramp and gap, where the rule
before (every point 0.8 s) would still be playing.
Usage: python edit_dsp_check_loop_dwell.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
p = root / "engine/diagnostics/dsp_checks.cpp"
raw = p.read_bytes()
crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
s = raw.decode("utf-8").replace("\r\n", "\n")

FUNCTION = r'''
// A stepped run whose points dwell differently (framework_plan.md, Section 90, Eq. 335), through the same loop: from
// 20 Hz to 2 kHz in 5 points with a minimum dwell of 240 ms, so that 20 Hz dwells 16 periods, 0.8 s, 63.2 Hz 16 of its
// periods, 0.253 s, and 200 Hz, 632 Hz and 2 kHz the minimum. Under the rule before every point dwelt 0.8 s.
static void check_fra_dwell_per_point() {
    std::printf("FRA dwell per point: a stepped run from 20 Hz to 2 kHz, each point the longer of 240 ms and 16 of its "
                "own periods (plan Section 90)\n");
    const FraSettings cfg = {20.0, 2000.0, -20.0, 0.07, 0.24, 5, 0, 0, -1, false, false, 0.0, 0.0, 0u, 0u, 0.0, 1u};
    const FraStreamKeys keys = {1, 1, 1, 1};
    FraLoop loop;
    FraRun run;
    uint64_t first = 0;
    const char* why = loop.stepped(run, cfg, keys, &first);
    check("dwell per point: started (1 = no refusal)", why == nullptr ? 1.0 : 0.0, 1.0, 0.0);
    check("dwell per point: complete (1 = yes)", run.state.load() == FRA_COMPLETE ? 1.0 : 0.0, 1.0, 0.0);
    check_alignment_table("dwell per point", run, 0.5);
    check("dwell per point: the result's shortest dwell, 240 ms at 200 Hz to 2 kHz (s)", run.info.dwell_s, 0.24, 1e-12);
    check("dwell per point: the result's longest dwell, 16 periods of 20 Hz (s)", run.info.dwell_max_s, 0.8, 1e-12);
    // The schedule worked out here from Eq. 335 alone: the pilot (0.35 s) and 0.10 s of silence, then per step the
    // settle (70 ms), the step's own dwell, the 5 ms ramp down and the 20 ms gap, at 48 kHz.
    const uint64_t prelude = 16800 + 4800, settle = 3360, ramp = 240, gap = 960;
    uint64_t at = prelude, tone_end = 0;
    for (int k = 0; k < 5; ++k) {
        const double f = 20.0 * std::pow(100.0, k / 4.0);
        const uint64_t dwell = static_cast<uint64_t>(std::llround(std::max(0.24, 16.0 / f) * 48000.0));
        tone_end = at + settle + dwell;  // the end of this step's window, where its ramp down starts
        at = tone_end + ramp + gap;
    }
    check("dwell per point: the run's length from the dwells (frames; 129503 = 2.70 s, 0.8 s a point before: 236400)",
          static_cast<double>(at), 129503.0, 0.0);
    check("dwell per point: the last step's tone at full level just before its ramp (largest |output|; -20 dBFS)",
          loop.peak(first + tone_end - 480, first + tone_end), 0.1, 0.002);
    check("dwell per point: silence after the last ramp, through the gap and 0.1 s more (largest |output|)",
          loop.peak(first + tone_end + ramp, first + at + 4800), 0.0, 0.0);
}
'''

pairs = [
    ("""    check("  its quality (sqrt(b / (1 + b)), scatter 1 / sqrt(144000) = 0.0026)", kept->quality,
          std::sqrt(1e-3 / (1.0 + 1e-3)), 0.008);
}
""",
     """    check("  its quality (sqrt(b / (1 + b)), scatter 1 / sqrt(144000) = 0.0026)", kept->quality,
          std::sqrt(1e-3 / (1.0 + 1e-3)), 0.008);
}
""" + FUNCTION),
    ("""    check_fra_alignment();
    std::printf("%d checks, %d failed\\n", g_checks, g_failures);""",
     """    check_fra_alignment();
    check_fra_dwell_per_point();
    std::printf("%d checks, %d failed\\n", g_checks, g_failures);"""),
]
for old, new in pairs:
    if s.count(old) != 1:
        raise SystemExit(f"{s.count(old)} occurrences of {old[:70]!r}")
    s = s.replace(old, new)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("engine/diagnostics/dsp_checks.cpp edited;", "CRLF" if crlf else "LF")
