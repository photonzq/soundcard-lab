"""C18 (performance_review.md, "Suggested optimizations"; framework_plan.md, Section 102): the lock-in's statistics kept
in blocks. lockin_stats passed twice over a demodulator's whole statistics history at every snapshot, ten a second, up
to 2^20 pairs of doubles. The history's ring is now cut into blocks of kStatsBlock = 1024 outputs at fixed positions,
each keeping its count, its first output as a shift, its means of X and Y less that shift and their sums of squared
deviations (Welford on the shifted outputs, so that a mean far above the spread costs no accuracy: Chan, Golub and
LeVeque 1983, Section 3), updated as each output is written; the block being written again holds only its new outputs,
and in a full ring the old outputs after hpos in it are summed directly when the statistics are asked for.
lockin_stats merges the blocks by Chan's rule. A turn of the
phase (Auto phase) and a new window rebuild the blocks from the history; every reset empties them. dsp_checks gains
check_lockin_stats_blocks against two passes over the history, and check_lockin_stats_precise against a compensated
(Kahan) two-pass reference for outputs whose mean is about 2 x 10^5 times their spread. Argument: the repository root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for a, b in pairs:
        if s.count(a) != 1:
            sys.exit(f"{rel}: not found once: {a[:80]!r}")
        s = s.replace(a, b)
    p.write_bytes(s.replace("\n", eol).encode("utf-8"))
    print("edited", rel)


edit("engine/src/lockin.h", [
    ("""enum LockinAutophase : uint32_t { LOCKIN_AP_NONE = 0, LOCKIN_AP_APPLIED = 1, LOCKIN_AP_WAITING = 2 };
""",
     """enum LockinAutophase : uint32_t { LOCKIN_AP_NONE = 0, LOCKIN_AP_APPLIED = 1, LOCKIN_AP_WAITING = 2 };

// The statistics' history in blocks of this many outputs at fixed positions of its ring (framework_plan.md, Section
// 102): a snapshot merges at most 1024 blocks and sums at most one block's outputs, where two passes over the whole
// history read up to 2^20 pairs.
constexpr uint32_t kStatsBlock = 1024;
"""),
    ("""    double* hist;             // stats_window of outputs (re, im)
    uint32_t nw, hpos, hcount;
""",
     """    double* hist;             // stats_window of outputs (re, im)
    uint32_t nw, hpos, hcount;
    double* hblk;             // ceil(nw / kStatsBlock) blocks of seven: count, shift X and Y (the block's first
                              // output), the means of X and Y less the shift, and the sums of squared deviations of
                              // X and Y (Welford); the block holding hpos covers its outputs before hpos
"""),
])

HELPERS = """
// ---- the statistics' blocks (framework_plan.md, Section 102) ------------------------------------------------------
// The history's ring is cut into blocks of kStatsBlock outputs at fixed positions. Each block keeps seven doubles: its
// count n, its shift (its first output's X and Y), the means of X and Y less the shift and their sums of squared
// deviations M, kept by Welford's update on the shifted outputs (Eq. 407). Shifting by one of the block's own outputs
// keeps the update's rounding to about n u however far the mean lies above the spread (T. F. Chan, G. H. Golub and
// R. J. LeVeque, The American Statistician 37(3), 242-247, 1983, Section 3, Eq. 3.5; their Table 1 gives N kappa u
// unshifted). The block that holds hpos keeps only its outputs before hpos, those written since it began to be filled
// again; in a full ring its outputs from hpos on, the oldest in the window, are summed directly when the statistics are
// asked for. lockin_stats merges the blocks by Chan's rule (Eq. 408; Eq. 1.5b of that paper): at most
// ceil(nw / kStatsBlock) merges and kStatsBlock outputs (Eq. 409), where two passes over the history read 2 nw outputs.

static uint32_t stats_blocks(uint32_t nw) { return (nw + kStatsBlock - 1) / kStatsBlock; }

static void blk_add(double* b, double x, double y) {  // one output more: Welford on the outputs less the block's first
    if (b[0] == 0.0) {
        b[1] = x;
        b[2] = y;
    }
    b[0] += 1.0;
    const double sx = x - b[1], sy = y - b[2];
    const double dx = sx - b[3], dy = sy - b[4];
    b[3] += dx / b[0];
    b[4] += dy / b[0];
    b[5] += dx * (sx - b[3]);
    b[6] += dy * (sy - b[4]);
}

// Block b into the sums a, both of seven (Chan's rule). a keeps the shift of the first block merged into it, and b's
// mean is taken in that frame, (b's shift - a's shift) + b's shifted mean: two outputs of one window lie close
// together, so their difference is exact or rounds at the spread's scale, never at the mean's, and nothing cancels
// however far the mean lies above the spread.
static void blk_merge(double* a, const double* b) {
    if (b[0] == 0.0) return;
    if (a[0] == 0.0) {
        std::memcpy(a, b, 7 * sizeof(double));
        return;
    }
    const double ox = (b[1] - a[1]) + b[3], oy = (b[2] - a[2]) + b[4];  // b's means in a's frame
    const double n = a[0] + b[0], f = b[0] / n;
    const double dx = ox - a[3], dy = oy - a[4];
    a[3] += dx * f;
    a[4] += dy * f;
    a[5] += b[5] + dx * dx * a[0] * f;
    a[6] += b[6] + dy * dy * a[0] * f;
    a[0] = n;
}

// Every block again from the history (after its outputs were turned, or kept in a new window): the blocks wholly
// written from all their outputs, the one holding hpos from its outputs before hpos.
static void stats_rebuild(Demodulator* d) {
    const uint32_t nb = stats_blocks(d->nw), c = d->hpos / kStatsBlock;
    const bool full = d->hcount == d->nw;
    std::memset(d->hblk, 0, 7 * static_cast<size_t>(nb) * sizeof(double));
    for (uint32_t b = 0; b < nb; ++b) {
        if (!full && b > c) break;  // not written since the statistics started
        const uint32_t start = b * kStatsBlock;
        const uint32_t end = b == c ? d->hpos : std::min(start + kStatsBlock, d->nw);
        for (uint32_t q = start; q < end; ++q) blk_add(d->hblk + 7 * b, d->hist[2 * q], d->hist[2 * q + 1]);
    }
}

// No output held: the history and every block empty.
static void stats_clear(Demodulator* d) {
    d->hpos = d->hcount = 0;
    if (d->hblk) std::memset(d->hblk, 0, 7 * static_cast<size_t>(stats_blocks(d->nw)) * sizeof(double));
}
"""

edit("engine/src/lockin.cpp", [
    ("""static void free_demod(Demodulator* d) {
    std::free(d->sbuf);
    std::free(d->hist);
    d->sbuf = nullptr;
    d->hist = nullptr;
}
""",
     """static void free_demod(Demodulator* d) {
    std::free(d->sbuf);
    std::free(d->hist);
    std::free(d->hblk);
    d->sbuf = nullptr;
    d->hist = nullptr;
    d->hblk = nullptr;
}
""" + HELPERS),
    ("""        if (nw != d->nw || !d->hist) {
            std::free(d->hist);
            d->hist = static_cast<double*>(std::calloc(2 * static_cast<size_t>(nw), sizeof(double)));
            d->nw = nw;
            d->hpos = d->hcount = 0;
        } else if (changed) {
            d->hpos = d->hcount = 0;
        }""",
     """        if (nw != d->nw || !d->hist) {
            std::free(d->hist);
            std::free(d->hblk);
            d->hist = static_cast<double*>(std::calloc(2 * static_cast<size_t>(nw), sizeof(double)));
            d->hblk = static_cast<double*>(std::calloc(7 * static_cast<size_t>(stats_blocks(nw)), sizeof(double)));
            if (!d->hist || !d->hblk) {  // out of memory: no statistics (the push and the snapshot skip them)
                std::free(d->hist);
                std::free(d->hblk);
                d->hist = d->hblk = nullptr;
            }
            d->nw = nw;
            d->hpos = d->hcount = 0;
        } else if (changed) {
            stats_clear(d);
        }"""),
    ("""    d->reset_index = index;
    d->hpos = d->hcount = 0;
    d->overload = false;""",
     """    d->reset_index = index;
    stats_clear(d);
    d->overload = false;"""),
    ("""    for (uint32_t q = 0; q < d->hcount; ++q) rotate(&d->hist[2 * q], &d->hist[2 * q + 1]);
""",
     """    for (uint32_t q = 0; q < d->hcount; ++q) rotate(&d->hist[2 * q], &d->hist[2 * q + 1]);
    if (d->hblk) stats_rebuild(d);  // the blocks of the turned outputs
"""),
    ("""                d->hist[2 * d->hpos] = X[j];
                d->hist[2 * d->hpos + 1] = Y[j];
                d->hpos = (d->hpos + 1) % d->nw;
                if (d->hcount < d->nw) ++d->hcount;
""",
     """                d->hist[2 * d->hpos] = X[j];
                d->hist[2 * d->hpos + 1] = Y[j];
                blk_add(d->hblk + 7 * (d->hpos / kStatsBlock), X[j], Y[j]);
                d->hpos = (d->hpos + 1) % d->nw;
                if (d->hcount < d->nw) ++d->hcount;
                // a block about to be written again starts empty: it then holds only its new outputs, and a snapshot
                // sums the old ones still in the window directly (framework_plan.md, Section 102)
                if (d->hpos % kStatsBlock == 0)
                    std::memset(d->hblk + 7 * (d->hpos / kStatsBlock), 0, 7 * sizeof(double));
"""),
    ("""                double* h = static_cast<double*>(std::calloc(2 * static_cast<size_t>(nw), sizeof(double)));
                if (!h) continue;  // out of memory: the old window stays""",
     """                double* h = static_cast<double*>(std::calloc(2 * static_cast<size_t>(nw), sizeof(double)));
                double* b =
                    static_cast<double*>(std::calloc(7 * static_cast<size_t>(stats_blocks(nw)), sizeof(double)));
                if (!h || !b) {  // out of memory: the old window stays
                    std::free(h);
                    std::free(b);
                    continue;
                }"""),
    ("""                std::free(d->hist);
                d->hist = h;
                d->nw = nw;
                d->hcount = m;
                d->hpos = m % nw;
            }
        }
        if (reset && ((reset_mask >> j) & 1u)) d->hpos = d->hcount = 0;""",
     """                std::free(d->hist);
                std::free(d->hblk);
                d->hist = h;
                d->hblk = b;
                d->nw = nw;
                d->hcount = m;
                d->hpos = m % nw;
                stats_rebuild(d);  // the blocks of the outputs kept
            }
        }
        if (reset && ((reset_mask >> j) & 1u)) stats_clear(d);"""),
    ("""void lockin_stats(const LockinBank* k, uint32_t j, double* mx, double* my, double* sx, double* sy) {
    const Demodulator* d = &k->d[j];
    double ax = 0, ay = 0, bx = 0, by = 0;
    const uint32_t m = d->hcount;
    for (uint32_t q = 0; q < m; ++q) {
        ax += d->hist[2 * q];
        ay += d->hist[2 * q + 1];
    }
    if (m > 0) {
        ax /= m;
        ay /= m;
    }
    for (uint32_t q = 0; q < m; ++q) {
        bx += (d->hist[2 * q] - ax) * (d->hist[2 * q] - ax);
        by += (d->hist[2 * q + 1] - ay) * (d->hist[2 * q + 1] - ay);
    }
    if (mx) *mx = ax;
    if (my) *my = ay;
    if (sx) *sx = m > 1 ? std::sqrt(bx / (m - 1)) : 0.0;
    if (sy) *sy = m > 1 ? std::sqrt(by / (m - 1)) : 0.0;
}""",
     """void lockin_stats(const LockinBank* k, uint32_t j, double* mx, double* my, double* sx, double* sy) {
    const Demodulator* d = &k->d[j];
    // the blocks merged (Chan), and in a full ring the oldest outputs, those from hpos on in its block, summed directly
    // (framework_plan.md, Section 102): the mean and the sample deviation of two passes over the history, to rounding
    double a[7] = {0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0};
    const uint32_t m = d->hcount;
    if (m > 0 && d->hblk != nullptr) {
        const uint32_t nb = stats_blocks(d->nw), c = d->hpos / kStatsBlock;
        const bool full = m == d->nw;
        for (uint32_t b = 0; b < nb && (full || b <= c); ++b) blk_merge(a, d->hblk + 7 * b);
        if (full) {
            double o[7] = {0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0};
            const uint32_t end = std::min((c + 1) * kStatsBlock, d->nw);
            for (uint32_t q = d->hpos; q < end; ++q) blk_add(o, d->hist[2 * q], d->hist[2 * q + 1]);
            blk_merge(a, o);
        }
    }
    if (mx) *mx = a[1] + a[3];
    if (my) *my = a[2] + a[4];
    if (sx) *sx = m > 1 ? std::sqrt(a[5] / (m - 1)) : 0.0;
    if (sy) *sy = m > 1 ? std::sqrt(a[6] / (m - 1)) : 0.0;
}"""),
])

CHECK = r"""
// The statistics kept in blocks (framework_plan.md, Section 102) against two passes over the history, as lockin_stats
// computed them before: a window of 5000 outputs (four blocks of 1024 and one of 904) at one output per frame, filled
// and wrapped two and a half times with a snapshot after every 333 frames, the outputs turned by Auto phase, the
// window shortened to 700 outputs (less than one block) and lengthened to 3000, and the statistics started again. The
// means and the sample deviations agree within 1e-12 of their size; the counts are those the history holds.
static void check_lockin_stats_blocks() {
    std::printf("lock-in: statistics in blocks against two passes over the history\n");
    const double fs = kFs, f = 1000.0, A = 0.2;
    LockinBank k;
    lockin_init(&k, fs, 1);
    DemodConfig c = demod_defaults();
    c.ref = REF_OSCILLATOR;
    c.freq = f;
    c.poles = 1;
    c.tau = 0.001;
    c.stats_window = 5000.0 / fs;
    lockin_set_demod(&k, 0, &c, nullptr, nullptr);
    lockin_set_rate(&k, fs);  // one output a frame
    check("one output a frame (decimation)", k.D, 1, 0);
    check("the window's outputs", k.d[0].nw, 5000, 0);
    uint64_t next = 0, lcg = 12345;
    std::vector<LockinOutput> o(400);
    auto feed = [&](uint64_t n) {
        std::vector<float> x(n);
        for (uint64_t i = 0; i < n; ++i) {
            lcg = lcg * 6364136223846793005ull + 1442695040888963407ull;
            const double noise = static_cast<double>(lcg >> 11) / 4503599627370496.0 - 1.0;
            x[i] = static_cast<float>(A * std::sin(2.0 * kPiD * f * static_cast<double>(next + i) / fs) + 1e-3 * noise);
        }
        for (uint64_t i = 0; i < n; i += 333) {
            const uint64_t m = std::min<uint64_t>(333, n - i);
            lockin_feed(&k, x.data() + i, next + i, m, o.data(), static_cast<uint32_t>(o.size()));
        }
        next += n;
    };
    // the worst relative difference over the snapshots of one phase
    auto worst_after = [&](uint64_t frames, uint64_t step) {
        double worst = 0.0;
        for (uint64_t done = 0; done < frames; done += step) {
            feed(std::min(step, frames - done));
            const Demodulator* d = &k.d[0];
            const uint32_t m = d->hcount;
            double ax = 0, ay = 0, bx = 0, by = 0;
            for (uint32_t q = 0; q < m; ++q) {
                ax += d->hist[2 * q];
                ay += d->hist[2 * q + 1];
            }
            if (m > 0) {
                ax /= m;
                ay /= m;
            }
            for (uint32_t q = 0; q < m; ++q) {
                bx += (d->hist[2 * q] - ax) * (d->hist[2 * q] - ax);
                by += (d->hist[2 * q + 1] - ay) * (d->hist[2 * q + 1] - ay);
            }
            const double rx = m > 1 ? std::sqrt(bx / (m - 1)) : 0.0, ry = m > 1 ? std::sqrt(by / (m - 1)) : 0.0;
            double mx, my, sx, sy;
            lockin_stats(&k, 0, &mx, &my, &sx, &sy);
            const double scale_m = std::max(std::hypot(ax, ay), 1e-30), scale_s = std::max(std::hypot(rx, ry), 1e-30);
            worst = std::max({worst, std::fabs(mx - ax) / scale_m, std::fabs(my - ay) / scale_m,
                              std::fabs(sx - rx) / scale_s, std::fabs(sy - ry) / scale_s});
        }
        return worst;
    };
    check("filled and wrapped: worst relative difference", worst_after(13000, 333), 0.0, 1e-12);
    check("filled and wrapped: outputs held", k.d[0].hcount, 5000, 0);
    check("Auto phase applied (1)", lockin_autophase(&k, 0), LOCKIN_AP_APPLIED, 0);
    check("after Auto phase turned the outputs: worst relative difference", worst_after(3000, 250), 0.0, 1e-12);
    lockin_set_stats(&k, 700.0 / fs, false);
    check("window of 700 outputs, the newest kept", k.d[0].hcount, 700, 0);
    check("window of 700 outputs: worst relative difference", worst_after(2000, 111), 0.0, 1e-12);
    lockin_set_stats(&k, 3000.0 / fs, false);
    check("window of 3000 outputs: worst relative difference", worst_after(7000, 333), 0.0, 1e-12);
    lockin_set_stats(&k, 0.0, true);
    check("started again: no output held", k.d[0].hcount, 0, 0);
    check("started again, refilled: worst relative difference", worst_after(4000, 333), 0.0, 1e-12);
    lockin_free(&k);
}

// The statistics of outputs whose mean lies far above their spread (framework_plan.md, Section 102): a 4-pole
// demodulator of tau 50 ms at one output per frame, a tone of 0.2 with noise of 1e-6: X is about 0.141 and its
// deviation over the window, mostly the end of the filter's settling, about 6e-7, the mean about 2 x 10^5 times the
// deviation. Each block shifts its outputs by its own first one, so the means and the deviations agree with a
// compensated (Kahan) two-pass reference within 1e-10 of the deviation; plain two passes in double (the statistics
// before the blocks) are printed beside them for comparison.
static void check_lockin_stats_precise() {
    std::printf("lock-in: statistics of outputs far above their spread, against a compensated two-pass reference\n");
    const double fs = kFs, f = 1000.0, A = 0.2;
    LockinBank k;
    lockin_init(&k, fs, 1);
    DemodConfig c = demod_defaults();  // 4 poles, tau 50 ms
    c.ref = REF_OSCILLATOR;
    c.freq = f;
    c.stats_window = 5000.0 / fs;
    lockin_set_demod(&k, 0, &c, nullptr, nullptr);
    lockin_set_rate(&k, fs);  // one output a frame
    const uint64_t n = 48000;  // 1 s: settled after 10 tau = 0.5 s, then 0.5 s of outputs, more than the window holds
    std::vector<float> x(n);
    uint64_t lcg = 777;
    for (uint64_t i = 0; i < n; ++i) {
        lcg = lcg * 6364136223846793005ull + 1442695040888963407ull;
        const double noise = static_cast<double>(lcg >> 11) / 4503599627370496.0 - 1.0;
        x[i] = static_cast<float>(A * std::sin(2.0 * kPiD * f * static_cast<double>(i) / fs) + 1e-6 * noise);
    }
    std::vector<LockinOutput> o(512);
    for (uint64_t i = 0; i < n; i += 480)
        lockin_feed(&k, x.data() + i, i, std::min<uint64_t>(480, n - i), o.data(), static_cast<uint32_t>(o.size()));
    const Demodulator* d = &k.d[0];
    const uint32_t m = d->hcount;
    check("the window full (outputs)", m, 5000, 0);
    // compensated sums: Kahan's summation in both passes
    auto ksum = [&](auto term) {
        double s = 0.0, comp = 0.0;
        for (uint32_t q = 0; q < m; ++q) {
            const double yv = term(q) - comp;
            const double t = s + yv;
            comp = (t - s) - yv;
            s = t;
        }
        return s;
    };
    const double rx = ksum([&](uint32_t q) { return d->hist[2 * q]; }) / m;
    const double ry = ksum([&](uint32_t q) { return d->hist[2 * q + 1]; }) / m;
    const double sxr =
        std::sqrt(ksum([&](uint32_t q) { return (d->hist[2 * q] - rx) * (d->hist[2 * q] - rx); }) / (m - 1));
    const double syr =
        std::sqrt(ksum([&](uint32_t q) { return (d->hist[2 * q + 1] - ry) * (d->hist[2 * q + 1] - ry); }) / (m - 1));
    double mx, my, sx, sy;
    lockin_stats(&k, 0, &mx, &my, &sx, &sy);
    // plain two passes in double, as lockin_stats computed them before the blocks
    double px = 0, bx = 0;
    for (uint32_t q = 0; q < m; ++q) px += d->hist[2 * q];
    px /= m;
    for (uint32_t q = 0; q < m; ++q) bx += (d->hist[2 * q] - px) * (d->hist[2 * q] - px);
    const double psx = std::sqrt(bx / (m - 1));
    std::printf("   X: mean %.17g, deviation %.17g (the mean over the deviation %.3g)\n", rx, sxr, rx / sxr);
    std::printf("   deviation of X, relative error: blocks %.3g, plain two passes %.3g\n", std::fabs(sx - sxr) / sxr,
                std::fabs(psx - sxr) / sxr);
    check("mean X against the reference, relative to the deviation", (mx - rx) / sxr, 0.0, 1e-10);
    check("mean Y against the reference, relative to the deviation of X", (my - ry) / sxr, 0.0, 1e-10);
    check("deviation of X against the reference (relative)", (sx - sxr) / sxr, 0.0, 1e-10);
    check("deviation of Y against the reference, relative to its own size", (sy - syr) / std::max(syr, 1e-300), 0.0,
          1e-10);
    lockin_free(&k);
}
"""

edit("engine/diagnostics/dsp_checks.cpp", [
    ("""static void check_lockin_stats() {""", CHECK.lstrip("\n") + """
static void check_lockin_stats() {"""),
    ("""    check_lockin_stats_reset_one();
""", """    check_lockin_stats_reset_one();
    check_lockin_stats_blocks();
    check_lockin_stats_precise();
"""),
])
