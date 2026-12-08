"""dsp_checks.cpp: check_lockin_stats, the statistics window set and the statistics started again (LOCKIN_STATS).
Argument: the file."""
import sys

path = sys.argv[1]
s = open(path, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"

FN = r'''// The statistics window (command 65, LOCKIN_STATS): a window that changes keeps the newest outputs that fit, a reset
// empties the statistics, and neither starts the filters again. A tone of amplitude A1 for 2 s, then A2: an oscillator
// reference at its frequency gives X = A / sqrt 2, Y = 0 once the filter has settled.
static void check_lockin_stats() {
    std::printf("lock-in: statistics window and reset\n");
    const double fs = kFs, f = 1000.0, A1 = 0.2, A2 = 0.05;
    LockinBank k;
    lockin_init(&k, fs, 1);
    DemodConfig c = demod_defaults();  // 4 poles, tau 50 ms, window 1 s
    c.ref = REF_OSCILLATOR;
    c.freq = f;
    lockin_set_demod(&k, 0, &c, nullptr, nullptr);
    lockin_set_rate(&k, 100.0);
    uint64_t next = 0;
    auto feed = [&](double A, double seconds) {  // the tone continues phase-coherently from frame `next`
        const uint64_t n = static_cast<uint64_t>(seconds * fs);
        std::vector<float> x(n);
        for (uint64_t i = 0; i < n; ++i)
            x[i] = static_cast<float>(A * std::sin(2.0 * kPiD * f * static_cast<double>(next + i) / fs));
        std::vector<LockinOutput> o(n / k.D + 16);
        for (uint64_t i = 0; i < n; i += 480)
            lockin_feed(&k, x.data() + i, next + i, std::min<uint64_t>(480, n - i), o.data(), static_cast<uint32_t>(o.size()));
        next += n;
    };
    double mx, my, sx, sy;
    feed(A1, 2.0);
    lockin_stats(&k, 0, &mx, &my, &sx, &sy);
    check("window 1 s at 100 Sa/s: outputs held", k.d[0].hcount, 100, 0);
    check("window 1 s: mean X = A1 / sqrt 2", mx, A1 / std::sqrt(2.0), 1e-6);
    check("window 1 s: standard deviation of X of a steady tone", sx, 0.0, 1e-6);
    lockin_set_stats(&k, 3.0, false);
    lockin_stats(&k, 0, &mx, &my, &sx, &sy);
    check("window widened to 3 s: room for 300 outputs", k.d[0].nw, 300, 0);
    check("window widened: the 100 outputs held are kept", k.d[0].hcount, 100, 0);
    check("window widened: mean X unchanged", mx, A1 / std::sqrt(2.0), 1e-6);
    check("window widened: the demodulator's setting follows (s)", k.d[0].cfg.stats_window, 3.0, 0.0);
    feed(A2, 2.0);
    check("2 s more: the 3 s window is full (outputs)", k.d[0].hcount, 300, 0);
    lockin_set_stats(&k, 0.5, false);
    lockin_stats(&k, 0, &mx, &my, &sx, &sy);
    check("window narrowed to 0.5 s: 50 outputs", k.d[0].hcount, 50, 0);
    check("window narrowed: the newest 50 kept, mean X = A2 / sqrt 2", mx, A2 / std::sqrt(2.0), 1e-6);
    check("window narrowed: mean Y = 0", my, 0.0, 1e-6);
    lockin_set_stats(&k, 0.0, true);
    check("reset: no outputs held", k.d[0].hcount, 0, 0);
    check("reset: the window stays 0.5 s (outputs)", k.d[0].nw, 50, 0);
    check("reset: the filter is not started again (settled)", lockin_settled(&k, 0), 1, 0);
    feed(A2, 0.2);
    lockin_stats(&k, 0, &mx, &my, &sx, &sy);
    check("0.2 s after the reset: 20 outputs", k.d[0].hcount, 20, 0);
    check("after the reset: mean X = A2 / sqrt 2 at once (no settling)", mx, A2 / std::sqrt(2.0), 1e-6);
    lockin_free(&k);
}

static void check_feedback() {'''

old = "static void check_feedback() {"
if s.count(old) != 1:
    raise SystemExit("anchor check_feedback")
s = s.replace(old, FN.replace("\n", nl))
old2 = "    check_lockin();" + nl + "    check_feedback();"
if s.count(old2) != 1:
    raise SystemExit("anchor main")
s = s.replace(old2, "    check_lockin();" + nl + "    check_lockin_stats();" + nl + "    check_feedback();")
open(path, "w", encoding="utf-8", newline="").write(s)
print("patched", path)
