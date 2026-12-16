"""The code faults that the sweep of the information tips found (framework_plan.md, Section 83.4), fixed at the user's
request, with their checks, the tips that described them and the notes:
1. The main page's live THD+N, SINAD, ENOB and dynamic range take the fundamental's main lobe from every window's half
   width (meas_lobe_by_code reads kLobeHalfWidth), not from a table of the first five windows; main_check gains the
   half widths and a sine half a bin off under HFT144D.
2. An arbitrary waveform's Peak (V) and RMS on the Generator page include the prepared table's peak and rms, so that
   they are right with Normalise peak unticked (generator.js).
3. The refusal of a filter on a source slot names sources 1 to 6 (gateway/src/genfilter.cpp), and the filter editor's
   line names every streaming kind that refuses more than 1023 taps (genfilter.js).
4. The FRA's run-length tooltip covers Sequence orders 4 to 20 (fra.js).
5. The Files page has an Impedance group (files.js).
6. sweep_calc.h's comments say what the lists refuse; the plan's early design text points to the removal of the swept
   record's limit.
The tips' texts change in the info_tips_texts_*.py modules (written again with info_tips_apply.py --only), and plan
Section 83 records the fixes (83.4 and a new 83.6). Each replacement must match exactly once. Argument: the
repository root.

    python fix_code_faults_83.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()


def edit(rel, pairs):
    p = ROOT / rel
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        if (new and s.count(new) == 1) or (not new and s.count(old) == 0):  # applied by an earlier run
            continue
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: expected one match, found {n}: {old[:80]!r}")
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"{rel}: {len(pairs)} edits")


# 1. the lobe of every window
edit("gateway/src/measure.cpp", [
    ("""int meas_lobe_by_code(int code, int def) {
    static const int kLobe[5] = {1, 2, 4, 5, 7};
    return code >= 0 && code < 5 ? kLobe[code] : def;
}""",
     """int meas_lobe_by_code(int code, int def) {
    // the engine's window codes are the gateway's window kinds in the same order (spectrum.h, WindowKind; kWindowNames)
    return code >= 0 && code < kProcWindows ? kLobeHalfWidth[code] : def;
}"""),
])
edit("gateway/src/measure.h", [
    ("""// Main-lobe half width in bins of the windows, by the engine's window code, the first zero of each window's response
// (sources in processing.cpp, kLobeHalfWidth): rectangular""",
     """// Main-lobe half width in bins of the windows, by the engine's window code, the first zero of each window's response:
// kLobeHalfWidth of processing.cpp, which also holds the sources, for every window (plan Section 83.4): rectangular"""),
])
edit("gateway/checks/main_check.cpp", [
    ("""static void check_measure() {
""",
     """static void check_measure() {
    // The fundamental's main lobe by the engine's window code, as the readout's THD+N takes it (meas_lobe_by_code): every
    // window's half width, as kLobeHalfWidth gives it, 7 bins for the default Flat top, HFT144D (plan Section 83.4).
    for (int k = 0; k < kProcWindows; ++k)
        check_int(std::string("meas_lobe_by_code(") + kWindowNames[k] + ")", meas_lobe_by_code(k, -1), kLobeHalfWidth[k]);
    check_int("meas_lobe_by_code: a code beyond the windows takes the default", meas_lobe_by_code(kProcWindows, 5), 5);
    {
        // A sine of 0.5 FS half a bin off bin 1000 at N = 8192 and 48 kHz under HFT144D, its one-sided power per bin
        // c_k |X_k|^2 / S_1^2 as the engine gives it, from a direct DFT: with the window's own half width its THD+N lies
        // at the window's floor; with 5 bins part of its own lobe counts as noise.
        const uint32_t N = 8192, B = N / 2 + 1;
        const double fs = 48000.0, kf = 1000.5, pi = std::acos(-1.0);
        const int win = window_code("hft144d");
        std::vector<double> w, cs(N), sn(N), x(N), p(B);
        window_values(win, N, &w);
        double s1 = 0.0;
        for (uint32_t n = 0; n < N; ++n) {
            s1 += w[n];
            x[n] = 0.5 * std::sin(2.0 * pi * kf * n / N) * w[n];
            cs[n] = std::cos(2.0 * pi * n / N);
            sn[n] = std::sin(2.0 * pi * n / N);
        }
        for (uint32_t k = 0; k < B; ++k) {
            double re = 0.0, im = 0.0;
            uint32_t m = 0;  // k n mod N
            for (uint32_t n = 0; n < N; ++n) {
                re += x[n] * cs[m];
                im -= x[n] * sn[m];
                m += k;
                if (m >= N) m -= N;
            }
            p[k] = (k == 0 || k == N / 2 ? 1.0 : 2.0) * (re * re + im * im) / (s1 * s1);
        }
        const MeasSpectrum ok = meas_spectrum(p.data(), B, fs, N, window_enbw_bins(win), meas_lobe_by_code(win, 5));
        const MeasSpectrum narrow = meas_spectrum(p.data(), B, fs, N, window_enbw_bins(win), 5);
        std::printf("    HFT144D, a sine half a bin off: THD+N %.1f dB with the window's half width, %.1f dB with 5 bins\\n",
                    ok.thdn_db, narrow.thdn_db);
        check_num("HFT144D, a sine half a bin off: THD+N with the window's half width below -120 dB (1 = yes)",
                  ok.thdn_db < -120.0 ? 1 : 0, 1, 0);
        check_num("  its level, 20 log10 0.5 (dBFS)", ok.level_dbfs, 20.0 * std::log10(0.5), 0.01);
        check_num("  with 5 bins, part of its own lobe counted as noise: THD+N above -70 dB (1 = yes)",
                  narrow.thdn_db > -70.0 ? 1 : 0, 1, 0);
    }
"""),
])

# 2. an arbitrary waveform's peak and rms in volts
edit("frontend/web/generator.js", [
    ("""    if (kind === "table") {
        if (rec && rec.table_peak > 0 && rec.table_rms > 0) return rec.table_rms / rec.table_peak;
        return null;
    }""",
     """    // a table: the engine plays its prepared samples times a, so its rms per unit of a is the prepared table's rms,
    // its rms over its peak with Normalise peak ticked and its own rms as loaded without (plan Section 83.4)
    if (kind === "table") return rec && rec.table_rms > 0 ? rec.table_rms : null;"""),
    ("""// A level in dBFS in the block's units""",
     """// A table's peak per unit of its level a: the prepared table's peak, 1 with Normalise peak ticked; 1 for other kinds.
function tablePeak(kind, rec) { return kind === "table" && rec && rec.table_peak > 0 ? rec.table_peak : 1; }

// A level in dBFS in the block's units"""),
    ("""    const head = isPulse(kind, sub) ? `${voltText(2 * v)} p-p` : `${voltText(v)} peak`;""",
     """    const head = isPulse(kind, sub) ? `${voltText(2 * v)} p-p` : `${voltText(v * tablePeak(kind, rec))} peak`;"""),
    ("""function voltsConv(u, kind, shape) {
    const scale = isPulse(kind, shape) ? 2 * u.k : PEAK_KINDS.includes(kind) ? u.k : u.k / Math.SQRT2;  // V at 0 dBFS""",
     """// peak: a table's peak per unit of its level (tablePeak), 1 for the other kinds.
function voltsConv(u, kind, shape, peak = 1) {
    const scale = (isPulse(kind, shape) ? 2 * u.k : PEAK_KINDS.includes(kind) ? u.k : u.k / Math.SQRT2) * peak;  // V at 0 dBFS"""),
    ("""    if (dlgUnits.volts) followField("d-volts", s.level_db, voltsConv(dlgUnits, $("d-kind").value, String(s.sub)));""",
     """    if (dlgUnits.volts)
        followField("d-volts", s.level_db, voltsConv(dlgUnits, $("d-kind").value, String(s.sub), tablePeak(s.kind, s)));"""),
    ("""        const c = voltsConv(u, kind, $("d-shape").value), w = unitFields.get("d-volts"), fs = readField("d-level", NaN);""",
     """        const rec = state && editing !== null ? state.sources[editing] : null;
        const c = voltsConv(u, kind, $("d-shape").value, tablePeak(kind, rec)), w = unitFields.get("d-volts");
        const fs = readField("d-level", NaN);"""),
    ("""a = 10^(L/20) FS, it is the rms of a sine of that peak; Peak (V) gives K·a and, for a square or pulse, Peak " +""",
     """a = 10^(L/20) FS, it is the rms of a sine of that peak; Peak (V) gives K·a (for an arbitrary waveform times its " +
    "table's peak, 1 with Normalise peak ticked) and, for a square or pulse, Peak " +"""),
])

# 3. the generator filter's slots and streaming kinds
edit("gateway/src/genfilter.cpp", [
    ("""std::string what = to_tone ? "tone slot (tones 2 to 4)" : "source slot (sources 1 to 8)";""",
     """std::string what = to_tone ? "tone slot (tones 2 to 4)" : "source slot (sources 1 to 6)";  // 7, 8: the inputs'"""),
])
edit("frontend/web/genfilter.js", [
    ("""            "More than 1023 taps: noise and sweeps refuse it."] : []);""",
     """            "More than 1023 taps: white and pink noise, sweeps, the inputs' pass-through, control outputs and file " +
            "playback refuse it."] : []);"""),
])

# 4. the FRA's run length for every order
edit("frontend/web/fra.js", [
    ("""    if (!(rate > 0) || !(order >= 10 && order <= 17) || !(periods >= 0)) return null;""",
     """    if (!(rate > 0) || !(order >= 4 && order <= 20) || !(periods >= 0)) return null;  // the field's range"""),
])

# 5. the Impedance group on the Files page
edit("frontend/web/files.js", [
    ("""    ["Meters", [["meters", "Meters",""",
     """    ["Impedance", [
        ["impedance", "Result", "The Impedance page's corrected sweep with every representation and the flags, naming " +
            "the calibration set and the steps skipped"]]],
    ["Meters", [["meters", "Meters","""),
])

# 6. the comments and the plan's early text
edit("gateway/src/sweep_calc.h", [
    ("""// is not positive, a level above 0 dBFS or below -140 dBFS, more than 2000 levels.""",
     """// is not positive, a level above 0 dBFS, more than kSweepMaxSteps levels (a memory guard)."""),
    ("""// for a frequency that is not positive, a stop not above the start, fewer than 1 point per decade, more than 2000.""",
     """// for a frequency that is not positive, a stop not above the start, fewer than 1 point per decade, more than
// kSweepMaxSteps."""),
    ("""// levels. False with the reason beyond 2000 steps.""",
     """// levels. False with the reason beyond kSweepMaxSteps steps."""),
])
edit("notes/framework/framework_plan.md", [
    ("""(`kMaxSweepRecord`, $2^{20}$ frames) gives no SNR rather than a refusal.""",
     """(`kMaxSweepRecord`, $2^{20}$ frames, a limit removed later, Table 118) gives no SNR rather than a refusal."""),
])

# the tips
D = "notes/framework/scripts_archive/frontend_edits/"
edit(D + "info_tips_texts_main.py", [
    ("""# After the lobe-table fix (main_page.cpp:698 taking kLobeHalfWidth of processing.cpp:39, as the Python reference's
# LOBE_HALF_WIDTH does), replace in the text below the clause (it sits on one line)
#     5 Flat top, SciPy; 7 Blackman-Harris, 7 terms; 5 the other four windows)
# by
#     5 Flat top, SciPy and Flat top, HFT90D; 6 Flat top, HFT116D; 7 Blackman-Harris, 7 terms, Albrecht minimum
#     sidelobe, 7 terms and Flat top, HFT144D)""",
     """# The half widths below are those of every window since the lobe-table fix (fix_code_faults_83.py; plan Section 83.6)."""),
    ("""5 Flat top, SciPy; 7 Blackman-Harris, 7 terms; 5 the other four windows)""",
     """5 Flat top, SciPy and Flat top, HFT90D; 6 Flat top, HFT116D; 7 Blackman-Harris, 7 terms, Albrecht minimum sidelobe, 7 terms and Flat top, HFT144D)"""),
])
edit(D + "info_tips_texts_generator.py", [
    ("""for an arbitrary waveform $a$ times
the loaded table's rms over its peak.""",
     """for an arbitrary waveform $a$ times
the prepared table's rms, its rms over its peak with Normalise peak ticked and its own rms as loaded without."""),
    ("""and multiplied by $a$; the line under the waveform gives their raw peak.""",
     """and multiplied by $a$, so that Peak (V) and RMS give $a$ times their peak and their rms; the line under the waveform
gives their raw peak."""),
])
edit(D + "info_tips_texts_fra.py", [
    (""" (for orders 10 to 17)""", ""),
])

# the plan's Section 83
edit("notes/framework/framework_plan.md", [
    ("""### 83.4 What the check found in the code, left for the user

These are faults of the code, not of the tips; the tips describe the code as it is.""",
     """### 83.4 What the check found in the code

These were faults of the code, not of the tips. The user asked for them to be fixed at once; Section 83.6 gives the
fixes."""),
    ("""   with the correct width, computed in the review from the windows' coefficients in `engine/src/spectrum.cpp`, not
   measured. The SNR is not affected. The Scope and spectrum page's
   Measurements tip keeps, beside its entry in `info_tips_texts_main.py`, the clause to put in after a fix.""",
     """   with the correct width, computed in the review from the windows' coefficients in `engine/src/spectrum.cpp`, not
   measured. The SNR is not affected."""),
    ("""6. The plan's table of the FRA's limits still gives a record of at most $2^{20}$ frames for the sweep's SNR, which the
   code no longer has; the limit is the input's ring. Comments in `gateway/src/sweep_calc.h` still speak
   of 2000 steps.""",
     """6. Comments in `gateway/src/sweep_calc.h` still spoke of 2000 steps and of a refusal below −140 dBFS that the code
   does not have. The review also read the plan's early design of the sweep's SNR, which gives a record of at most
   $2^{20}$ frames; Table 118 records that this limit was removed later, so only a pointer to it was missing."""),
])

SECTION = r"""

### 83.6 The faults fixed

Each fault of Section 83.4 is fixed, in the same order (`scripts_archive/engine_edits/fix_code_faults_83.py`).

1. `meas_lobe_by_code` now reads the spectrum's own table, `kLobeHalfWidth`, for every window code, the engine's codes
   being the gateway's window kinds in the same order; the Python reference, `measure.py`'s `LOBE_BY_CODE`, already
   held all nine. `gateway/checks/main_check.cpp` checks the nine half widths and a sine of 0.5 FS half a bin off bin
   1000 at $N=8192$ under HFT144D, from a direct DFT: its THD+N with the window's half width lies below −120 dB, its
   level reads $20\log_{10}0.5$ dBFS, and with 5 bins its THD+N lies above −70 dB, which is the fault the fix removes.
   The Scope and spectrum page's Measurements tip gives every window's half width.
2. The Generator page's Peak (V) and the peak in the block's level line take $K a$ times the prepared table's peak,
   and RMS $K a$ times the prepared table's rms, the engine playing the prepared samples times $a$: with Normalise peak
   ticked the peak is 1 and nothing changes; without it the peak and the rms are those of the samples as loaded. The
   tips beside RMS and Normalise peak and the units' tip say so.
3. The refusal names sources 1 to 6 (7 and 8 are the inputs' rows), and the filter editor's line names white and pink
   noise, sweeps, the inputs' pass-through, control outputs and file playback as refusing more than 1023 taps.
4. The tooltip of Periods averaged gives the run's length for every Sequence order the field takes, 4 to 20; the tip
   no longer limits it to orders 10 to 17.
5. The Files page lists the Impedance page's result in a group of its own, Impedance, as Result.
6. The comments of `sweep_calc.h` say what the lists refuse, and the early design text points to Table 118.

The gateway was built and its checks run, the engine unchanged; Section 83.5's page checks were run again.
"""
p = ROOT / "notes/framework/framework_plan.md"
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
if "### 83.6 " in s:
    raise SystemExit("framework_plan.md already has a Section 83.6")
s = s.rstrip("\n") + SECTION
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("framework_plan.md: Section 83.6 appended")
