"""Auto phase from the mean of the newest 10 time constants of settled outputs, waiting for them when fewer are in hand
(the user's choices): engine/src/lockin.h, lockin.cpp and the command's handler in engine/apps/engine_main.cpp. Run from
the repository's root; each passage must be found exactly once."""
from pathlib import Path


def edit(path, pairs):
    p = Path(path)
    t = p.read_text(encoding="utf-8")
    for old, new in pairs:
        assert t.count(old) == 1, (path, old[:90])
        t = t.replace(old, new)
    p.write_text(t, encoding="utf-8")


edit("engine/src/lockin.h", [
    ("struct Demodulator {\n",
     """// Auto phase (lockin_autophase): the mean phase of the newest kAutophaseTaus time constants of settled outputs (as
// many lengths of a synchronous mean), the user's choice, summed in kAutophaseBlocks blocks and one filling.
constexpr double kAutophaseTaus = 10.0;
constexpr uint32_t kAutophaseBlocks = 40;
enum LockinAutophase : uint32_t { LOCKIN_AP_NONE = 0, LOCKIN_AP_APPLIED = 1, LOCKIN_AP_WAITING = 2 };

struct Demodulator {
"""),
    ("""    double* hist;             // stats_window of outputs (re, im)
    uint32_t nw, hpos, hcount;
};""",
     """    double* hist;             // stats_window of outputs (re, im)
    uint32_t nw, hpos, hcount;
    // Auto phase: the settled outputs' X and Y, each weighted by the D frames it stands for, summed in blocks of
    // ap_block frames, a ring of kAutophaseBlocks + 1 whose newest (ap_head) fills; ap_need frames are averaged
    double ap_r[kAutophaseBlocks + 1], ap_i[kAutophaseBlocks + 1], ap_n[kAutophaseBlocks + 1];
    uint32_t ap_head, ap_used;
    double ap_block, ap_need;
    uint32_t ap_state;        // LockinAutophase
};"""),
    ("""// Set demodulator j's phase offset so that the mean phase over its statistics window becomes 0; returns the new offset.
double lockin_autophase(LockinBank* k, uint32_t j);""",
     """// Auto phase (command 52; interfaces.md, Section 16.4): set demodulator j's phase offset so that its mean phase over the
// newest kAutophaseTaus time constants of settled outputs (as many lengths of a synchronous mean; a ratio waits for its
// divisor to settle too) becomes 0. The filter's states, the means, the statistics' history and these sums turn with
// it, so that the output does not settle again. With that much in hand it applies at once and returns
// LOCKIN_AP_APPLIED; otherwise it waits (LOCKIN_AP_WAITING), and lockin_feed applies it as soon as the newest settled
// outputs cover the time (at the end of the packet that completes them). A Set, Off or Restart of j, a restart of every filter and a change of the means cancel a wait
// (LOCKIN_AP_NONE); a retune starts the sums again and the wait goes on. LOCKIN_AP_NONE for a demodulator that is off.
LockinAutophase lockin_autophase(LockinBank* k, uint32_t j);
// Auto phase's state for demodulator j: waiting, applied (since the last request, until a Set, Off or Restart), or none;
// *offset the phase offset in force (rad, -pi to pi after an Auto phase), *left_s while it waits the time still needed
// (s: the settling still to come and the settled outputs still missing; 0 otherwise). Either pointer may be null.
LockinAutophase lockin_autophase_state(const LockinBank* k, uint32_t j, double* offset, double* left_s);"""),
])

edit("engine/src/lockin.cpp", [
    ("#include <cmath>\n#include <cstdlib>\n", "#include <algorithm>\n#include <cmath>\n#include <cstdlib>\n"),
    ("""static void clear_means(Demodulator* d) {
    d->ms_r = d->ms_i = d->mp_r = d->mp_i = d->mq_r = d->mq_i = 0.0;
}
""",
     """static void clear_means(Demodulator* d) {
    d->ms_r = d->ms_i = d->mp_r = d->mp_i = d->mq_r = d->mq_i = 0.0;
}

// Auto phase's sums emptied (its state stays).
static void ap_clear(Demodulator* d) {
    std::memset(d->ap_r, 0, sizeof(d->ap_r));
    std::memset(d->ap_i, 0, sizeof(d->ap_i));
    std::memset(d->ap_n, 0, sizeof(d->ap_n));
    d->ap_head = d->ap_used = 0;
}

// Auto phase's length: kAutophaseTaus time constants, or as many lengths of the synchronous mean, in frames; the sums
// emptied.
static void ap_setup(const LockinBank* k, Demodulator* d) {
    const double unit = d->cfg.poles > 0 ? d->cfg.tau * k->fs : static_cast<double>(d->L);
    d->ap_need = kAutophaseTaus * unit;
    d->ap_block = d->ap_need / kAutophaseBlocks;
    ap_clear(d);
}
"""),
    ("""    d->overload = false;
    d->overload_last = 0;
    nco_rotator_reset(&d->nco);
}""",
     """    d->overload = false;
    d->overload_last = 0;
    nco_rotator_reset(&d->nco);
    ap_clear(d);  // a wait for Auto phase is cancelled: its outputs belonged to the filter that started again
    d->ap_state = LOCKIN_AP_NONE;
}"""),
    ("""    choose_D(k);  // also the figures of every demodulator, this one's with the bank's means
    reset_demod(d, k->next_index);
    if (enbw) *enbw = d->enbw;""",
     """    choose_D(k);  // also the figures of every demodulator, this one's with the bank's means
    reset_demod(d, k->next_index);
    ap_setup(k, d);
    if (enbw) *enbw = d->enbw;"""),
    ("""        choose_D(k);
        reset_demod(d, index);
        if (restarted) *restarted = true;
    } else {
        d->reset_index = index;  // the settled flag waits a settling time from here; nothing else starts again
    }""",
     """        choose_D(k);
        const uint32_t ap = d->ap_state;  // a wait for Auto phase goes on, from sums started again at the new length
        reset_demod(d, index);
        ap_setup(k, d);
        d->ap_state = ap;
        if (restarted) *restarted = true;
    } else {
        d->reset_index = index;  // the settled flag waits a settling time from here; nothing else starts again
        ap_clear(d);  // but Auto phase's sums hold the old frequency's outputs: they start again (a wait goes on)
    }"""),
    ("""uint32_t lockin_feed(LockinBank* k, const float* frames, uint64_t first, uint64_t n, LockinOutput* out, uint32_t max_out) {""",
     """// Whether the output at capture index idx counts as settled, as lockin_settled tells for the latest: the filter's
// settling time since it started, and K + 1 blocks of the means since the last change of D.
static bool settled_at(const LockinBank* k, const Demodulator* d, uint64_t idx) {
    const uint64_t next = idx + 1;
    return d->enabled && next >= d->reset_index && static_cast<double>(next - d->reset_index) >= d->settle_frames &&
           next >= d->means_index && next - d->means_index >= static_cast<uint64_t>(k->K + 1) * k->D;
}

// Auto phase's sums of the newest blocks, newest first, until they cover ap_need frames or run out; returns the frames
// they cover.
static double ap_sum(const Demodulator* d, double* re, double* im) {
    double sr = 0.0, si = 0.0, n = 0.0;
    for (uint32_t q = 0; q < d->ap_used && n < d->ap_need; ++q) {
        const uint32_t b = (d->ap_head + kAutophaseBlocks + 1 - q) % (kAutophaseBlocks + 1);
        sr += d->ap_r[b];
        si += d->ap_i[b];
        n += d->ap_n[b];
    }
    *re = sr;
    *im = si;
    return n;
}

static bool ap_covered(const Demodulator* d) {
    double re, im;
    return d->ap_need > 0.0 && ap_sum(d, &re, &im) >= d->ap_need - 0.5;
}

// One settled output into the newest block, weighted by the w frames it stands for; a full block makes way for a new
// one, which takes the place of the oldest.
static void ap_add(Demodulator* d, double x, double y, double w) {
    if (d->ap_used == 0) {
        d->ap_head = 0;
        d->ap_used = 1;
    } else if (d->ap_n[d->ap_head] >= d->ap_block) {
        d->ap_head = (d->ap_head + 1) % (kAutophaseBlocks + 1);
        d->ap_r[d->ap_head] = d->ap_i[d->ap_head] = d->ap_n[d->ap_head] = 0.0;
        if (d->ap_used < kAutophaseBlocks + 1) ++d->ap_used;
    }
    d->ap_r[d->ap_head] += w * x;
    d->ap_i[d->ap_head] += w * y;
    d->ap_n[d->ap_head] += w;
}

// Turn the demodulator's phase offset by `extra` (rad) and everything that holds its output with it: the filter's
// states, the synchronous mean, the means before each output, the latest output, the statistics' history and Auto
// phase's sums, so that the output goes on in the new phase without settling again.
static void turn_demod(Demodulator* d, double extra) {
    d->cfg.phase_offset = std::remainder(d->cfg.phase_offset + extra, 2.0 * kPi);
    d->offset_phase = (d->cfg.ref == REF_PLL ? 0 : kQuarter) - phase_of_rad(d->cfg.phase_offset);
    const double c = std::cos(extra), s = std::sin(extra);
    auto rotate = [&](double* re, double* im) {
        const double r = *re, i = *im;
        *re = r * c + i * s;
        *im = i * c - r * s;
    };
    for (uint32_t q = 0; q < 4; ++q) rotate(&d->zr[q], &d->zi[q]);
    if (d->sbuf)
        for (uint64_t q = 0; q < d->L; ++q) rotate(&d->sbuf[2 * q], &d->sbuf[2 * q + 1]);
    rotate(&d->sr, &d->si);
    rotate(&d->ms_r, &d->ms_i);  // the sums of the means
    rotate(&d->mp_r, &d->mp_i);
    rotate(&d->mq_r, &d->mq_i);
    rotate(&d->X, &d->Y);
    for (uint32_t q = 0; q < d->hcount; ++q) rotate(&d->hist[2 * q], &d->hist[2 * q + 1]);
    for (uint32_t q = 0; q < kAutophaseBlocks + 1; ++q) rotate(&d->ap_r[q], &d->ap_i[q]);
}

// Auto phase applied: the mean phase of the newest ap_need frames of settled outputs becomes 0.
static void ap_apply(Demodulator* d) {
    double re, im;
    ap_sum(d, &re, &im);
    turn_demod(d, std::atan2(im, re));
    d->ap_state = LOCKIN_AP_APPLIED;
}

uint32_t lockin_feed(LockinBank* k, const float* frames, uint64_t first, uint64_t n, LockinOutput* out, uint32_t max_out) {"""),
    ("""            if (d->hist && whole[j]) {  // an output without a value stays out of the statistics
                d->hist[2 * d->hpos] = X[j];
                d->hist[2 * d->hpos + 1] = Y[j];
                d->hpos = (d->hpos + 1) % d->nw;
                if (d->hcount < d->nw) ++d->hcount;
            }
        }""",
     """            if (d->hist && whole[j]) {  // an output without a value stays out of the statistics
                d->hist[2 * d->hpos] = X[j];
                d->hist[2 * d->hpos + 1] = Y[j];
                d->hpos = (d->hpos + 1) % d->nw;
                if (d->hcount < d->nw) ++d->hcount;
            }
            // Auto phase's sums: the settled outputs with a value (a ratio's divisor settled too), each standing for
            // the D frames since the last
            if (whole[j] && settled_at(k, d, idx) &&
                (d->cfg.ratio_to < 0 || settled_at(k, &k->d[d->cfg.ratio_to], idx)))
                ap_add(d, X[j], Y[j], static_cast<double>(k->D));
        }"""),
    ("""            for (uint32_t j = 0; j < kMaxDemods; ++j) {
                o->xy[2 * j] = whole[j] ? static_cast<float>(X[j]) : none;
                o->xy[2 * j + 1] = whole[j] ? static_cast<float>(Y[j]) : none;
            }
        }
    }
    return count;
}""",
     """            for (uint32_t j = 0; j < kMaxDemods; ++j) {
                o->xy[2 * j] = whole[j] ? static_cast<float>(X[j]) : none;
                o->xy[2 * j + 1] = whole[j] ? static_cast<float>(Y[j]) : none;
            }
        }
    }
    // A waiting Auto phase whose sums now cover its time applies here, between packets: the reference's phase is
    // taken once for a packet as it starts, so a new offset within one would leave the rest of that packet demodulated
    // at the old phase while the filter's states had turned.
    for (uint32_t j = 0; j < kMaxDemods; ++j) {
        Demodulator* d = &k->d[j];
        if (d->enabled && d->ap_state == LOCKIN_AP_WAITING && ap_covered(d)) ap_apply(d);
    }
    return count;
}"""),
    ("""double lockin_autophase(LockinBank* k, uint32_t j) {
    Demodulator* d = &k->d[j];
    if (!d->enabled) return 0.0;
    double mx, my;
    lockin_stats(k, j, &mx, &my, nullptr, nullptr);
    const double extra = std::atan2(my, mx);  // rotate so that the mean phase becomes 0
    d->cfg.phase_offset += extra;
    d->offset_phase = (d->cfg.ref == REF_PLL ? 0 : kQuarter) - phase_of_rad(d->cfg.phase_offset);
    // Rotate the filter states and the history, so the output does not have to settle again.
    const double c = std::cos(extra), s = std::sin(extra);
    for (uint32_t q = 0; q < 4; ++q) {
        const double r = d->zr[q], i = d->zi[q];
        d->zr[q] = r * c + i * s;
        d->zi[q] = i * c - r * s;
    }
    if (d->sbuf)
        for (uint64_t q = 0; q < d->L; ++q) {
            const double r = d->sbuf[2 * q], i = d->sbuf[2 * q + 1];
            d->sbuf[2 * q] = r * c + i * s;
            d->sbuf[2 * q + 1] = i * c - r * s;
        }
    {
        const double r = d->sr, i = d->si;
        d->sr = r * c + i * s;
        d->si = i * c - r * s;
    }
    auto rotate = [&](double* re, double* im) {
        const double r = *re, i = *im;
        *re = r * c + i * s;
        *im = i * c - r * s;
    };
    rotate(&d->ms_r, &d->ms_i);  // the sums of the means
    rotate(&d->mp_r, &d->mp_i);
    rotate(&d->mq_r, &d->mq_i);
    for (uint32_t q = 0; q < d->hcount; ++q) {
        const double r = d->hist[2 * q], i = d->hist[2 * q + 1];
        d->hist[2 * q] = r * c + i * s;
        d->hist[2 * q + 1] = i * c - r * s;
    }
    return d->cfg.phase_offset;
}""",
     """LockinAutophase lockin_autophase(LockinBank* k, uint32_t j) {
    if (j >= kMaxDemods || !k->d[j].enabled) return LOCKIN_AP_NONE;
    Demodulator* d = &k->d[j];
    d->ap_state = LOCKIN_AP_WAITING;
    if (ap_covered(d)) ap_apply(d);  // enough in hand: at once; otherwise lockin_feed applies it
    return static_cast<LockinAutophase>(d->ap_state);
}

LockinAutophase lockin_autophase_state(const LockinBank* k, uint32_t j, double* offset, double* left_s) {
    if (offset) *offset = 0.0;
    if (left_s) *left_s = 0.0;
    if (j >= kMaxDemods || !k->d[j].enabled) return LOCKIN_AP_NONE;
    const Demodulator* d = &k->d[j];
    if (offset) *offset = d->cfg.phase_offset;
    if (d->ap_state == LOCKIN_AP_WAITING && left_s) {
        // the settling still to come (of the divisor too, for a ratio), then the settled outputs still missing
        auto settling = [k](const Demodulator* q) {
            const double since =
                k->next_index >= q->reset_index ? static_cast<double>(k->next_index - q->reset_index) : 0.0;
            return std::max(0.0, q->settle_frames - since);
        };
        double wait = settling(d);
        if (d->cfg.ratio_to >= 0) wait = std::max(wait, settling(&k->d[d->cfg.ratio_to]));
        double re, im;
        const double have = ap_sum(d, &re, &im);
        *left_s = (wait + std::max(0.0, d->ap_need - have)) / k->fs;
    }
    return static_cast<LockinAutophase>(d->ap_state);
}"""),
])

edit("engine/apps/engine_main.cpp", [
    ("""                } else {
                    r->results[0] = lockin_autophase(k, static_cast<uint32_t>(j));
                    lockin_keep[j].c.phase_offset = r->results[0];
                    reply(r, 0, "phase offset set");
                }""",
     """                } else {
                    // Auto phase (interfaces.md, Section 16.4): iargs[0] 0 asks for it, 1 reads how it stands. results:
                    // the phase offset in force (rad), the time a wait still needs (s), the state (LockinAutophase)
                    const uint32_t jj = static_cast<uint32_t>(j);
                    if (r->iargs[0] != 1) lockin_autophase(k, jj);
                    double offset = 0.0, left = 0.0;
                    const LockinAutophase st = lockin_autophase_state(k, jj, &offset, &left);
                    r->results[0] = offset;
                    r->results[1] = left;
                    r->results[2] = static_cast<double>(st);
                    lockin_keep[j].c.phase_offset = offset;  // a stream that starts again sets it with this offset
                    reply(r, 0, st == LOCKIN_AP_APPLIED   ? "phase offset set"
                                : st == LOCKIN_AP_WAITING ? "averaging 10 tau"
                                                          : "no auto phase");
                }"""),
])
print("ok")
