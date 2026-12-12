p = "dsp_checks.cpp"
s = open(p, encoding='utf-8', newline='').read()
crlf = "\r\n" in s
def rep(old, new):
    global s
    if crlf: old, new = old.replace("\n", "\r\n"), new.replace("\n", "\r\n")
    assert s.count(old) == 1, old[:70]
    s = s.replace(old, new)
rep("""// it (the streaming filter, gf_prepare_stream), through a loopback stand-in: the input is the output, recorded for the
// excitation and 0.5 s after it. Without a recorded reference input the run divides by the rendered output, or, with a
// filter on the slot, by the excitation that fra_excitation_reference renders without the filter. fra_sweep_deconvolve
// gives the impulse response; its DFT is compared, bin by bin from 100 Hz to 10 kHz, with H of the filter (Eq. 86), or
// with 1 without a filter. Only bins where the reference holds at least 1e-4 of its largest power are compared: there
// the deconvolution's regularisation (1e-8 of that power, fra.cpp) shrinks the response by at most 1e-4, and the
// tolerance is twice that for the float32 rounding of the reference and the response.""",
"""// it (the streaming filter, gf_prepare_stream), through a loopback stand-in: the input is the output, recorded for the
// excitation and 0.5 s after it. Without a recorded reference input the run divides by the rendered output, or, with a
// filter on the slot, by the excitation that fra_excitation_reference renders without the filter. For the sweeps
// fra_sweep_deconvolve gives the impulse response from the whole record; for the periodic excitations (one lead-in
// period and seven averaged, as run_periodic reads them) fra_periodic_deconvolve gives it from the means of periods 1
// to 7, on the period's own bins. Its DFT is compared, bin by bin from 100 Hz to 10 kHz, with H of the filter (Eq. 86),
// or with 1 without a filter. Only bins where the reference holds at least 1e-4 of its largest power are compared:
// there the deconvolution's regularisation (1e-8 of that power, fra.cpp) shrinks the response by at most 1e-4, and the
// tolerance is twice that for the float32 rounding of the reference and the response.""")
rep("""        const uint32_t period = method == 2 ? 4096u : 4095u;  // order 12; 8 periods
        *length = 8ull * period;
    }
    const uint32_t ramp = static_cast<uint32_t>(std::min<uint64_t>(kFs / 200, *length / 4));
    if (method == 2)
        n = gen_add_periodic_noise(st, 1, 4096, false, 20.0, 20000.0, 1.0, 1, 0, *length - ramp, ramp, false);
    if (method == 3) n = gen_add_mls(st, 1, 12, amplitude, 0, *length - ramp, ramp);
    Source& s = st->src[n];
    s.ramp_frames = ramp;
    if (method == 2) {  // scaled to its peak, as prepare_sweep does
        double peak = 0.0;
        for (uint32_t i = 0; i < s.table_len; ++i) peak = std::max(peak, std::fabs(static_cast<double>(s.table[i])));
        s.amplitude = amplitude / peak;
    }
    return n;""",
"""        const uint32_t period = method == 2 ? 4096u : 4095u;  // order 12; a lead-in period and 7 averaged
        *length = 8ull * period;
    }
    const uint32_t ramp = static_cast<uint32_t>(std::min<uint64_t>(kFs / 200, *length / 4));
    // the periodic excitations ramp out after their last period, as prepare_sweep plays them
    if (method == 2) n = gen_add_periodic_noise(st, 1, 4096, false, 20.0, 20000.0, 1.0, 1, 0, *length, ramp, false);
    if (method == 3) n = gen_add_mls(st, 1, 12, amplitude, 0, *length, ramp);
    Source& s = st->src[n];
    s.ramp_frames = ramp;
    if (method == 2) {  // scaled to its peak, as prepare_sweep does
        FraSettings cfg = {};
        cfg.excitation = 2;
        double peak = 0.0, rms = 0.0;
        s.amplitude = fra_excitation_amplitude(cfg, &s, 4096, amplitude, &peak, &rms);
    }
    return n;""")
rep("""// Deconvolve `response` by `excitation` (its frames, then zeros, as run_sweep places them) and compare with H of
// `expect` (null: 1).
static FraMeasure fra_measure(const std::vector<float>& excitation, const std::vector<float>& response, uint32_t record,
                              const GenFilter* expect) {
    uint32_t nfft = 4;""",
"""// The periodic runs (run_periodic): the means of periods 1 .. 7 of `excitation` and `response` (a lead-in period
// before them), divided on the period's bins, compared with H of `expect` (null: 1) as fra_measure compares.
static FraMeasure fra_measure_periodic(const std::vector<float>& excitation, const std::vector<float>& response,
                                       uint32_t N, const GenFilter* expect) {
    const uint32_t P = 7;
    std::vector<double> xm(N, 0.0), ym(N, 0.0), ir(N), H(N + 2), X(N + 2), work(N);
    for (uint32_t p = 1; p <= P; ++p)
        for (uint32_t i = 0; i < N; ++i) {
            xm[i] += excitation[static_cast<size_t>(p) * N + i] / static_cast<double>(P);
            ym[i] += response[static_cast<size_t>(p) * N + i] / static_cast<double>(P);
        }
    fra_periodic_deconvolve(xm.data(), ym.data(), N, kFs, 20.0, 20000.0, ir.data());
    FftRealD* f = fft_reald_create(N);
    fft_reald_forward(f, ir.data(), H.data(), work.data());
    fft_reald_forward(f, xm.data(), X.data(), work.data());
    fft_reald_destroy(f);
    double xmax = 0.0;
    for (uint32_t k = 0; k <= N / 2; ++k) xmax = std::max(xmax, X[2 * k] * X[2 * k] + X[2 * k + 1] * X[2 * k + 1]);
    FraMeasure m = {0.0, 0.0, 0.0, 0};
    double nearest = 1e300;
    for (uint32_t k = static_cast<uint32_t>(100.0 * N / kFs); k <= static_cast<uint32_t>(10000.0 * N / kFs); ++k) {
        if (X[2 * k] * X[2 * k] + X[2 * k + 1] * X[2 * k + 1] < 1e-4 * xmax) continue;
        double tr = 1.0, ti = 0.0;
        if (expect != nullptr) gf_response_bin(expect, k, N, &tr, &ti);
        m.worst = std::max(m.worst, std::hypot(H[2 * k] - tr, H[2 * k + 1] - ti) / std::hypot(tr, ti));
        ++m.bins;
        const double d = std::fabs(static_cast<double>(k) * kFs / N - 1000.0);
        if (d < nearest) {
            nearest = d;
            m.at_1k = std::hypot(H[2 * k], H[2 * k + 1]);
            m.h_1k = std::hypot(tr, ti);
        }
    }
    return m;
}

// Deconvolve `response` by `excitation` (its frames, then zeros, as run_sweep places them) and compare with H of
// `expect` (null: 1). A periodic excitation (period > 0) goes to fra_measure_periodic.
static FraMeasure fra_measure(const std::vector<float>& excitation, const std::vector<float>& response, uint32_t record,
                              const GenFilter* expect, uint32_t period = 0) {
    if (period > 0) return fra_measure_periodic(excitation, response, period, expect);
    uint32_t nfft = 4;""")
rep("""            const uint32_t record = static_cast<uint32_t>(length) + kFs / 2;""",
"""            const uint32_t record = static_cast<uint32_t>(length) + kFs / 2;
            const uint32_t period = method == 2 ? 4096u : method == 3 ? 4095u : 0u;""")
rep("""                const FraMeasure m = fra_measure(ring, played, record, nullptr);  // as before: the output is the reference""",
"""                const FraMeasure m = fra_measure(ring, played, record, nullptr, period);  // the output is the reference""")
rep("""                const FraMeasure m = fra_measure(excitation, played, record, F);
                std::snprintf""",
"""                const FraMeasure m = fra_measure(excitation, played, record, F, period);
                std::snprintf""")
rep("""                const FraMeasure old = fra_measure(ring, played, record, F);""",
"""                const FraMeasure old = fra_measure(ring, played, record, F, period);""")
rep("""                    const FraMeasure e = fra_measure(excitation, exact, record, F);""",
"""                    const FraMeasure e = fra_measure(excitation, exact, record, F, period);""")
rep("""    c = swept; c.excitation = 4; c.order = 12; c.points = 9; add("MLS played 9 times", c, "Periods played: 1 to 8.");""",
"""    c = swept; c.excitation = 4; c.order = 12; c.points = 65; add("MLS averaged 65 times", c, "Periods averaged: 1 to 64.");""")
rep("""    c = swept; c.excitation = 4; c.order = 17; c.points = 8;
    add("MLS of order 17 played 8 times", c, "Sweep too long at this rate.");""",
"""    c = swept; c.excitation = 4; c.order = 17; c.points = 8;  // a period of 131071 frames, an input ring of 131072
    add("MLS of order 17 into an input ring of 131072 frames", c, "Period too long for buffers.");
    c = swept; c.excitation = 2; c.order = 12; c.points = 4; c.level_rms = true; c.level_dbfs = -1.0;
    add("periodic white noise at an rms of -1 dBFS", c, "Peak above the level limit.");""")
open(p, 'w', encoding='utf-8', newline='').write(s)
print("ok")
