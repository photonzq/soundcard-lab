#include "lockin.h"

#include <cmath>
#include <cstdlib>
#include <cstring>

#include "nco.h"

static const double kPi = 3.14159265358979323846;
static const uint64_t kQuarter = uint64_t{1} << 62;  // a quarter cycle of a 64-bit phase

// Settling of n cascaded first-order sections to 99 % of a step, in time constants (the gamma distribution's quantile).
static const double kSettle99[5] = {0.0, 4.605170186, 6.638352067, 8.405947762, 10.04512069};

void lockin_filter_figures(uint32_t poles, double tau, double sync_seconds, double* enbw, double* settle) {
    if (poles == 0) {  // a mean over T seconds: |H|^2 = sinc^2(f T), integral 1 / (2T); settles in T
        if (enbw) *enbw = 1.0 / (2.0 * sync_seconds);
        if (settle) *settle = sync_seconds;
        return;
    }
    static const double g[5] = {0.0, 0.25, 0.125, 0.09375, 0.078125};  // Gamma(n - 1/2) / (4 sqrt(pi) Gamma(n))
    if (enbw) *enbw = g[poles] / tau;
    if (settle) *settle = kSettle99[poles] * tau;
}

void lockin_init(LockinBank* k, double fs, uint32_t channels) {
    std::memset(k, 0, sizeof(*k));
    k->fs = fs;
    k->channels = channels;
    k->D = 1;
    k->requested_rate = fs;
}

static void free_demod(Demodulator* d) {
    std::free(d->sbuf);
    std::free(d->hist);
    d->sbuf = nullptr;
    d->hist = nullptr;
}

void lockin_free(LockinBank* k) {
    for (uint32_t j = 0; j < kMaxDemods; ++j) free_demod(&k->d[j]);
    std::memset(k, 0, sizeof(*k));
}

// The reference frequency h f_r of a demodulator, as far as it is known (a PLL's is known once it tracks).
static double ref_hz(const LockinBank* k, const Demodulator* d) {
    const DemodConfig* c = &d->cfg;
    double f = 0.0;
    if (c->ref == REF_OSCILLATOR) f = c->freq;
    else if (c->ref == REF_GENERATOR) f = static_cast<double>(c->gen_step) / kTwoTo64 * k->fs;
    else if (c->ref == REF_PLL && c->pll < kMaxPlls) f = k->pll_on[c->pll] ? pll_frequency(&k->pll[c->pll]) : 0.0;
    if (f <= 0.0 && c->ref == REF_PLL && c->pll < kMaxPlls) f = k->pll[c->pll].cfg.f_start;
    return f * c->harmonic;
}

// The lowest output rate a filter of n >= 1 poles allows: 40 dB down at half the rate.
static double min_rate(const Demodulator* d) {
    const double n = d->cfg.poles;
    return std::sqrt(std::pow(100.0, 2.0 / n) - 1.0) / (kPi * d->cfg.tau);
}

static uint32_t stats_outputs(const LockinBank* k, double window);

static void choose_D(LockinBank* k) {
    double need = k->requested_rate;
    for (uint32_t j = 0; j < kMaxDemods; ++j) {
        const Demodulator* d = &k->d[j];
        if (!d->enabled) continue;
        double r = d->cfg.poles == 0 ? 2.0 * k->fs / static_cast<double>(d->L) : min_rate(d);
        if (r > need) need = r;
    }
    if (need > k->fs) need = k->fs;
    const uint64_t fs = static_cast<uint64_t>(std::llround(k->fs));
    uint32_t best = 1;
    for (uint64_t D = 1; D <= fs; ++D) {
        if (fs % D != 0) continue;
        if (static_cast<double>(fs) / static_cast<double>(D) + 1e-9 < need) break;
        best = static_cast<uint32_t>(D);
    }
    k->D = best;
    // A statistics window counts outputs, so it depends on the rate.
    for (uint32_t j = 0; j < kMaxDemods; ++j) {
        Demodulator* d = &k->d[j];
        if (!d->enabled) continue;
        const uint32_t nw = stats_outputs(k, d->cfg.stats_window);
        if (nw != d->nw || !d->hist) {
            std::free(d->hist);
            d->hist = static_cast<double*>(std::calloc(2 * static_cast<size_t>(nw), sizeof(double)));
            d->nw = nw;
        }
        d->hpos = d->hcount = 0;
    }
}

static void reset_demod(Demodulator* d, uint64_t index) {
    std::memset(d->zr, 0, sizeof(d->zr));
    std::memset(d->zi, 0, sizeof(d->zi));
    if (d->sbuf) std::memset(d->sbuf, 0, 2 * static_cast<size_t>(d->L) * sizeof(double));
    d->spos = d->sfilled = 0;
    d->sr = d->si = 0.0;
    d->reset_index = index;
    d->hpos = d->hcount = 0;
    d->overload = false;
}

static uint64_t phase_of_rad(double rad) {
    double cycles = rad / (2.0 * kPi);
    cycles -= std::floor(cycles);
    return static_cast<uint64_t>(cycles * kTwoTo64);
}

const char* lockin_demod_problem(const LockinBank* k, uint32_t j, const DemodConfig* c) {
    if (j >= kMaxDemods) return "no such demodulator";
    if (c->a >= k->channels) return "channel A is not an input channel of the stream";
    if (c->input == LI_DIFFERENCE && c->b >= k->channels) return "channel B is not an input channel of the stream";
    if (c->input == LI_DIFFERENCE && c->b == c->a) return "channels A and B are the same";
    if (c->harmonic == 0) return "the harmonic must be 1 or more";
    if (c->poles > 4) return "the filter must have 0 to 4 poles";
    if (c->poles > 0 && !(c->tau > 0.0)) return "the time constant must be above 0";
    if (c->ref > REF_PLL) return "the reference kind is out of range";
    if (c->ref == REF_PLL && c->pll >= kMaxPlls) return "no such PLL for the reference";
    if (c->ref == REF_OSCILLATOR && !(c->freq > 0.0)) return "the oscillator frequency must be above 0";
    if (c->ratio_to >= 0 && static_cast<uint32_t>(c->ratio_to) == j) return "a demodulator cannot be a ratio to itself";
    if (c->ratio_to >= 0 && static_cast<uint32_t>(c->ratio_to) >= kMaxDemods) return "no such demodulator for the ratio";
    return nullptr;
}

const char* lockin_pll_problem(const LockinBank* k, uint32_t p, const PllConfig* c) {
    if (p >= kMaxPlls) return "no such PLL";
    if (c->channel >= k->channels) return "the channel is not an input channel of the stream";
    if (!(c->bandwidth > 0.0)) return "the loop bandwidth must be above 0";
    return nullptr;
}

bool lockin_set_demod(LockinBank* k, uint32_t j, const DemodConfig* c, double* enbw, double* settle) {
    if (lockin_demod_problem(k, j, c)) return false;
    Demodulator* d = &k->d[j];
    free_demod(d);
    std::memset(d, 0, sizeof(*d));
    d->cfg = *c;
    d->enabled = true;
    d->osc_step = c->ref == REF_OSCILLATOR ? nco_step(c->freq, k->fs) : 0;
    // theta = h P - offset_phase = h P - (quarter cycle for a sine reference) + phi_0, so that phi_0 is subtracted from
    // the result's phase.
    d->offset_phase = (c->ref == REF_PLL ? 0 : kQuarter) - phase_of_rad(c->phase_offset);
    d->ref_hz = ref_hz(k, d);
    double sync_seconds = 0.0;
    if (c->poles == 0) {
        if (!(d->ref_hz > 0.0) || c->sync_periods == 0) return d->enabled = false;
        d->L = static_cast<uint64_t>(std::llround(c->sync_periods * k->fs / d->ref_hz));
        if (d->L < 2) d->L = 2;
        d->sbuf = static_cast<double*>(std::calloc(2 * static_cast<size_t>(d->L), sizeof(double)));
        if (!d->sbuf) return d->enabled = false;
        sync_seconds = static_cast<double>(d->L) / k->fs;
    } else {
        d->alpha = 1.0 - std::exp(-1.0 / (k->fs * c->tau));
    }
    double e = 0.0, st = 0.0;
    lockin_filter_figures(c->poles, c->tau, sync_seconds, &e, &st);
    d->settle_frames = st * k->fs;
    if (enbw) *enbw = e;
    if (settle) *settle = st;
    choose_D(k);
    reset_demod(d, k->next_index);
    return true;
}

void lockin_demod_off(LockinBank* k, uint32_t j) {
    if (j >= kMaxDemods) return;
    free_demod(&k->d[j]);
    std::memset(&k->d[j], 0, sizeof(Demodulator));
    choose_D(k);
}

bool lockin_set_pll(LockinBank* k, uint32_t p, const PllConfig* c) {
    if (lockin_pll_problem(k, p, c)) return false;
    pll_init(&k->pll[p], c, k->fs);
    k->pll_on[p] = true;
    return true;
}

void lockin_pll_off(LockinBank* k, uint32_t p) {
    if (p < kMaxPlls) k->pll_on[p] = false;
}

void lockin_set_delta(LockinBank* k, double delta) {
    k->delta = delta;
    k->delta_known = true;
}

double lockin_set_rate(LockinBank* k, double rate) {
    k->requested_rate = rate > 0.0 ? rate : k->fs;
    choose_D(k);
    return lockin_rate(k);
}

void lockin_restart(LockinBank* k, uint64_t index) {
    for (uint32_t j = 0; j < kMaxDemods; ++j)
        if (k->d[j].enabled) reset_demod(&k->d[j], index);
    for (uint32_t p = 0; p < kMaxPlls; ++p)
        if (k->pll_on[p]) pll_break(&k->pll[p]);
}

// The 64-bit reference phase of demodulator d at capture index n, before the harmonic and the offset.
static bool reference_phase(const LockinBank* k, const Demodulator* d, uint64_t n, uint64_t* P) {
    const DemodConfig* c = &d->cfg;
    switch (c->ref) {
    case REF_OSCILLATOR: *P = d->osc_step * n; return true;
    case REF_GENERATOR: {
        if (!k->delta_known) return false;
        const double fl = std::floor(k->delta), frac = k->delta - fl;
        const uint64_t n_out = n - static_cast<uint64_t>(static_cast<int64_t>(fl));  // n - floor(delta)
        const uint64_t sub = static_cast<uint64_t>(std::llround(static_cast<double>(c->gen_step) * frac));
        *P = c->gen_phase0 + c->gen_step * (n_out - c->gen_index0) - sub;
        return true;
    }
    case REF_PLL:
        if (!k->pll_on[c->pll] || k->pll[c->pll].state != PLL_TRACK) return false;
        *P = pll_phase(&k->pll[c->pll]);
        return true;
    }
    return false;
}

uint32_t lockin_feed(LockinBank* k, const float* frames, uint64_t first, uint64_t n, LockinOutput* out, uint32_t max_out) {
    if (k->have_prev && first != k->next_index) lockin_restart(k, first);
    k->have_prev = true;
    k->next_index = first + n;
    const uint32_t ch = k->channels;
    uint32_t count = 0;
    const double r2 = std::sqrt(2.0);
    for (uint64_t i = 0; i < n; ++i) {
        const uint64_t idx = first + i;
        const float* fr = frames + i * ch;
        const bool emit = (idx % k->D) == 0;
        for (uint32_t j = 0; j < kMaxDemods; ++j) {
            Demodulator* d = &k->d[j];
            if (!d->enabled) continue;
            const DemodConfig* c = &d->cfg;
            double x = fr[c->a];
            if (std::fabs(x) >= 0.999) d->overload = true;
            if (c->input == LI_DIFFERENCE) {
                if (std::fabs(fr[c->b]) >= 0.999) d->overload = true;
                x -= fr[c->b];
            }
            uint64_t P;
            d->ref_missing = !reference_phase(k, d, idx, &P);
            double ur = 0.0, ui = 0.0;
            if (!d->ref_missing) {
                const uint64_t theta = P * c->harmonic - d->offset_phase;
                double cs, sn;
                nco_cos_sin_exact(theta, &cs, &sn);
                ur = r2 * x * cs;
                ui = -r2 * x * sn;
            }
            double yr, yi;
            if (c->poles == 0) {  // the mean over L frames
                double* b = d->sbuf + 2 * d->spos;
                d->sr += ur - b[0];
                d->si += ui - b[1];
                b[0] = ur;
                b[1] = ui;
                if (++d->spos == d->L) {
                    d->spos = 0;
                    double tr = 0.0, ti = 0.0;  // recompute the sums once per window, so rounding cannot accumulate
                    for (uint64_t q = 0; q < d->L; ++q) tr += d->sbuf[2 * q], ti += d->sbuf[2 * q + 1];
                    d->sr = tr;
                    d->si = ti;
                }
                if (d->sfilled < d->L) ++d->sfilled;
                yr = d->sr / static_cast<double>(d->L);
                yi = d->si / static_cast<double>(d->L);
            } else {
                double pr = ur, pi = ui;
                for (uint32_t q = 0; q < c->poles; ++q) {
                    d->zr[q] += d->alpha * (pr - d->zr[q]);
                    d->zi[q] += d->alpha * (pi - d->zi[q]);
                    pr = d->zr[q];
                    pi = d->zi[q];
                }
                yr = pr;
                yi = pi;
            }
            if (emit) {
                d->X = yr;
                d->Y = yi;
                d->out_index = idx;
            }
        }
        for (uint32_t p = 0; p < kMaxPlls; ++p)
            if (k->pll_on[p]) pll_feed(&k->pll[p], fr[k->pll[p].cfg.channel], idx);
        if (!emit) continue;
        // Ratios, then the statistics, then the output.
        double X[kMaxDemods], Y[kMaxDemods];
        for (uint32_t j = 0; j < kMaxDemods; ++j) {
            X[j] = k->d[j].X;
            Y[j] = k->d[j].Y;
        }
        for (uint32_t j = 0; j < kMaxDemods; ++j) {
            Demodulator* d = &k->d[j];
            if (!d->enabled) continue;
            if (d->cfg.ratio_to >= 0) {
                const Demodulator* q = &k->d[d->cfg.ratio_to];
                const double m = q->X * q->X + q->Y * q->Y;
                if (q->enabled && m > 0.0) {
                    X[j] = (d->X * q->X + d->Y * q->Y) / m;
                    Y[j] = (d->Y * q->X - d->X * q->Y) / m;
                } else {
                    X[j] = Y[j] = 0.0;
                }
            }
            if (d->hist) {
                d->hist[2 * d->hpos] = X[j];
                d->hist[2 * d->hpos + 1] = Y[j];
                d->hpos = (d->hpos + 1) % d->nw;
                if (d->hcount < d->nw) ++d->hcount;
            }
        }
        if (count < max_out) {
            LockinOutput* o = &out[count++];
            o->index = idx;
            for (uint32_t j = 0; j < kMaxDemods; ++j) {
                o->xy[2 * j] = k->d[j].enabled ? static_cast<float>(X[j]) : 0.0f;
                o->xy[2 * j + 1] = k->d[j].enabled ? static_cast<float>(Y[j]) : 0.0f;
            }
        }
    }
    return count;
}

// The history length, in outputs, of a statistics window at the bank's output rate.
static uint32_t stats_outputs(const LockinBank* k, double window) {
    uint32_t nw = static_cast<uint32_t>(std::llround(window * k->fs / k->D));
    if (nw < 2) nw = 2;
    if (nw > (1u << 20)) nw = 1u << 20;
    return nw;
}

void lockin_set_stats(LockinBank* k, double window, bool reset) {
    for (uint32_t j = 0; j < kMaxDemods; ++j) {
        Demodulator* d = &k->d[j];
        if (!d->enabled) continue;
        if (window > 0.0) {
            d->cfg.stats_window = window;
            const uint32_t nw = stats_outputs(k, window);
            if (nw != d->nw || !d->hist) {
                double* h = static_cast<double*>(std::calloc(2 * static_cast<size_t>(nw), sizeof(double)));
                if (!h) continue;  // out of memory: the old window stays
                // the newest outputs that fit, oldest first, at the start of the new history
                const uint32_t m = d->hist ? (d->hcount < nw ? d->hcount : nw) : 0;
                for (uint32_t q = 0; q < m; ++q) {
                    const uint32_t src = (d->hpos + d->nw - m + q) % d->nw;
                    h[2 * q] = d->hist[2 * src];
                    h[2 * q + 1] = d->hist[2 * src + 1];
                }
                std::free(d->hist);
                d->hist = h;
                d->nw = nw;
                d->hcount = m;
                d->hpos = m % nw;
            }
        }
        if (reset) d->hpos = d->hcount = 0;
    }
}

void lockin_stats(const LockinBank* k, uint32_t j, double* mx, double* my, double* sx, double* sy) {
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
}

bool lockin_settled(const LockinBank* k, uint32_t j) {
    const Demodulator* d = &k->d[j];
    return d->enabled && static_cast<double>(k->next_index - d->reset_index) >= d->settle_frames;
}

double lockin_autophase(LockinBank* k, uint32_t j) {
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
    for (uint32_t q = 0; q < d->hcount; ++q) {
        const double r = d->hist[2 * q], i = d->hist[2 * q + 1];
        d->hist[2 * q] = r * c + i * s;
        d->hist[2 * q + 1] = i * c - r * s;
    }
    return d->cfg.phase_offset;
}
