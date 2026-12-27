"""Finding 1 of fra_impulse_review.md, options B and D, the engine's part (the gateway and the page follow apart).

B: the impulse methods' excitation may play beyond the analysis band. FraSettings gains excite_below_oct and
excite_above_oct (0 to 4 octaves each, refused by name otherwise); command 73 carries them in iargs[0], bits 17 to 26
and 27 to 36, in hundredths of an octave. fra_excitation_band gives the band played, low 2^-below to
min(high 2^above, 0.45 fs) and never below high; the sweep, the periodic noise and the regularised division take it
(the MLS plays its whole band, so for it only the division's band widens); the external trigger ignores the margins.
The analysis band stays the user's; ImpulseResultInfo carries the band played as two floats (104 bytes).

D: the unity path's impulse, the inverse transform of |X|^2 / (|X|^2 + eps) with the division's own eps, which is what
the division gives for a reference divided by itself (fra_sweep_unity, fra_periodic_unity; eps shared through
regulariser_eps), on the frames of the impulse; published as the impulse slot's last channel with RESF_UNITY (bit 12).
kImpulseChannels 3, kResultsLayoutVersion 16 (and layout.py). The gateway's reading of the noise channel follows the
flag in the same change, so that a result without noise is not read as having it.

dsp_checks: the band played for given margins; the unity path's impulse of a sweep and of a period against the division
of the reference by itself, against a device 0.5 x[n - 137], even and peaked at lag 0; margins of 4.01 and -0.5 octaves
refused by name; a two-input external trigger publishes its unity channel, flagged, equal to the impulse for y = x, and
the band played equal to the analysis band.
Usage: python fix_finding1_engine_bd.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


staged = {}  # every file's new text, written only once every edit of every file has matched


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes()
    crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: {n} matches for {old[:70]!r}; nothing written")
        s = s.replace(old, new)
    staged[p] = (s.replace("\n", "\r\n") if crlf else s).encode("utf-8")
    print(rel, len(pairs), "edits staged")


# --- results_layout.h ---------------------------------------------------------------------------------------------
edit("engine/src/results_layout.h", [
    ("// (RESF_MARGIN) and gives a meters row the peak method in column 36 and an inter-sample over in its flags' bit 3,\n"
     "// framework_plan.md Section 155.11.\n"
     "constexpr uint32_t kResultsLayoutVersion = 15;",
     "// (RESF_MARGIN) and gives a meters row the peak method in column 36 and an inter-sample over in its flags' bit 3,\n"
     "// framework_plan.md Section 155.11. Version 16 gives the impulse result's info the band the excitation played\n"
     "// (ImpulseResultInfo's excite_low_hz and excite_high_hz) and the impulse slot a third channel, the unity path's\n"
     "// impulse (RESF_UNITY), fra_impulse_review.md, finding 1.\n"
     "constexpr uint32_t kResultsLayoutVersion = 16;"),
    ("// RES_IMPULSE (slot 4): channel 0 the impulse response, channel 1 the noise impulse on the same frames (plan Section 45);\n"
     "// `channels` is 1 when the run has no noise estimate.\n"
     "constexpr uint32_t kImpulseChannels = 2;",
     "// RES_IMPULSE (slot 4): channel 0 the impulse response; then the noise impulse on the same frames when the run has a\n"
     "// noise estimate (plan Section 45); then, flagged RESF_UNITY, the unity path's impulse on the same frames, the inverse\n"
     "// transform of the regularised division's |X|^2 / (|X|^2 + eps) (fra.h; fra_impulse_review.md, finding 1). So\n"
     "// `channels` is 1, 2 or 3.\n"
     "constexpr uint32_t kImpulseChannels = 3;"),
    ("    uint32_t level_rms;  // 1: the level was asked for as the rms, 0: as the peak\n"
     "};\n"
     "static_assert(sizeof(ImpulseResultInfo) == 96);  // within the 104 bytes from byte 152 of the buffer header",
     "    uint32_t level_rms;  // 1: the level was asked for as the rms, 0: as the peak\n"
     "    // The band the excitation played and the division regularised over (version 16): low_hz to high_hz widened by\n"
     "    // the margins asked for (fra_excitation_band, fra_run.h; fra_impulse_review.md, finding 1). low_hz and high_hz\n"
     "    // stay the analysis band.\n"
     "    float excite_low_hz, excite_high_hz;\n"
     "};\n"
     "static_assert(sizeof(ImpulseResultInfo) == 104);  // all of the 104 bytes from byte 152 of the buffer header"),
    ("                                // Section 155.11); first_index, end_index and x0 stay those of the span itself, so\n"
     "                                // that value m + i is the span's frame i, m the margin\n",
     "                                // Section 155.11); first_index, end_index and x0 stay those of the span itself, so\n"
     "                                // that value m + i is the span's frame i, m the margin\n"
     "    RESF_UNITY = 1u << 12,      // impulse: the last channel is the unity path's impulse (layout version 16;\n"
     "                                // fra_impulse_review.md, finding 1)\n"),
])

# --- fra_run.h --------------------------------------------------------------------------------------------------------
edit("engine/src/fra_run.h", [
    ("    bool level_rms = false;  // the impulse methods: level_dbfs is the excitation's rms, dB re a full-scale sine's rms\n"
     "                             // (AES17), not its peak; for a sine the two are the same number\n"
     "};",
     "    bool level_rms = false;  // the impulse methods: level_dbfs is the excitation's rms, dB re a full-scale sine's rms\n"
     "                             // (AES17), not its peak; for a sine the two are the same number\n"
     "    // The impulse methods' excitation beyond the analysis band (fra_impulse_review.md, finding 1, option B): the\n"
     "    // octaves below low_hz and above high_hz that the excitation plays as well and the division regularises over,\n"
     "    // 0 to 4 each (fra_excitation_band). The analysis band stays low_hz to high_hz; the external trigger, whose\n"
     "    // excitation the engine does not play, ignores them.\n"
     "    double excite_below_oct = 0.0, excite_above_oct = 0.0;\n"
     "};"),
    ("    // estimate, empty otherwise; published as the impulse slot's second channel.\n"
     "    std::vector<float> noise;\n",
     "    // estimate, empty otherwise; published as the impulse slot's second channel.\n"
     "    std::vector<float> noise;\n"
     "    // The unity path's impulse on the frames of `impulse` (fra_impulse_review.md, finding 1, option D): what the run's\n"
     "    // division gives for its reference divided by itself, which the gateway gates as it gates the impulse to find the\n"
     "    // gate's own error. Empty when the run has none (an external trigger with one input, which divides nothing).\n"
     "    // Published as the impulse slot's last channel, flagged RESF_UNITY.\n"
     "    std::vector<float> unity;\n"),
    ("double fra_excitation_amplitude(const FraSettings& cfg, const Source* noise, uint32_t period, double level,\n"
     "                                double* peak, double* rms_aes17);\n",
     "double fra_excitation_amplitude(const FraSettings& cfg, const Source* noise, uint32_t period, double level,\n"
     "                                double* peak, double* rms_aes17);\n"
     "// The band an impulse method's excitation plays and its division regularises over (fra_impulse_review.md, finding 1,\n"
     "// option B): from low_hz 2^-excite_below_oct to high_hz 2^excite_above_oct, the top at most 0.45 fs but never below\n"
     "// high_hz. The external trigger (excitation 6), whose excitation the engine does not play, keeps the analysis band.\n"
     "void fra_excitation_band(const FraSettings& cfg, double fs, double* f1, double* f2);\n"),
])

# --- fra.h ------------------------------------------------------------------------------------------------------------
edit("engine/src/fra.h", [
    ("bool fra_periodic_deconvolve(const double* x, const double* y, uint32_t n, double fs, double f_lo, double f_hi,\n"
     "                             double* ir, bool (*cancel)(void*) = nullptr, void* context = nullptr);\n",
     "bool fra_periodic_deconvolve(const double* x, const double* y, uint32_t n, double fs, double f_lo, double f_hi,\n"
     "                             double* ir, bool (*cancel)(void*) = nullptr, void* context = nullptr);\n"
     "\n"
     "// The unity path's impulse of the same regularised division (fra_impulse_review.md, finding 1, option D): the inverse\n"
     "// transform of B = |X|^2 / (|X|^2 + eps), X the reference's spectrum and eps as above, which is the impulse response\n"
     "// the division gives for y = x: real, even, largest at lag 0. A gate cuts it as it cuts the impulse, which gives the\n"
     "// gate's own error on a unity path. fra_sweep_unity: x as for fra_sweep_deconvolve, n_fft values into b;\n"
     "// fra_periodic_unity: one period of n frames as for fra_periodic_deconvolve, n values into b. False as those.\n"
     "bool fra_sweep_unity(const float* x, uint32_t n, double fs, double f_lo, double f_hi, uint32_t n_fft, double* b,\n"
     "                     bool (*cancel)(void*) = nullptr, void* context = nullptr);\n"
     "bool fra_periodic_unity(const double* x, uint32_t n, double fs, double f_lo, double f_hi, double* b,\n"
     "                        bool (*cancel)(void*) = nullptr, void* context = nullptr);\n"),
])

# --- fra.cpp ----------------------------------------------------------------------------------------------------------
edit("engine/src/fra.cpp", [
    ("// The regularised division of fra_sweep_deconvolve and fra_periodic_deconvolve, bin by bin over a transform of n_fft\n",
     "// eps of the regularised division at fk Hz: 1e-8 max|X|^2 inside [f_lo, f_hi], max|X|^2 outside (fra.h). The division,\n"
     "// its noise and the unity path's impulse share it.\n"
     "static double regulariser_eps(double fk, double f_lo, double f_hi, double xmax) {\n"
     "    return (fk >= f_lo && fk <= f_hi) ? 1e-8 * xmax : xmax;\n"
     "}\n"
     "\n"
     "// The regularised division of fra_sweep_deconvolve and fra_periodic_deconvolve, bin by bin over a transform of n_fft\n"),
    ("        const double fk = static_cast<double>(k) * fs / n_fft;\n"
     "        const double eps = (fk >= f_lo && fk <= f_hi) ? 1e-8 * xmax : xmax;\n"
     "        const double xr = X[2 * k], xi = X[2 * k + 1], yr = Y[2 * k], yi = Y[2 * k + 1];\n",
     "        const double fk = static_cast<double>(k) * fs / n_fft;\n"
     "        const double eps = regulariser_eps(fk, f_lo, f_hi, xmax);\n"
     "        const double xr = X[2 * k], xi = X[2 * k + 1], yr = Y[2 * k], yi = Y[2 * k + 1];\n"),
    ("        X[2 * k + 1] = (yi * xr - yr * xi) / den;\n"
     "    }\n"
     "    return true;\n"
     "}\n",
     "        X[2 * k + 1] = (yi * xr - yr * xi) / den;\n"
     "    }\n"
     "    return true;\n"
     "}\n"
     "\n"
     "// The unity path's spectrum of the same division (fra_sweep_unity, fra_periodic_unity): X becomes |X|^2 / (|X|^2 +\n"
     "// eps), real; the same arithmetic as regularised_divide(X, X), whose imaginary part is then exactly 0. False as\n"
     "// regularised_divide.\n"
     "static bool unity_spectrum(double* X, uint32_t n_fft, double fs, double f_lo, double f_hi) {\n"
     "    const size_t bins = n_fft / 2 + 1;\n"
     "    double xmax = 0.0;\n"
     "    for (size_t k = 0; k < bins; ++k) xmax = std::fmax(xmax, X[2 * k] * X[2 * k] + X[2 * k + 1] * X[2 * k + 1]);\n"
     "    if (!(xmax > 0.0 && std::isfinite(xmax))) return false;\n"
     "    for (size_t k = 0; k < bins; ++k) {\n"
     "        const double fk = static_cast<double>(k) * fs / n_fft;\n"
     "        const double xr = X[2 * k], xi = X[2 * k + 1];\n"
     "        const double p = xr * xr + xi * xi;\n"
     "        X[2 * k] = p / (p + regulariser_eps(fk, f_lo, f_hi, xmax));\n"
     "        X[2 * k + 1] = 0.0;\n"
     "    }\n"
     "    return true;\n"
     "}\n"),
    ("            const double fk = static_cast<double>(k) * fs / n;\n"
     "            const double eps = (fk >= f_lo && fk <= f_hi) ? 1e-8 * xmax : xmax;\n",
     "            const double fk = static_cast<double>(k) * fs / n;\n"
     "            const double eps = regulariser_eps(fk, f_lo, f_hi, xmax);\n"),
    ("    fft_reald_destroy(f);\n"
     "    std::free(buf);\n"
     "    std::free(work);\n"
     "    std::free(X);\n"
     "    std::free(Y);\n"
     "    return ok && !cancelled();\n"
     "}\n",
     "    fft_reald_destroy(f);\n"
     "    std::free(buf);\n"
     "    std::free(work);\n"
     "    std::free(X);\n"
     "    std::free(Y);\n"
     "    return ok && !cancelled();\n"
     "}\n"
     "\n"
     "bool fra_sweep_unity(const float* x, uint32_t n, double fs, double f_lo, double f_hi, uint32_t n_fft, double* b,\n"
     "                     bool (*cancel)(void*), void* context) {\n"
     "    const auto cancelled = [&]() { return cancel && cancel(context); };\n"
     "    if (cancelled()) return false;\n"
     "    if (!x || !b || n == 0 || n_fft < 4 || n > n_fft / 2 || (n_fft & (n_fft - 1)) != 0 ||\n"
     "        !(f_lo >= 0.0 && f_hi > f_lo && f_hi <= 0.5 * fs) || !std::isfinite(fs)) return false;\n"
     "    for (uint32_t i = 0; i < n; ++i)\n"
     "        if (!std::isfinite(x[i])) return false;\n"
     "    FftRealD* f = fft_reald_create(n_fft);\n"
     "    const size_t bins = n_fft / 2 + 1;\n"
     "    double* buf = static_cast<double*>(std::calloc(n_fft, sizeof(double)));\n"
     "    double* work = static_cast<double*>(std::malloc(n_fft * sizeof(double)));\n"
     "    double* X = static_cast<double*>(std::malloc(2 * bins * sizeof(double)));\n"
     "    bool ok = f && buf && work && X && !cancelled();\n"
     "    if (ok) {\n"
     "        for (uint32_t i = 0; i < n; ++i) buf[i] = x[i];\n"
     "        ok = fft_reald_forward(f, buf, X, work) == 0 && !cancelled() && unity_spectrum(X, n_fft, fs, f_lo, f_hi) &&\n"
     "             fft_reald_inverse(f, X, b) == 0;\n"
     "    }\n"
     "    fft_reald_destroy(f);\n"
     "    std::free(buf);\n"
     "    std::free(work);\n"
     "    std::free(X);\n"
     "    return ok && !cancelled();\n"
     "}\n"
     "\n"
     "bool fra_periodic_unity(const double* x, uint32_t n, double fs, double f_lo, double f_hi, double* b,\n"
     "                        bool (*cancel)(void*), void* context) {\n"
     "    const auto cancelled = [&]() { return cancel && cancel(context); };\n"
     "    if (cancelled()) return false;\n"
     "    if (!x || !b || n < 4 || !(f_lo >= 0.0 && f_hi > f_lo && f_hi <= 0.5 * fs) || !std::isfinite(fs)) return false;\n"
     "    for (uint32_t i = 0; i < n; ++i)\n"
     "        if (!std::isfinite(x[i])) return false;\n"
     "    FftRealD* f = fft_reald_create(n);\n"
     "    const size_t bins = n / 2 + 1;\n"
     "    double* work = static_cast<double*>(std::malloc(n * sizeof(double)));\n"
     "    double* X = static_cast<double*>(std::malloc(2 * bins * sizeof(double)));\n"
     "    const bool ok = f && work && X && !cancelled() && fft_reald_forward(f, x, X, work) == 0 && !cancelled() &&\n"
     "                    unity_spectrum(X, n, fs, f_lo, f_hi) && fft_reald_inverse(f, X, b) == 0;\n"
     "    fft_reald_destroy(f);\n"
     "    std::free(work);\n"
     "    std::free(X);\n"
     "    return ok && !cancelled();\n"
     "}\n"),
])

# --- fra_run.cpp ------------------------------------------------------------------------------------------------------
CANCEL = "[](void* context) { return stopped(*static_cast<FraRun*>(context)); }"
edit("engine/src/fra_run.cpp", [
    # publish: the unity channel and its flag
    ("    // the impulse slot's second channel is the noise impulse, when the run has one (plan Section 45)\n"
     "    const bool noise = impulse && !run.noise.empty() && run.noise.size() == run.impulse.size();\n"
     "    b->channels = impulse ? (noise ? 2u : 1u) : kFraRows;\n"
     "    b->points = impulse ? static_cast<uint32_t>(run.impulse.size()) : width;\n"
     "    b->flags = flags | (run.filtered_input ? static_cast<uint32_t>(RESF_FILTERED) : 0u);\n",
     "    // the impulse slot's channels: the impulse, the noise impulse when the run has one (plan Section 45), and the unity\n"
     "    // path's impulse when the run has one, flagged (fra_impulse_review.md, finding 1)\n"
     "    const bool noise = impulse && !run.noise.empty() && run.noise.size() == run.impulse.size();\n"
     "    const bool unity = impulse && !run.unity.empty() && run.unity.size() == run.impulse.size();\n"
     "    b->channels = impulse ? 1u + (noise ? 1u : 0u) + (unity ? 1u : 0u) : kFraRows;\n"
     "    b->points = impulse ? static_cast<uint32_t>(run.impulse.size()) : width;\n"
     "    b->flags = flags | (run.filtered_input ? static_cast<uint32_t>(RESF_FILTERED) : 0u) |\n"
     "               (unity ? static_cast<uint32_t>(RESF_UNITY) : 0u);\n"),
    ("        if (noise)\n"
     "            std::memcpy(results_values(b) + run.impulse.size(), run.noise.data(), sizeof(float) * run.noise.size());\n",
     "        if (noise)\n"
     "            std::memcpy(results_values(b) + run.impulse.size(), run.noise.data(), sizeof(float) * run.noise.size());\n"
     "        if (unity)\n"
     "            std::memcpy(results_values(b) + (noise ? 2 : 1) * run.impulse.size(), run.unity.data(),\n"
     "                        sizeof(float) * run.unity.size());\n"),
    # run_sweep: the band played for the division, then the unity path's impulse
    ("    std::vector<double> circular(fft_length);\n"
     "    if (!fra_sweep_deconvolve(reference.data(), response.data(), static_cast<uint32_t>(record), run.rate,\n"
     "                               info.low_hz, info.high_hz, fft_length, circular.data(),\n",
     "    std::vector<double> circular(fft_length);\n"
     "    double f1 = 0.0, f2 = 0.0;  // the band played, over which the division regularises (fra_excitation_band)\n"
     "    fra_excitation_band(run.cfg, run.rate, &f1, &f2);\n"
     "    if (!fra_sweep_deconvolve(reference.data(), response.data(), static_cast<uint32_t>(record), run.rate,\n"
     "                               f1, f2, fft_length, circular.data(),\n"),
    ("    if (!(peak > 0.0)) {\n"
     "        finish(run, FRA_FAILED, \"No finite impulse response.\");\n"
     "        return;\n"
     "    }\n"
     "    run.impulse_info.first_frame = -before;\n"
     "    run.first = capture_start;\n",
     "    if (!(peak > 0.0)) {\n"
     "        finish(run, FRA_FAILED, \"No finite impulse response.\");\n"
     "        return;\n"
     "    }\n"
     "    // The unity path's impulse on the same frames (fra_impulse_review.md, finding 1, option D), computed in the buffer\n"
     "    // the impulse has left, so that a long sweep needs no second one; without it the result has no unity channel.\n"
     "    if (fra_sweep_unity(reference.data(), static_cast<uint32_t>(record), run.rate, f1, f2, fft_length,\n"
     "                        circular.data(), " + CANCEL + ", &run)) {\n"
     "        run.unity.resize(static_cast<size_t>(length));\n"
     "        for (int64_t frame = -before; frame < after; ++frame)\n"
     "            run.unity[frame + before] = static_cast<float>(circular[(frame + fft_length) % fft_length]);\n"
     "    }\n"
     "    run.impulse_info.first_frame = -before;\n"
     "    run.first = capture_start;\n"),
    # run_periodic: the band, the division, the unity path's impulse, the noise
    ("    const auto n = static_cast<int64_t>(N);\n"
     "    std::vector<double> circular(N);\n",
     "    const auto n = static_cast<int64_t>(N);\n"
     "    std::vector<double> circular(N);\n"
     "    double f1 = 0.0, f2 = 0.0;  // the band played (the MLS plays its whole band) and regularised over\n"
     "    fra_excitation_band(run.cfg, run.rate, &f1, &f2);\n"),
    ("        if (!fra_periodic_deconvolve(xm.data(), ym.data(), static_cast<uint32_t>(N), run.rate, info.low_hz,\n"
     "                                     info.high_hz, circular.data(),\n",
     "        if (!fra_periodic_deconvolve(xm.data(), ym.data(), static_cast<uint32_t>(N), run.rate, f1, f2,\n"
     "                                     circular.data(),\n"),
    ("        if (!(peak > 0.0)) return fit(\"No finite impulse response.\");\n"
     "        run.impulse_info.first_frame = -before;\n"
     "        return nullptr;\n",
     "        if (!(peak > 0.0)) return fit(\"No finite impulse response.\");\n"
     "        run.impulse_info.first_frame = -before;\n"
     "        // the unity path's impulse on the same frames (fra_impulse_review.md, finding 1, option D); none if it fails\n"
     "        run.unity.clear();\n"
     "        if (fra_periodic_unity(xm.data(), static_cast<uint32_t>(N), run.rate, f1, f2, circular.data(),\n"
     "                               " + CANCEL + ", &run)) {\n"
     "            run.unity.resize(static_cast<size_t>(N));\n"
     "            for (int64_t frame = -before; frame < n - before; ++frame)\n"
     "                run.unity[static_cast<size_t>(frame + before)] =\n"
     "                    static_cast<float>(circular[static_cast<size_t>((frame + n) % n)]);\n"
     "        }\n"
     "        return nullptr;\n"),
    ("                                static_cast<uint32_t>(N), run.rate, info.low_hz, info.high_hz, circular_noise.data(),\n",
     "                                static_cast<uint32_t>(N), run.rate, f1, f2, circular_noise.data(),\n"),
    # run_external with two inputs: the unity path's impulse
    ("                } else {\n"
     "                    have_pre = false;\n"
     "                }\n"
     "            }\n"
     "            if (have_pre) run.noise = std::move(pre);\n",
     "                } else {\n"
     "                    have_pre = false;\n"
     "                }\n"
     "                // the unity path's impulse on the same frames (fra_impulse_review.md, finding 1, option D)\n"
     "                if (fra_sweep_unity(x.data(), static_cast<uint32_t>(n), run.rate, info.low_hz, info.high_hz, fft,\n"
     "                                    ir.data(), " + CANCEL + ",\n"
     "                                    &run)) {\n"
     "                    run.unity.resize(n);\n"
     "                    for (uint64_t j = 0; j < n; ++j) run.unity[j] = static_cast<float>(ir[(fft + j - before) % fft]);\n"
     "                }\n"
     "            }\n"
     "            if (have_pre) run.noise = std::move(pre);\n"),
    # prepare_sweep: the margins refused out of range, and the band played
    ("    if (cfg.excitation > 5) return fit(\"Unknown excitation.\");\n",
     "    if (cfg.excitation > 5) return fit(\"Unknown excitation.\");\n"
     "    // the excitation beyond the analysis band (fra_impulse_review.md, finding 1, option B)\n"
     "    if (!(cfg.excite_below_oct >= 0.0 && cfg.excite_below_oct <= 4.0 && cfg.excite_above_oct >= 0.0 &&\n"
     "          cfg.excite_above_oct <= 4.0))\n"
     "        return fit(\"Excitation margins: 0 to 4 octaves.\");\n"
     "    double f1 = 0.0, f2 = 0.0;  // the band played; the analysis band stays cfg.low_hz to cfg.high_hz\n"
     "    fra_excitation_band(cfg, fs, &f1, &f2);\n"),
    ("        length = gen_sweep_frames(kind, cfg.low_hz, cfg.high_hz, frames(cfg.sweep_s), fs, &log_rate);\n",
     "        length = gen_sweep_frames(kind, f1, f2, frames(cfg.sweep_s), fs, &log_rate);\n"),
    ("        n = gen_add_sweep(&staging, mask, kind, cfg.low_hz, cfg.high_hz, frames(cfg.sweep_s),\n",
     "        n = gen_add_sweep(&staging, mask, kind, f1, f2, frames(cfg.sweep_s),\n"),
    ("        n = gen_add_periodic_noise(&staging, mask, period, cfg.excitation == 3, cfg.low_hz, cfg.high_hz,\n",
     "        n = gen_add_periodic_noise(&staging, mask, period, cfg.excitation == 3, f1, f2,\n"),
    ("                         ? sweep_harmonics_before(log_rate, cfg.low_hz, cfg.high_hz, fs, before, search + tail, fft_length)\n",
     "                         ? sweep_harmonics_before(log_rate, f1, f2, fs, before, search + tail, fft_length)\n"),
    # the band played, defined beside prepare_sweep
    ("static const char* prepare_sweep(const FraSettings& cfg, Generator& staging, const StreamViews& input,\n",
     "void fra_excitation_band(const FraSettings& cfg, double fs, double* f1, double* f2) {\n"
     "    if (cfg.excitation == 6) {  // the external trigger: the device plays its own excitation\n"
     "        *f1 = cfg.low_hz;\n"
     "        *f2 = cfg.high_hz;\n"
     "        return;\n"
     "    }\n"
     "    *f1 = cfg.low_hz * std::exp2(-cfg.excite_below_oct);\n"
     "    *f2 = std::max(cfg.high_hz, std::min(cfg.high_hz * std::exp2(cfg.excite_above_oct), 0.45 * fs));\n"
     "}\n"
     "\n"
     "static const char* prepare_sweep(const FraSettings& cfg, Generator& staging, const StreamViews& input,\n"),
    # every start clears the unity path's impulse
    ("    run.impulse.clear();\n"
     "    run.noise.clear();\n"
     "    run.first = run.end = 0;\n",
     "    run.impulse.clear();\n"
     "    run.noise.clear();\n"
     "    run.unity.clear();\n"
     "    run.first = run.end = 0;\n"),
    # the band played in the impulse result's info
    ("    run.impulse_info = {run.id, sweep.peak_dbfs, cfg.low_hz, cfg.high_hz, static_cast<double>(sweep.frames) / fs,\n"
     "                        static_cast<double>(sweep.tail) / fs, 0, 0, static_cast<uint32_t>(cfg.output),\n"
     "                        static_cast<uint32_t>(cfg.response), static_cast<int32_t>(cfg.reference), cfg.excitation,\n"
     "                        sweep.rms_dbfs, sweep.periods, cfg.level_rms ? 1u : 0u};\n",
     "    double excite_lo = 0.0, excite_hi = 0.0;  // the band the excitation plays (fra_impulse_review.md, finding 1)\n"
     "    fra_excitation_band(cfg, fs, &excite_lo, &excite_hi);\n"
     "    run.impulse_info = {run.id, sweep.peak_dbfs, cfg.low_hz, cfg.high_hz, static_cast<double>(sweep.frames) / fs,\n"
     "                        static_cast<double>(sweep.tail) / fs, 0, 0, static_cast<uint32_t>(cfg.output),\n"
     "                        static_cast<uint32_t>(cfg.response), static_cast<int32_t>(cfg.reference), cfg.excitation,\n"
     "                        sweep.rms_dbfs, sweep.periods, cfg.level_rms ? 1u : 0u, static_cast<float>(excite_lo),\n"
     "                        static_cast<float>(excite_hi)};\n"),
    ("                        std::numeric_limits<double>::quiet_NaN(), 0, 0};\n",
     "                        std::numeric_limits<double>::quiet_NaN(), 0, 0, static_cast<float>(cfg.low_hz),\n"
     "                        static_cast<float>(cfg.high_hz)};\n"),
])

# --- engine_main.cpp --------------------------------------------------------------------------------------------------
edit("engine/apps/engine_main.cpp", [
    ("                        cfg.output = lowest;  // the reference channel: the mask's lowest output\n"
     "                    }\n"
     "                }\n",
     "                        cfg.output = lowest;  // the reference channel: the mask's lowest output\n"
     "                    }\n"
     "                }\n"
     "                // Command 73's iargs[0], bits 17 to 26 and 27 to 36: the excitation's margins below and above the\n"
     "                // analysis band in hundredths of an octave (fra_impulse_review.md, finding 1, option B); the run\n"
     "                // refuses more than 4 octaves. Command 70 has none.\n"
     "                if (swept) {\n"
     "                    const auto packed = static_cast<uint64_t>(r->iargs[0]);\n"
     "                    cfg.excite_below_oct = static_cast<double>((packed >> 17) & 0x3FFu) / 100.0;\n"
     "                    cfg.excite_above_oct = static_cast<double>((packed >> 27) & 0x3FFu) / 100.0;\n"
     "                }\n"),
    ("                        DETAIL(\"requested: excitation %u, %g to %g Hz, %g dBFS %s, sweep %g s, tail %g s, order %u, \"\n"
     "                               \"%lld periods averaged\", excitation, cfg.low_hz, cfg.high_hz, cfg.level_dbfs,\n"
     "                               cfg.level_rms ? \"rms\" : \"peak\", cfg.sweep_s, cfg.tail_s, order,\n"
     "                               static_cast<long long>(cfg.points));\n",
     "                        DETAIL(\"requested: excitation %u, %g to %g Hz, %g dBFS %s, sweep %g s, tail %g s, order %u, \"\n"
     "                               \"%lld periods averaged, margins %g and %g octaves\", excitation, cfg.low_hz,\n"
     "                               cfg.high_hz, cfg.level_dbfs, cfg.level_rms ? \"rms\" : \"peak\", cfg.sweep_s,\n"
     "                               cfg.tail_s, order, static_cast<long long>(cfg.points), cfg.excite_below_oct,\n"
     "                               cfg.excite_above_oct);\n"),
])

# --- gateway: the noise channel read with the unity channel's flag ---------------------------------------------------
edit("gateway/src/fra_calc.cpp", [
    ("    // the noise impulse, the second channel when the engine has one (plan Section 45)\n"
     "    out->noise.clear();\n"
     "    if (r.h.channels >= 2 && r.values.size() >= 2 * static_cast<size_t>(r.h.points) * sizeof(float)) {\n",
     "    // the noise impulse, the second channel when the engine has one (plan Section 45); with RESF_UNITY the last channel\n"
     "    // is the unity path's impulse (fra_impulse_review.md, finding 1), and the noise is there only with three\n"
     "    out->noise.clear();\n"
     "    const uint32_t unity_rows = (r.h.flags & RESF_UNITY) != 0 ? 1u : 0u;\n"
     "    if (r.h.channels >= 2 + unity_rows && r.values.size() >= 2 * static_cast<size_t>(r.h.points) * sizeof(float)) {\n"),
])

# --- layout.py --------------------------------------------------------------------------------------------------------
edit("frontend/scm_client/layout.py", [
    ("RESULTS_VERSION = 15  # the results mapping",
     "RESULTS_VERSION = 16  # the results mapping"),
    ("# 15 lets a scope result hold frames beyond each end of its span (flag RESF_MARGIN, bit 11) and gives a meters row the\n"
     "# peak method in column 36 and an inter-sample over in its flags' bit 3, plan Section 155.11\n",
     "# 15 lets a scope result hold frames beyond each end of its span (flag RESF_MARGIN, bit 11) and gives a meters row the\n"
     "# peak method in column 36 and an inter-sample over in its flags' bit 3, plan Section 155.11\n"
     "# 16 gives the impulse result's info the band the excitation played (two floats after level_rms) and the impulse slot\n"
     "# a third channel, the unity path's impulse (flag RESF_UNITY, bit 12), fra_impulse_review.md finding 1\n"),
    ("RESF_MARGIN = 1 << 11\n",
     "RESF_MARGIN = 1 << 11\n"
     "# impulse: the last channel is the unity path's impulse (layout version 16; fra_impulse_review.md, finding 1)\n"
     "RESF_UNITY = 1 << 12\n"),
])

# --- dsp_checks.cpp ---------------------------------------------------------------------------------------------------
edit("engine/diagnostics/dsp_checks.cpp", [
    ("    c = swept; c.excitation = 4; c.order = 4; add(\"MLS of order 4\", c, \"MLS order: 5 to 19.\");\n",
     "    c = swept; c.excitation = 4; c.order = 4; add(\"MLS of order 4\", c, \"MLS order: 5 to 19.\");\n"
     "    // fra_impulse_review.md, finding 1: the excitation's margins beyond the analysis band, 0 to 4 octaves each\n"
     "    c = swept; c.excite_below_oct = 4.01; add(\"sweep: 4.01 octaves below the band\", c, \"Excitation margins: 0 to 4 octaves.\");\n"
     "    c = swept; c.excite_above_oct = -0.5; add(\"sweep: -0.5 octaves above the band\", c, \"Excitation margins: 0 to 4 octaves.\");\n"),
    ("static void check_fra_alignment() {\n",
     "// The excitation beyond the analysis band and the unity path's impulse (fra_impulse_review.md, finding 1, options B\n"
     "// and D): the band played for given margins (fra_excitation_band); the unity path's impulse of a sweep and of a period\n"
     "// against the division of the reference by itself, which it must equal, against a device 0.5 x[n - 137], whose\n"
     "// impulse must be half of it 137 frames later, and its shape, even and largest at lag 0.\n"
     "static void check_excitation_band_and_unity() {\n"
     "    std::printf(\"FRA: the band the excitation plays and the unity path's impulse (fra_impulse_review.md, finding 1)\\n\");\n"
     "    FraSettings cfg = {};\n"
     "    cfg.low_hz = 100.0;\n"
     "    cfg.high_hz = 10000.0;\n"
     "    double f1 = 0.0, f2 = 0.0;\n"
     "    fra_excitation_band(cfg, 48000.0, &f1, &f2);\n"
     "    check(\"no margins: the band played starts at the start (Hz)\", f1, 100.0, 0.0);\n"
     "    check(\"no margins: and ends at the stop (Hz)\", f2, 10000.0, 0.0);\n"
     "    cfg.excite_below_oct = 1.0;\n"
     "    cfg.excite_above_oct = 0.5;\n"
     "    fra_excitation_band(cfg, 48000.0, &f1, &f2);\n"
     "    check(\"1 octave below 100 Hz (Hz)\", f1, 50.0, 1e-12);\n"
     "    check(\"half an octave above 10 kHz: 10 kHz sqrt 2 (Hz)\", f2, 10000.0 * std::sqrt(2.0), 1e-9);\n"
     "    cfg.excite_above_oct = 2.0;\n"
     "    fra_excitation_band(cfg, 48000.0, &f1, &f2);\n"
     "    check(\"2 octaves above 10 kHz at 48 kHz: at most 0.45 fs (Hz)\", f2, 21600.0, 0.0);\n"
     "    cfg.high_hz = 23000.0;\n"
     "    fra_excitation_band(cfg, 48000.0, &f1, &f2);\n"
     "    check(\"a stop of 23 kHz, above 0.45 fs: the band played ends at the stop (Hz)\", f2, 23000.0, 0.0);\n"
     "    cfg.high_hz = 10000.0;\n"
     "    cfg.excitation = 6;\n"
     "    fra_excitation_band(cfg, 48000.0, &f1, &f2);\n"
     "    check(\"external trigger: margins ignored, the start (Hz)\", f1, 100.0, 0.0);\n"
     "    check(\"external trigger: margins ignored, the stop (Hz)\", f2, 10000.0, 0.0);\n"
     "\n"
     "    // A synchronised sweep of 50 Hz to 14.1 kHz in 1 s, the band of 100 Hz to 10 kHz with these margins.\n"
     "    const double lo = 50.0, hi = 10000.0 * std::sqrt(2.0);\n"
     "    double L = 0.0;\n"
     "    const uint64_t frames = gen_sweep_frames(SWEEP_SYNCHRONIZED, lo, hi, kFs, kFs, &L);\n"
     "    Generator g;\n"
     "    gen_init(&g, 1, kFs);\n"
     "    gen_add_sweep(&g, 1, SWEEP_SYNCHRONIZED, lo, hi, kFs, 0.5, 960, 0, 0);\n"
     "    const uint32_t n = static_cast<uint32_t>(frames) + 4800;\n"
     "    std::vector<float> x = render(&g, n);\n"
     "    gen_free(&g);\n"
     "    std::vector<float> y(n, 0.0f);\n"
     "    for (uint32_t i = 137; i < n; ++i) y[i] = 0.5f * x[i - 137];\n"
     "    uint32_t nfft = 1;\n"
     "    while (nfft < 2 * n) nfft <<= 1;\n"
     "    std::vector<double> b(nfft), self(nfft), h(nfft);\n"
     "    const bool ran = fra_sweep_unity(x.data(), n, kFs, lo, hi, nfft, b.data()) &&\n"
     "                     fra_sweep_deconvolve(x.data(), x.data(), n, kFs, lo, hi, nfft, self.data()) &&\n"
     "                     fra_sweep_deconvolve(x.data(), y.data(), n, kFs, lo, hi, nfft, h.data());\n"
     "    check(\"sweep: the unity path's impulse and both divisions ran (1 = yes)\", ran ? 1.0 : 0.0, 1.0, 0.0);\n"
     "    double bmax = 0.0, d_self = 0.0, d_device = 0.0, d_even = 0.0;\n"
     "    uint32_t at = 0;\n"
     "    for (uint32_t j = 0; j < nfft; ++j) {\n"
     "        if (std::fabs(b[j]) > bmax) bmax = std::fabs(b[j]), at = j;\n"
     "        d_self = std::max(d_self, std::fabs(b[j] - self[j]));\n"
     "        d_device = std::max(d_device, std::fabs(h[(j + 137) % nfft] - 0.5 * b[j]));\n"
     "        d_even = std::max(d_even, std::fabs(b[j] - b[(nfft - j) % nfft]));\n"
     "    }\n"
     "    check(\"sweep: largest |b - the division of x by x| / max|b|\", d_self / bmax, 0.0, 1e-12);\n"
     "    check(\"sweep: largest |h(lag + 137) - 0.5 b(lag)| / max|b| for y = 0.5 x[n - 137]\", d_device / bmax, 0.0, 1e-9);\n"
     "    check(\"sweep: b even, largest |b(lag) - b(-lag)| / max|b|\", d_even / bmax, 0.0, 1e-12);\n"
     "    check(\"sweep: b largest at lag 0 (frames)\", static_cast<double>(at), 0.0, 0.0);\n"
     "\n"
     "    // One period of 8192 frames of deterministic noise, as fra_periodic_deconvolve takes it.\n"
     "    const uint32_t N = 8192;\n"
     "    std::vector<double> xp(N), bp(N), sp(N);\n"
     "    uint64_t s = 0x9E3779B97F4A7C15ull;\n"
     "    for (uint32_t i = 0; i < N; ++i) {\n"
     "        s ^= s >> 12;\n"
     "        s ^= s << 25;\n"
     "        s ^= s >> 27;\n"
     "        xp[i] = (static_cast<double>((s * 2685821657736338717ull) >> 11) / 9007199254740992.0 - 0.5) * 0.4;\n"
     "    }\n"
     "    const bool ran_p = fra_periodic_unity(xp.data(), N, kFs, lo, hi, bp.data()) &&\n"
     "                       fra_periodic_deconvolve(xp.data(), xp.data(), N, kFs, lo, hi, sp.data());\n"
     "    check(\"period: the unity path's impulse and the division ran (1 = yes)\", ran_p ? 1.0 : 0.0, 1.0, 0.0);\n"
     "    double pmax = 0.0, dp = 0.0;\n"
     "    for (uint32_t j = 0; j < N; ++j) {\n"
     "        pmax = std::max(pmax, std::fabs(bp[j]));\n"
     "        dp = std::max(dp, std::fabs(bp[j] - sp[j]));\n"
     "    }\n"
     "    check(\"period: largest |b - the division of x by x| / max|b|\", dp / pmax, 0.0, 1e-12);\n"
     "}\n"
     "\n"
     "static void check_fra_alignment() {\n"),
    # the two-input external trigger publishes its unity channel
    ("    check(\"  the pulse at the trigger, 0.1 s from the first frame (value)\",\n"
     "          number > 0 && hdr.first_index + 4800 == pulse_at ? vals[4800] : -1.0, 0.5, 0.0);\n"
     "    ::operator delete(res, std::align_val_t(4096));\n"
     "}\n",
     "    check(\"  the pulse at the trigger, 0.1 s from the first frame (value)\",\n"
     "          number > 0 && hdr.first_index + 4800 == pulse_at ? vals[4800] : -1.0, 0.5, 0.0);\n"
     "    // one input divides nothing: no unity channel (fra_impulse_review.md, finding 1)\n"
     "    check(\"  one input: no unity channel (1 = flag clear)\", number > 0 && !(hdr.flags & RESF_UNITY) ? 1.0 : 0.0,\n"
     "          1.0, 0.0);\n"
     "\n"
     "    // The same pulse on both inputs with input 1 the reference, the margins asked for and ignored: the division of\n"
     "    // the pulse by itself, whose unity channel must equal the impulse, flagged, and the band played the start to\n"
     "    // the stop.\n"
     "    ext.reference = 1;\n"
     "    ext.excite_below_oct = 1.0;\n"
     "    ext.excite_above_oct = 1.0;\n"
     "    why = fra_start_external(run, ext, loop.in.v);\n"
     "    check(\"external trigger, two inputs: started (1 = no refusal)\", why == nullptr ? 1.0 : 0.0, 1.0, 0.0);\n"
     "    for (int p = 0; p < 140; ++p) {\n"
     "        std::fill(packet.begin(), packet.end(), 0.0f);\n"
     "        if (p == 100) {\n"
     "            packet[2 * 10] = 0.5f;\n"
     "            packet[2 * 10 + 1] = 0.5f;\n"
     "        }\n"
     "        ring_write(&loop.in.v.ring, packet.data(), 240);\n"
     "        std::this_thread::sleep_for(std::chrono::milliseconds(1));\n"
     "    }\n"
     "    for (int k = 0; k < 500 && fra_active(run); ++k) std::this_thread::sleep_for(std::chrono::milliseconds(10));\n"
     "    fra_poll(run, loop.q, res);\n"
     "    check(\"external trigger, two inputs: complete (1 = yes)\", run.state.load() == FRA_COMPLETE ? 1.0 : 0.0, 1.0, 0.0);\n"
     "    std::vector<float> vals3(3 * kImpulseMaxFrames);\n"
     "    const uint64_t number2 = results_read(res, kImpulseSlot, &hdr, vals3.data(), vals3.size());\n"
     "    std::memcpy(&info, reinterpret_cast<const uint8_t*>(&hdr) + 152, sizeof(info));\n"
     "    const bool flagged = number2 > number && (hdr.flags & RESF_UNITY) != 0;\n"
     "    check(\"  the unity channel flagged (1 = RESF_UNITY)\", flagged ? 1.0 : 0.0, 1.0, 0.0);\n"
     "    double worst = flagged ? 0.0 : 1.0, top = 0.0;\n"
     "    for (uint32_t j = 0; flagged && j < hdr.points; ++j) {\n"
     "        const float u = vals3[static_cast<size_t>(hdr.channels - 1) * hdr.points + j];\n"
     "        worst = std::max(worst, std::fabs(static_cast<double>(u) - vals3[j]));\n"
     "        top = std::max(top, std::fabs(static_cast<double>(vals3[j])));\n"
     "    }\n"
     "    check(\"  the unity channel equals the impulse for y = x (largest |difference| / max|impulse|)\",\n"
     "          top > 0.0 ? worst / top : 1.0, 0.0, 0.0);\n"
     "    check(\"  the band played starts at the start, margins ignored (Hz)\", info.excite_low_hz, 100.0, 0.0);\n"
     "    check(\"  and ends at the stop (Hz)\", info.excite_high_hz, 10000.0, 0.0);\n"
     "    ::operator delete(res, std::align_val_t(4096));\n"
     "}\n"),
    ("    check_external_after_align();\n",
     "    check_external_after_align();\n"
     "    check_excitation_band_and_unity();\n"),
])
for path, data in staged.items():
    path.write_bytes(data)
print(len(staged), "files written")
