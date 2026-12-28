// The correlation page's averager (correlation.h; framework_plan.md, Section 145).
#include "correlation.h"

#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <initializer_list>

#include "ring.h"

static const double kPi = 3.14159265358979323846;

const char* corr_settings_problem(const CorrSettings* s, uint32_t in_channels, char* buf, unsigned len) {
    auto say = [&](const char* t) {
        std::snprintf(buf, len, "%s", t);
        return buf;
    };
    if (s->nfft < kCorrMinPoints || s->nfft > kCorrMaxPoints || (s->nfft & (s->nfft - 1)) != 0)
        return say("record length out of range");
    // the overlap at most 31/32, as the spectrum's (spectrum.h, kWelchMaxOverlap): the hop at least nfft/32
    // (nfft is a power of two of at least 1024 here, so nfft / 32 is exact and equals welch_hop_from_overlap's hop
    // at the overlap 31/32.)
    if (s->hop == 0 || s->hop > s->nfft || s->hop < s->nfft / 32) return say("overlap out of range");
    if (s->estimator != CORR_CIRCULAR && s->estimator != CORR_LINEAR) return say("estimator out of range");
    if (s->average != AVG_LINEAR && s->average != AVG_EXPONENTIAL && s->average != AVG_NONE)
        return say("average mode out of range");
    if (s->offset != CORR_OFFSET_NONE && s->offset != CORR_OFFSET_DELTA && s->offset != CORR_OFFSET_FRA)
        return say("offset source out of range");
    if (s->entries == 0 || s->entry == nullptr) return say("no entry");
    const uint32_t most = corr_max_entries(s->nfft, s->estimator);
    if (s->entries > most) {
        std::snprintf(buf, len, "too many entries: at most %u at %u points %s", most, s->nfft,
                      s->estimator == CORR_LINEAR ? "linear" : "circular");
        return buf;
    }
    for (uint32_t i = 0; i < s->entries; ++i) {
        const CorrEntry& e = s->entry[i];
        for (uint32_t id : {e.a, e.b}) {
            if (id >= 2 * kCorrOutput || (!corr_is_output(id) && id >= in_channels)) {
                std::snprintf(buf, len, "entry %u: channel not in the stream", i + 1);
                return buf;
            }
        }
        if (e.a == e.b && (e.invert || e.phat)) {
            std::snprintf(buf, len, "entry %u: an autocorrelation has no invert or phase transform", i + 1);
            return buf;
        }
    }
    return nullptr;
}

void corr_destroy(Corr* c) {
    if (c == nullptr) return;
    fft_reald_destroy(c->fft);
    std::free(c->entry);
    std::free(c->window);
    std::free(c->wcorr);
    std::free(c->buf);
    std::free(c->work);
    std::free(c->spec);
    std::free(c->rot);
    if (c->sig != nullptr)
        for (uint32_t s = 0; s < c->n_sig; ++s) {
            std::free(c->sig[s].rec);
            std::free(c->sig[s].spec);
        }
    std::free(c->sig);
    if (c->rows != nullptr)
        for (uint32_t r = 0; r < c->n_rows; ++r) std::free(c->rows[r].acc);
    std::free(c->rows);
    std::free(c->out_chunk);
    std::free(c->ovl_rho);
    std::free(c->ovl_w);
    std::free(c->ovl_t);
    std::free(c);
}

static uint32_t signal_index(Corr* c, uint32_t id) {
    for (uint32_t s = 0; s < c->n_sig; ++s)
        if (c->sig[s].id == id) return s;
    c->sig[c->n_sig].id = id;
    return c->n_sig++;
}

Corr* corr_create(const CorrSettings* s, double fs, uint32_t in_channels) {
    Corr* c = static_cast<Corr*>(std::calloc(1, sizeof(Corr)));
    if (c == nullptr) return nullptr;
    c->set = *s;
    c->fs = fs;
    c->in_channels = in_channels;
    const uint32_t n = s->nfft;
    c->M = s->estimator == CORR_LINEAR ? 2 * n : n;
    const uint32_t M = c->M, bins = M / 2 + 1;
    bool ok = true;
    c->entry = static_cast<CorrEntry*>(std::malloc(s->entries * sizeof(CorrEntry)));
    if (c->entry != nullptr) std::memcpy(c->entry, s->entry, s->entries * sizeof(CorrEntry));
    c->set.entry = c->entry;
    c->fft = fft_reald_create_reused(M);  // a transform per record: from the wisdom when planning is configured
    c->buf = static_cast<double*>(std::malloc(M * sizeof(double)));
    c->work = static_cast<double*>(std::malloc(M * sizeof(double)));
    c->spec = static_cast<double*>(std::malloc((M + 2) * sizeof(double)));
    c->sig = static_cast<CorrSignal*>(std::calloc(2 * s->entries, sizeof(CorrSignal)));
    c->rows = static_cast<CorrRow*>(std::calloc(s->entries, sizeof(CorrRow)));
    ok = c->entry && c->fft && c->buf && c->work && c->spec && c->sig && c->rows;
    if (ok && s->estimator == CORR_CIRCULAR) {
        // Hann, and its circular autocorrelation over its value at lag 0: the windowed records' correlation is the
        // signals' times this, which the plain form divides out (framework_plan.md, Section 101.3)
        // How it is computed: by the correlation theorem (Smith, "Mathematics of the DFT", section
        // "Cross-Correlation", cited in xcorr.cpp) the inverse transform of |W_k|^2 is the circular autocorrelation
        // c[j] = sum_i w[i] w[(i + j) mod n]; dividing by c[0] = sum w^2 gives 1 at lag 0. This is the circular
        // counterpart of Boersma's r_w(tau) (correlation.h; his Eq. 8 gives it in closed form for the linear case).
        // For a stationary signal of correlation r(j), the windowed record's expected circular correlation is
        // sum_i w[i] w[i + j] E x[i] x[i + j] = r(j) c[j] wherever the wrapped products (i + j >= n), which meet
        // samples from another time, carry little window weight, so the division leaves r(j) (plan Section 91.2).
        c->window = static_cast<double*>(std::malloc(n * sizeof(double)));
        c->wcorr = static_cast<double*>(std::malloc(n * sizeof(double)));
        ok = c->window && c->wcorr && window_fill_d(WIN_HANN, n, c->window);
        if (ok) {
            fft_reald_forward(c->fft, c->window, c->spec, c->work);
            for (uint32_t k = 0; k < bins; ++k) {
                c->spec[2 * k] = c->spec[2 * k] * c->spec[2 * k] + c->spec[2 * k + 1] * c->spec[2 * k + 1];
                c->spec[2 * k + 1] = 0.0;
            }
            fft_reald_inverse(c->fft, c->spec, c->wcorr);
            // (1.0 only guards the division; Hann's c[0] = sum w^2 = 3n/8 is never 0 for the lengths allowed.)
            const double w0 = c->wcorr[0] > 0.0 ? c->wcorr[0] : 1.0;
            for (uint32_t i = 0; i < n; ++i) c->wcorr[i] /= w0;
        }
    }
    for (uint32_t i = 0; ok && i < s->entries; ++i) {
        CorrRow& r = c->rows[i];
        r.e = s->entry[i];
        r.sa = signal_index(c, r.e.a);
        r.sb = signal_index(c, r.e.b);
        const bool autoc = r.e.a == r.e.b;
        r.acc = static_cast<double*>(std::calloc((autoc ? 1u : 2u) * size_t{bins}, sizeof(double)));
        ok = r.acc != nullptr;
        ++c->n_rows;
        if (corr_is_output(r.e.a) || corr_is_output(r.e.b)) c->uses_output = true;
    }
    for (uint32_t i = 0; ok && i < c->n_sig; ++i) {
        c->sig[i].rec = static_cast<float*>(std::malloc(n * sizeof(float)));
        c->sig[i].spec = static_cast<double*>(std::malloc((M + 2) * sizeof(double)));
        ok = c->sig[i].rec && c->sig[i].spec;
    }
    if (ok && c->uses_output) {
        c->rot = static_cast<double*>(std::malloc(2 * size_t{bins} * sizeof(double)));
        ok = c->rot != nullptr;
    }
    // The square of the overlap correlation of records j hops apart, for the equivalent count, as the spectrum's
    // (spectrum.h; [H] Eq. 27 in spectrum.cpp): OC(d) = sum_i w[i] w[i + d] / sum_i w[i]^2, the record's own weights
    // (Hann, or the plain record for the linear estimator).
    // For the linear estimator every weight is 1 (the zero padding adds no samples of the signal), so
    // sum_i w[i] w[i + d] is the count of shared samples, n - d, and sum_i w[i]^2 = n: OC(d) = 1 - d/n.
    c->ovl_lags = (n - 1) / s->hop;
    if (c->ovl_lags > kOverlapLagsMax) c->ovl_lags = kOverlapLagsMax;
    if (ok && c->ovl_lags > 0) {
        c->ovl_rho = static_cast<double*>(std::malloc(c->ovl_lags * sizeof(double)));
        c->ovl_w = static_cast<double*>(std::malloc(c->ovl_lags * sizeof(double)));
        c->ovl_t = static_cast<uint64_t*>(std::malloc(c->ovl_lags * sizeof(uint64_t)));
        ok = c->ovl_rho && c->ovl_w && c->ovl_t;
        double sum_w2 = 0.0;
        for (uint32_t i = 0; ok && i < n; ++i) sum_w2 += c->window ? c->window[i] * c->window[i] : 1.0;
        for (uint32_t j = 1; ok && j <= c->ovl_lags; ++j) {
            const uint32_t d = j * s->hop;
            double l = 0.0;
            if (c->window != nullptr) {
                for (uint32_t i = 0; i + d < n; ++i) l += c->window[i] * c->window[i + d];
            } else {
                l = static_cast<double>(n - d);
            }
            const double oc = sum_w2 > 0.0 ? l / sum_w2 : 0.0;
            c->ovl_rho[j - 1] = oc * oc;
        }
    }
    if (!ok) {
        corr_destroy(c);
        return nullptr;
    }
    c->state = CORR_RUNNING;
    c->offset_known = !c->uses_output;
    return c;
}

void corr_clear(Corr* c) {
    const uint32_t bins = c->M / 2 + 1;
    for (uint32_t r = 0; r < c->n_rows; ++r)
        std::memset(c->rows[r].acc, 0, (c->rows[r].e.a == c->rows[r].e.b ? 1u : 2u) * size_t{bins} * sizeof(double));
    for (uint32_t s = 0; s < c->n_sig; ++s) c->sig[s].epow = 0.0;
    c->segments = 0;
    c->rejected = 0;
    c->skipped = 0;
    c->skip_before = 0;
    c->fill = 0;
    c->have_index = false;
    c->clip_end = 0;
    c->ovl_extra = 0.0;
    c->ovl_n = 0;
    c->acc_first_index = c->acc_end_index = 0;
}

void corr_break(Corr* c) {
    c->fill = 0;
    c->clip_end = 0;  // the samples before a break are in no later record
    c->ovl_n = 0;     // the records after it are counted independent of those before
}

void corr_hold(Corr* c, bool held) { c->held = held; }

bool corr_complete(const Corr* c) {
    return c->set.average == AVG_LINEAR && c->set.average_count > 0 && c->segments >= c->set.average_count;
}

bool corr_set_offset(Corr* c, bool known, double delta_frames) {
    if (!std::isfinite(delta_frames)) known = false;
    if (known == c->offset_known && (!known || delta_frames == c->offset)) return false;
    c->offset_known = known;
    c->offset = known ? delta_frames : 0.0;
    const double whole = std::floor(c->offset);
    c->offset_whole = static_cast<int64_t>(whole);
    c->offset_frac = c->offset - whole;
    if (c->rot != nullptr) {
        // The output's frames read from n - floor(Delta); the fraction delays them by f more, X_k exp(-i 2 pi k f / M)
        // (the shift theorem, DFT_k[x(n - f)] = exp(-i 2 pi k f / M) X(k); spectrum.h cites it. For a fraction of a
        // frame it is exact for components on the transform's bins and approximate between them.)
        const uint32_t bins = c->M / 2 + 1;
        const double step = -2.0 * kPi * c->offset_frac / c->M;
        for (uint32_t k = 0; k < bins; ++k) {
            c->rot[2 * k] = std::cos(step * k);
            c->rot[2 * k + 1] = std::sin(step * k);
        }
    }
    if (!c->uses_output) return false;
    corr_clear(c);  // the records paired by the old offset would mix with the new
    return true;
}

// Transform every signal's full record and add the products to every row's average.
static void process_record(Corr* c) {
    const uint32_t n = c->set.nfft, M = c->M, bins = M / 2 + 1;
    const AverageMode mode = c->set.average;
    // the new record's weight: 1/(m + 1) for the mean of m + 1 records, at least 1/N for the exponential (spectrum.cpp)
    double w = 1.0 / static_cast<double>(c->segments + 1);
    if (mode == AVG_EXPONENTIAL && c->set.average_count > 0 && c->segments + 1 > c->set.average_count)
        w = 1.0 / c->set.average_count;
    const bool replace = mode == AVG_NONE || c->segments == 0;
    for (uint32_t s = 0; s < c->n_sig; ++s) {
        CorrSignal& g = c->sig[s];
        // each record's own mean taken out only when asked (Section 149.6): it removes an input's DC offset and, with
        // it, a noise's content slower than the record (Section 149.4)
        double mean = 0.0;
        if (c->set.remove_mean) {
            for (uint32_t i = 0; i < n; ++i) mean += g.rec[i];
            mean /= n;
        }
        // The record's energy, the sum of its squared (windowed) samples, is its correlation's value at lag 0; its
        // average, epow, is what corr_rows normalises by.
        double energy = 0.0;
        for (uint32_t i = 0; i < n; ++i) {
            const double v = (g.rec[i] - mean) * (c->window != nullptr ? c->window[i] : 1.0);
            c->buf[i] = v;
            energy += v * v;
        }
        for (uint32_t i = n; i < M; ++i) c->buf[i] = 0.0;  // the linear estimator's padding
        fft_reald_forward(c->fft, c->buf, g.spec, c->work);
        if (corr_is_output(g.id) && c->offset_frac != 0.0 && c->rot != nullptr) {
            for (uint32_t k = 0; k < bins; ++k) {
                const double re = g.spec[2 * k], im = g.spec[2 * k + 1], cr = c->rot[2 * k], ci = c->rot[2 * k + 1];
                g.spec[2 * k] = re * cr - im * ci;
                g.spec[2 * k + 1] = re * ci + im * cr;
            }
        }
        g.energy = energy;
        g.epow = replace ? energy : g.epow + (energy - g.epow) * w;
    }
    for (uint32_t r = 0; r < c->n_rows; ++r) {
        CorrRow& row = c->rows[r];
        const double* xa = c->sig[row.sa].spec;
        const double* xb = c->sig[row.sb].spec;
        double* acc = row.acc;
        if (row.e.a == row.e.b) {
            for (uint32_t k = 0; k < bins; ++k) {
                const double p = xa[2 * k] * xa[2 * k] + xa[2 * k + 1] * xa[2 * k + 1];
                acc[k] = replace ? p : acc[k] + (p - acc[k]) * w;
            }
        } else {
            const double sign = row.e.invert ? -1.0 : 1.0;  // conj(X_a) X_b, with b inverted its negative
            for (uint32_t k = 0; k < bins; ++k) {
                const double ar = xa[2 * k], ai = xa[2 * k + 1], br = xb[2 * k], bi = xb[2 * k + 1];
                const double gr = sign * (ar * br + ai * bi), gi = sign * (ar * bi - ai * br);
                if (replace) {
                    acc[2 * k] = gr;
                    acc[2 * k + 1] = gi;
                } else {
                    acc[2 * k] += (gr - acc[2 * k]) * w;
                    acc[2 * k + 1] += (gi - acc[2 * k + 1]) * w;
                }
            }
        }
    }
    // The equivalent count, as the spectrum's (spectrum.cpp, process_segment): the record enters with weight w and the
    // others scale by 1 - w.
    {
        const uint64_t t = c->seg_first_index, hop = c->set.hop;
        if (replace) {
            c->ovl_extra = 0.0;
            c->ovl_n = 0;
        } else {
            double near = 0.0;
            for (uint32_t i = 0; i < c->ovl_n; ++i) {
                const uint64_t d = t - c->ovl_t[i], j = d / hop;
                if (d % hop == 0 && j >= 1 && j <= c->ovl_lags) near += c->ovl_w[i] * c->ovl_rho[j - 1];
                c->ovl_w[i] *= 1.0 - w;
            }
            c->ovl_extra = (1.0 - w) * (1.0 - w) * c->ovl_extra + 2.0 * w * (1.0 - w) * near;
        }
        if (c->ovl_lags > 0) {
            if (c->ovl_n == c->ovl_lags) {
                std::memmove(c->ovl_w, c->ovl_w + 1, (c->ovl_n - 1) * sizeof(double));
                std::memmove(c->ovl_t, c->ovl_t + 1, (c->ovl_n - 1) * sizeof(uint64_t));
                --c->ovl_n;
            }
            c->ovl_w[c->ovl_n] = replace ? 1.0 : w;
            c->ovl_t[c->ovl_n] = t;
            ++c->ovl_n;
        }
    }
    if (c->segments == 0 || mode == AVG_NONE) c->acc_first_index = c->seg_first_index;
    c->acc_end_index = c->seg_first_index + n;
    if (mode == AVG_NONE) c->segments = 1;
    else ++c->segments;
}

// Feed at most kCorrChunk input frames, reading the output's frames for them first when an output signal is used.
// last_end: in latest-record mode with skip_ahead, the capture index of the last frame of the last record the whole
// feed completes (UINT64_MAX: none); the records completing before it are not transformed.
static uint32_t feed_chunk(Corr* c, const sample_t* in, uint64_t frames, uint64_t first, const StreamViews* out,
                           uint64_t last_end) {
    if (c->have_index && first != c->next_index) corr_break(c);
    c->have_index = true;
    c->next_index = first + frames;
    const float* of = nullptr;
    uint32_t och = 0;
    if (c->uses_output) {
        CorrState st = CORR_RUNNING;
        if (!c->offset_known) {
            st = CORR_NO_OFFSET;
        } else if (out == nullptr) {
            st = CORR_NO_OUTPUT;
        } else {
            och = out->ring.channels;
            for (uint32_t s = 0; s < c->n_sig; ++s)
                if (corr_is_output(c->sig[s].id) && c->sig[s].id - kCorrOutput >= och) st = CORR_NO_OUTPUT;
        }
        if (st == CORR_RUNNING) {
            // the output's frame for input frame n is n - Delta: from n - floor(Delta), the fraction in the transform
            const int64_t from = static_cast<int64_t>(first) - c->offset_whole;
            const uint64_t need = frames * och;
            if (need > c->out_chunk_cap) {
                float* p = static_cast<float*>(std::realloc(c->out_chunk, need * sizeof(float)));
                if (p == nullptr) {
                    st = CORR_NO_OUTPUT;
                } else {
                    c->out_chunk = p;
                    c->out_chunk_cap = need;
                }
            }
            if (st == CORR_RUNNING) {
                if (from < 0) {
                    st = CORR_OUTPUT_BEHIND;  // before the output's first frame
                } else {
                    const LossyCopy lc = ring_copy_lossy(&out->ring, static_cast<uint64_t>(from), frames,
                                                         out->hdr->largest_write_frames, c->out_chunk);
                    if (lc.frames != frames || lc.first_index != static_cast<uint64_t>(from)) {
                        // not written yet (the output behind the input's index less the offset), or overwritten
                        st = static_cast<uint64_t>(from) + frames > lc.write_count ? CORR_OUTPUT_BEHIND : CORR_RUNNING;
                        c->state = st;
                        c->output_lost += frames;
                        corr_break(c);
                        return 0;
                    }
                    of = c->out_chunk;
                }
            }
        }
        c->state = st;
        if (st != CORR_RUNNING) {
            c->output_lost += frames;
            corr_break(c);
            return 0;
        }
    } else {
        c->state = CORR_RUNNING;
    }
    const uint32_t n = c->set.nfft, ich = c->in_channels, hop = c->set.hop;
    uint32_t done = 0;
    for (uint64_t f = 0; f < frames; ++f) {
        if (c->fill == 0) c->seg_first_index = first + f;
        const sample_t* fr = in + f * ich;
        for (uint32_t s = 0; s < c->n_sig; ++s) {
            const uint32_t id = c->sig[s].id;
            c->sig[s].rec[c->fill] = corr_is_output(id) ? of[f * och + (id - kCorrOutput)] : fr[id];
        }
        if (c->set.reject_overload)  // any input channel, as the spectrum's rejection
            for (uint32_t k = 0; k < ich; ++k)
                if (!(std::fabs(fr[k]) < 0.999f)) c->clip_end = first + f + 1;
        if (++c->fill == n) {
            if (!c->held && !corr_complete(c)) {
                const bool clipped = c->set.reject_overload && c->clip_end > c->seg_first_index;
                if (clipped) {
                    ++c->rejected;
                } else if (c->set.average == AVG_NONE &&
                           (c->seg_first_index + n < c->skip_before ||
                            (last_end != UINT64_MAX && first + f < last_end))) {
                    ++c->skipped;
                } else {
                    process_record(c);
                    ++done;
                }
            }
            // keep the last nfft - hop frames: the records stay on the hop grid whether or not they were added
            const uint32_t keep = n - hop;
            for (uint32_t s = 0; s < c->n_sig; ++s)
                std::memmove(c->sig[s].rec, c->sig[s].rec + hop, keep * sizeof(float));
            c->fill = keep;
            c->seg_first_index += hop;
        }
    }
    return done;
}

uint32_t corr_feed(Corr* c, const sample_t* in, uint64_t n, uint64_t first, const StreamViews* out) {
    // Latest-record mode: of the records this feed completes only the last can stay, so the others are not transformed
    // (spectrum.cpp, welch_feed; framework_plan.md, Section 104). The first completes when the record fills, the others
    // every hop frames after it; a break within the feed only moves them, and the feed then may transform none.
    uint64_t last_end = UINT64_MAX;
    const uint32_t len = c->set.nfft, hop = c->set.hop;
    const uint64_t fill = c->have_index && first == c->next_index ? c->fill : 0;
    if (c->skip_ahead && c->set.average == AVG_NONE && !c->set.reject_overload && fill + n >= len) {
        const uint64_t f0 = len - fill - 1;
        last_end = first + f0 + (n - 1 - f0) / hop * hop;
    }
    uint32_t done = 0;
    for (uint64_t off = 0; off < n; off += kCorrChunk) {
        const uint64_t m = n - off < kCorrChunk ? n - off : kCorrChunk;
        done += feed_chunk(c, in + off * c->in_channels, m, first + off, out, last_end);
    }
    return done;
}

double corr_equivalent_records(const Corr* c) {
    const uint64_t m = c->segments, N = c->set.average_count;
    double independent = static_cast<double>(m);
    if (c->set.average == AVG_EXPONENTIAL && N > 0 && m > N) {
        // each exponential step scales the squared weights' sum by (1 - a)^2 and adds a^2 (spectrum.cpp)
        const double a = 1.0 / N, steady = a / (2.0 - a);
        const double remaining = std::pow(1.0 - a, 2.0 * static_cast<double>(m - N));
        independent = 1.0 / (steady + (a - steady) * remaining);
    }
    if (!(c->ovl_extra > 0.0) || !(independent > 0.0)) return independent;
    return 1.0 / (1.0 / independent + c->ovl_extra);
}

void corr_rows(Corr* c, float* values) {
    const uint32_t n = c->set.nfft, M = c->M, bins = M / 2 + 1;
    const uint32_t lags = corr_lags(n, c->set.estimator), center = corr_center(n, c->set.estimator);
    const bool linear = c->set.estimator == CORR_LINEAR;
    for (uint32_t r = 0; r < c->n_rows; ++r) {
        const CorrRow& row = c->rows[r];
        float* out = values + size_t{r} * lags;
        if (c->segments == 0) {
            for (uint32_t i = 0; i < lags; ++i) out[i] = 0.0f;
            continue;
        }
        const bool autoc = row.e.a == row.e.b, phat = !autoc && row.e.phat;
        if (autoc) {
            for (uint32_t k = 0; k < bins; ++k) {
                c->spec[2 * k] = row.acc[k];
                c->spec[2 * k + 1] = 0.0;
            }
        } else if (phat) {
            // Generalized Cross-Correlation with Phase Transform (GCC-PHAT: C. H. Knapp & G. C. Carter, "The
            // Generalized Correlation Method for Estimation of Time Delay", IEEE Trans. Acoust., Speech, Signal
            // Process. ASSP-24(4), 320-327, 1976, doi:10.1109/TASSP.1976.1162830): normalises each bin of the averaged
            // cross-spectrum to unit magnitude, G_ab / |G_ab|, the PHAT weight 1/|G_ab| applied to the estimated
            // cross-spectrum (pre-whitening, so that a pure delay becomes a sharp impulse regardless of the signal's
            // colour); bins below 1e-12 of max|G_ab| carry no usable phase and are zeroed. Open-source counterpart:
            // pyroomacoustics `tdoa(..., phat=True)`,
            // https://github.com/LCAV/pyroomacoustics/blob/master/pyroomacoustics/experimental/localization.py, which
            // divides the two spectra of a single record by their magnitudes before multiplying them. For one record
            // that equals G_ab / |G_ab|; it averages nothing and does not guard empty bins.
            // The counterpart's precise place: pyroomacoustics v0.11.1 (MIT licence), the file above at the tag
            // https://github.com/LCAV/pyroomacoustics/blob/v0.11.1/pyroomacoustics/experimental/localization.py,
            // function tdoa, lines 96-169: it names Knapp and Carter as its reference (lines 114-117), divides
            // X1 /= |X1| and X2 /= |X2| (lines 152-154) and transforms X1 * conj(X2) back (line 156), the conjugate on
            // the second signal, so its lag has the opposite sign to this code's conj(X_a) X_b. Knapp and Carter's
            // DOI is https://doi.org/10.1109/TASSP.1976.1162830 (IEEE Transactions on Acoustics, Speech, and Signal
            // Processing 24(4), 320-327, August 1976). The floor 1e-12 of the largest magnitude is a design choice
            // (plan Section 51.9, Table 102); it lies about four orders of magnitude above double precision's relative
            // rounding, 2^-53 = 1.1e-16, so bins that hold only rounding are zeroed rather than given a random phase.
            double big = 0.0;
            for (uint32_t k = 0; k < bins; ++k) {
                c->buf[k] = std::hypot(row.acc[2 * k], row.acc[2 * k + 1]);
                big = std::fmax(big, c->buf[k]);
            }
            for (uint32_t k = 0; k < bins; ++k) {
                const double m = c->buf[k];
                const bool keep = m > 1e-12 * big;
                c->spec[2 * k] = keep ? row.acc[2 * k] / m : 0.0;
                c->spec[2 * k + 1] = keep ? row.acc[2 * k + 1] / m : 0.0;
            }
        } else {
            std::memcpy(c->spec, row.acc, 2 * size_t{bins} * sizeof(double));
        }
        // buf[j] = (1/M) sum_k S_k exp(+2 pi i k j / M): the averaged sum over n of x_a[n] x_b[n + j], j modulo M
        fft_reald_inverse(c->fft, c->spec, c->buf);
        // the plain form over the square root of the mean record energies (each record's sum at lag 0, by Parseval)
        // (The normalisation of plan Eq. 527, rho_ab = r_ab(tau) / sqrt(r_aa(0) r_bb(0)): a correlation coefficient,
        // at most 1 in magnitude by the Cauchy-Schwarz inequality; 1.0 below only guards a signal that is all zero.)
        double norm = autoc ? c->sig[row.sa].epow : std::sqrt(c->sig[row.sa].epow * c->sig[row.sb].epow);
        if (!(norm > 0.0)) norm = 1.0;
        for (uint32_t i = 0; i < lags; ++i) {
            const int64_t lag = static_cast<int64_t>(i) - static_cast<int64_t>(center);
            const uint32_t j = static_cast<uint32_t>((lag + static_cast<int64_t>(M)) % static_cast<int64_t>(M));
            double v = c->buf[j];
            if (!phat) {
                if (linear) {
                    // Eq. 527: the sum at lag tau over its n - |tau| products, over the lag-0 values' sums over n
                    const double count = static_cast<double>(n) - static_cast<double>(lag < 0 ? -lag : lag);
                    v = v * n / (count * norm);
                } else {
                    // Boersma's division by the window's correlation (correlation.h), floored at 0.001 so that the
                    // edge of the row, where Hann's circular correlation becomes small, is not divided by nearly 0;
                    // the floor is a design choice whose effect plan Section 91.2 works out (Eqs. for h_e and G_e).
                    v = v / norm / (c->wcorr[j] > 1e-3 ? c->wcorr[j] : 1e-3);
                }
            }
            out[i] = static_cast<float>(v);
        }
    }
    uint32_t* desc = reinterpret_cast<uint32_t*>(values + size_t{c->n_rows} * lags);
    for (uint32_t r = 0; r < c->n_rows; ++r) desc[r] = corr_entry_bits(c->rows[r].e);
}
