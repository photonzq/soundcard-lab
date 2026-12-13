"""The input filter's raw taps in its engine checks (plan Section 63): filter_feed_tool takes a line
"taps <n> t0 ... t(n-1)" that the next apply uses in place of a Gaussian, and input_filter_check.py runs six taps that
are not symmetric and sum to 0 (a high-pass FIR, which the old rule of a sum of 1 refused) against a direct
convolution with the first frame held before the start. Run once from the repository's root."""
from pathlib import Path


def edit(rel, pairs):
    p = Path(rel)
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for a, b in pairs:
        assert s.count(a) == 1, (rel, s.count(a), a[:60])
        s = s.replace(a, b)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", rel)


edit("engine/diagnostics/filter_feed_tool.cpp", [
    ("""//   packet <frames> <device_position> <flags>""",
     """//   taps <n> t0 ... t(n-1)  raw FIR taps that the next apply uses (its gaussian_sigma then 0; plan Section 63)
//   packet <frames> <device_position> <flags>"""),
    ("""    while (std::fscanf(script, "%31s", word) == 1) {
        if (std::strcmp(word, "apply") == 0) {""",
     """    std::vector<double> raw_taps;  // the next apply's raw taps (plan Section 63)
    while (std::fscanf(script, "%31s", word) == 1) {
        if (std::strcmp(word, "taps") == 0) {
            unsigned n = 0;
            if (std::fscanf(script, "%u", &n) != 1 || n > kFilterMaxTaps) return 3;
            raw_taps.assign(n, 0.0);
            for (unsigned k = 0; k < n; ++k)
                if (std::fscanf(script, "%lf", &raw_taps[k]) != 1) return 3;
        } else if (std::strcmp(word, "apply") == 0) {"""),
    ("""            if (sigma > 0.0) {
                chc.fir_sigma = sigma;
                chc.n_taps = filter_gaussian_taps(sigma, chc.taps);
            }""",
     """            if (sigma > 0.0) {
                chc.fir_sigma = sigma;
                chc.n_taps = filter_gaussian_taps(sigma, chc.taps);
            } else if (!raw_taps.empty()) {  // raw taps, as code 98 stages them
                chc.n_taps = static_cast<uint32_t>(raw_taps.size());
                std::memcpy(chc.taps, raw_taps.data(), sizeof(double) * raw_taps.size());
                raw_taps.clear();
            }"""),
])

edit("engine/diagnostics/input_filter_check.py", [
    ("""  7. The gateway's design (frontend/scm_client/input_filter.py) of a fourth-order Butterworth high-pass at 20 Hz""",
     """  8. Raw taps (plan Section 63): six taps that are not symmetric and sum to 0, a high-pass FIR, against a direct
     convolution with the first frame held before the start.
  7. The gateway's design (frontend/scm_client/input_filter.py) of a fourth-order Butterworth high-pass at 20 Hz"""),
    ("""    print(f"{sum(RESULTS)} of {len(RESULTS)} checks pass")""",
     """    # ---- case E: raw taps, not symmetric, summing to 0 (plan Section 63) ----
    fs, C, K, P = 96000.0, 1, 480, 480
    raw = np.array([0.5, -0.3, -0.25, 0.1, -0.08, 0.03])
    lines = [f"stream {C} {fs} {K} {1 << 16} 4096", f"taps {len(raw)} " + " ".join(repr(float(v)) for v in raw),
             "apply 1 0 0 0 0"]
    lines += [f"packet {P} {k * P} 0" for k in range(20)]
    y, recs, info = run(lines, xc)
    xpad = np.concatenate([np.full(len(raw) - 1, xc[0, 0], dtype=float), xc[:, 0].astype(float)])
    ref = np.convolve(xpad, raw, mode="valid")
    check("raw taps (sum 0, not symmetric): settle frames, the taps' count", info["settle_frames"], len(raw), 0)
    check("raw taps (sum 0, not symmetric): largest error against the convolution", float(np.max(np.abs(y - ref))),
          0.0, 2e-7)
    print(f"{sum(RESULTS)} of {len(RESULTS)} checks pass")"""),
])
