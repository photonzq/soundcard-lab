"""Interfaces 16.7 in the engine executable and the snapshot: command 50's args[5] (the bank's means K, kept across a
reopen of the input), command 56's figures for the one-period mean, and the snapshot's noise bandwidths
(engine/apps/engine_main.cpp, engine/src/live.cpp). Run once on the state before the change; it stops at the first
anchor that is not found exactly once.

    python lockin_means_engine_main.py <repository root>
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) / "engine"


def patch(rel, pairs):
    p = ROOT / rel
    s = p.read_text(encoding="utf-8").replace("\r\n", "\n")
    for a, b in pairs:
        assert s.count(a) == 1, (rel, a[:70], s.count(a))
        s = s.replace(a, b)
    p.write_text(s, encoding="utf-8", newline="\n")


patch("apps/engine_main.cpp", [
    ('''    LockinKeep lockin_keep[kMaxDemods] = {};
''', '''    LockinKeep lockin_keep[kMaxDemods] = {};
    uint32_t lockin_means_keep = 2;  // the bank's means before each output (command 50's args[5]), kept across a reopen
'''),
    ('''            lockin_set_rate(live_lockin(&live), 100.0);
            lockin_stream_rate = 0;''', '''            lockin_set_rate(live_lockin(&live), 100.0);
            lockin_set_means(live_lockin(&live), lockin_means_keep);
            lockin_stream_rate = 0;'''),
    ('''                if (r->args[3] > 0.0) lockin_set_rate(live_lockin(&live), r->args[3]);
                double enbw = 0.0, settle = 0.0;''', '''                // args[5]: the bank's means before each output, 1 or 2 (0 keeps them); a change starts every filter again
                const double means = r->args[5];
                if (means != 0.0 && means != 1.0 && means != 2.0) {
                    DETAIL("requested: %g means before each output; 1 or 2, or 0 to keep %u", means,
                           live_lockin(&live)->K);
                    fail(r, &status, 3, "means must be 1 or 2");
                    break;
                }
                if (means != 0.0) {
                    lockin_set_means(live_lockin(&live), static_cast<uint32_t>(means));
                    lockin_means_keep = static_cast<uint32_t>(means);
                }
                if (r->args[3] > 0.0) lockin_set_rate(live_lockin(&live), r->args[3]);
                double enbw = 0.0, settle = 0.0;'''),
    ('''                    lockin_filter_figures(c.poles, c.tau, 0.0, &r->results[0], &r->results[1]);
                    reply(r, 0, "fast demodulator set");''', '''                    // the figures of the filter as set: poles 2, the one-period mean at the reference's frequency now
                    uint64_t L = 1;
                    if (c.poles == 2) {
                        double fd = 0.0;
                        if (c.ref == FAST_OSCILLATOR) {
                            fd = c.freq * c.harmonic;
                        } else {
                            uint64_t g0 = 0, p0 = 0, st = 0;
                            if (queue != nullptr && gen_commands_tone_reference(queue, c.tone, &g0, &p0, &st))
                                fd = static_cast<double>(st) / 18446744073709551616.0 * c.harmonic * g_fast->fs;
                        }
                        L = fast_mean_length(g_fast->fs, fd);
                    }
                    fast_figures(g_fast->fs, c.poles, c.tau, L, &r->results[0], &r->results[1]);
                    reply(r, 0, "fast demodulator set");'''),
])

patch("src/live.cpp", [
    ('''        double mx, my, sx, sy, enbw, settle;
        lockin_stats(k, j, &mx, &my, &sx, &sy);
        lockin_filter_figures(d->cfg.poles, d->cfg.tau, static_cast<double>(d->L) / k->fs, &enbw, &settle);''',
     '''        double mx, my, sx, sy;
        lockin_stats(k, j, &mx, &my, &sx, &sy);
        const double enbw = d->enbw;  // the filter's with the bank's means (interfaces.md, Section 16.7)'''),
    ('''        double enbw = 0.0;
        lockin_filter_figures(c.poles, c.tau, 0.0, &enbw, nullptr);''', '''        double enbw = 0.0;  // poles 2: the one-period mean as long as it is now, and one section
        fast_figures(L->fast->fs, c.poles, c.tau, o.L, &enbw, nullptr);'''),
])
print("done")
