#include "zoom.h"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstddef>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <new>

#include "results_layout.h"
#include "zoom_coeffs.h"

static const double kPi = 3.14159265358979323846;
// 2^64 = 18446744073709551616, exact in a double (a power of two): the full turn of the lock-in's 64-bit phase words
// (lockin.h, offset_phase), so that a phase word p stands for the angle 2 pi p / 2^64.
static const double kTwoTo64d = 18446744073709551616.0;

// ---- the decimation chain -------------------------------------------------------------------------------------------

uint32_t zoom_stage_design(uint32_t m, uint32_t j) {
    const uint32_t d = m - 1 - j;
    return d < kZoomDesigns ? d : kZoomDesigns - 1;
}

void zoom_chain_free(ZoomChain* c) {
    for (uint32_t j = 0; j < kZoomMaxStages; ++j) std::free(c->st[j].buf);
    std::free(c->out);
    std::memset(c, 0, sizeof(*c));
}

bool zoom_chain_init(ZoomChain* c, uint32_t m, uint32_t max_in) {
    std::memset(c, 0, sizeof(*c));
    if (m < kZoomMinStages || m > kZoomMaxStages || max_in == 0) return false;
    c->m = m;
    uint64_t tau = 0;
    for (uint32_t j = 0; j < m; ++j) {
        ZoomStage* s = &c->st[j];
        const uint32_t d = zoom_stage_design(m, j);
        s->K = kZoomPairs[d];
        s->c = kZoomTaps[d];
        // stage j takes at most ceil(max_in / 2^j) <= (max_in >> j) + 1 inputs of a feed
        // (Each stage keeps at most ceil(n / 2) of its n inputs, those of even index, and nested ceilings of halving
        // equal one ceiling of the whole division, ceil(ceil(n / 2) / 2) = ceil(n / 4); the + 2 leaves one spare.)
        s->cap = (max_in >> j) + 2;
        // L1 = L - 1 = 4K - 2: the inputs a stage keeps from one feed to the next, the history its next output needs.
        const size_t L1 = 4 * static_cast<size_t>(s->K) - 2;
        s->buf = static_cast<double*>(std::calloc(2 * (L1 + s->cap), sizeof(double)));
        if (!s->buf) {
            zoom_chain_free(c);
            return false;
        }
        tau += static_cast<uint64_t>(2 * s->K - 1) << j;  // (L_j - 1) / 2 = 2 K - 1 inputs of 2^j frames each
    }
    c->out_cap = (max_in >> m) + 2;
    c->out = static_cast<double*>(std::calloc(2 * static_cast<size_t>(c->out_cap), sizeof(double)));
    if (!c->out) {
        zoom_chain_free(c);
        return false;
    }
    c->tau = tau;
    return true;
}

void zoom_chain_reset(ZoomChain* c) {
    for (uint32_t j = 0; j < c->m; ++j) {
        ZoomStage* s = &c->st[j];
        std::memset(s->buf, 0, 2 * (4 * static_cast<size_t>(s->K) - 2 + s->cap) * sizeof(double));
    }
}

// One stage: its n new inputs lie after its last L - 1 (from buf[2 (L - 1)] on), the first of index p0 in the stage's
// own rate. The outputs it keeps, at its inputs of even index, go to out (polyphase: no other output is computed);
// each adds the K symmetric pairs of inputs before it multiplies, h[2t] = h[L - 1 - 2t] = c[t], and the centre,
// h[2K - 1] = 1/2; the zero taps are skipped. The last L - 1 inputs then move to the front. Returns the outputs.
// The sum is y[p] = sum_t h[t] x[p - t] = x[p - (2K - 1)] / 2 + sum_{t<K} c[t] (x[p - 2t] + x[p - (L - 1) + 2t]).
// The samples are complex, stored as (re, im) pairs of doubles, so one sample is 2 doubles: x[-2 * centre] is the
// sample 2K - 1 before p, a -= 4 steps back by two samples (the next even tap) and b += 4 forward by two.
// Keeping only the outputs at even p is the polyphase form of decimation by 2: the outputs dropped are never
// computed, so the stage costs per kept output what a full filter costs per input.
static uint32_t stage_run(ZoomStage* s, uint32_t n, uint64_t p0, double* out) {
    const uint32_t K = s->K;
    const ptrdiff_t L1 = 4 * static_cast<ptrdiff_t>(K) - 2, centre = 2 * static_cast<ptrdiff_t>(K) - 1;
    const double* c = s->c;
    uint32_t q = 0;
    for (uint32_t i = static_cast<uint32_t>(p0 & 1); i < n; i += 2) {
        const double* x = s->buf + 2 * (L1 + static_cast<ptrdiff_t>(i));  // the input of index p0 + i, even
        double yr = 0.5 * x[-2 * centre], yi = 0.5 * x[-2 * centre + 1];
        const double* a = x;            // x[p - 2t]
        const double* b = x - 2 * L1;   // x[p - (L - 1) + 2t]
        for (uint32_t t = 0; t < K; ++t) {
            yr += c[t] * (a[0] + b[0]);
            yi += c[t] * (a[1] + b[1]);
            a -= 4;
            b += 4;
        }
        out[2 * q] = yr;
        out[2 * q + 1] = yi;
        ++q;
    }
    std::memmove(s->buf, s->buf + 2 * static_cast<size_t>(n), 2 * static_cast<size_t>(L1) * sizeof(double));
    return q;
}

uint32_t zoom_chain_feed(ZoomChain* c, const double* z, uint64_t first, uint32_t n, uint64_t* index0) {
    ZoomStage* s0 = &c->st[0];
    std::memcpy(s0->buf + 2 * (4 * static_cast<size_t>(s0->K) - 2), z, 2 * static_cast<size_t>(n) * sizeof(double));
    uint64_t p0 = first;  // the first input's index in stage j's own rate (capture index / 2^j)
    for (uint32_t j = 0; j < c->m; ++j) {
        const bool last = j + 1 == c->m;
        double* dst = last ? c->out : c->st[j + 1].buf + 2 * (4 * static_cast<size_t>(c->st[j + 1].K) - 2);
        const uint64_t next = (p0 + 1) / 2;  // the first even index at or after p0, in the next stage's rate
        n = stage_run(&c->st[j], n, p0, dst);
        if (c->observe) c->observe(c->observe_ctx, j, dst, n, next);
        p0 = next;
    }
    // After m stages p0 is in the last stage's output rate, one output per 2^m frames, so its capture index is
    // p0 * 2^m: the outputs fall on the multiples of 2^m (zoom.h).
    *index0 = p0 << c->m;
    return n;
}

// ---- settings ---------------------------------------------------------------------------------------------------------

// Eq. 376 with S = (25/32) f_out (zoom.h: the span), half = S / 2, and the top 0.47 fs (kZoomFlatShare).
const char* zoom_band_problem(double centre_hz, double fs, uint32_t stages, char* buf, unsigned len) {
    const double fout = fs / static_cast<double>(uint64_t{1} << stages), half = 0.5 * (25.0 / 32.0) * fout;
    const double top = kZoomFlatShare * fs;
    if (centre_hz > half && centre_hz < top - half) return nullptr;
    if (buf != nullptr && len > 0)
        std::snprintf(buf, len, "the band %.6g to %.6g Hz must lie above 0 Hz and below %.6g Hz, 0.47 fs (plan Eq. 376)",
                      centre_hz - half, centre_hz + half, top);
    return "band outside input (Eq. 376)";
}

const char* zoom_settings_problem(const ZoomSettings* s, double fs) {
    // each reason fits a command's reply (63 characters; command_ring.h)
    if (s->demod >= kMaxDemods) return "no such demodulator";
    if (s->stages < kZoomMinStages || s->stages > kZoomMaxStages) return "stages m must be 1 to 20";
    if (s->points < kZoomMinPoints || s->points > kZoomMaxPoints || (s->points & (s->points - 1)) != 0)
        return "N: power of 2, 128 to 16384";
    if (static_cast<uint32_t>(s->window) >= kWindowKinds) return "no such window";
    if (!(s->rate_hz >= kZoomMinRate && s->rate_hz <= kZoomMaxRate)) return "update rate 0.1 to 30 per s";
    if (!(fs > 0.0)) return "no input rate";
    return nullptr;
}

bool zoom_same_record(const ZoomSettings* a, const ZoomSettings* b) {
    return a->demod == b->demod && a->stages == b->stages && a->points == b->points && a->window == b->window;
}

// ---- the worker's own -----------------------------------------------------------------------------------------------

struct ZoomWork {
    uint32_t N, L, half, R, recs;
    uint32_t g;                 // records per row
    uint32_t rows_cap;          // rows the ring of rows holds
    uint32_t rows_publish;      // rows a result holds at most: those of the last 2 s, and one more
    FftRealD* fft;
    double* win;                // N: the window over a whole record
    double win_sum;
    double enbw_bins;           // its noise bandwidth in lines, N sum w^2 / (sum w)^2
    double* winp;               // N: the window over the record in progress
    double *xr, *xi, *fr, *fi, *fw;
    double *P, *sum, *acc;      // L each: a record's line powers, the average's sum, the row being gathered
    float* rows;                // rows_cap x L, a ring
    uint64_t* row_q;            // rows_cap: each row's last record
    float *avg_db, *prog_db;    // L each
    std::atomic<uint64_t>* rec_clip;  // recs: q + 1 where record q holds a clipped input sample

    // the worker's state
    uint64_t epoch;
    uint64_t done;              // records taken since the reset
    uint64_t count;             // records in the average
    uint64_t avg_first, avg_last;  // the first and last records in the average
    bool held, complete, avg_clipped;
    uint32_t target;            // the count of a complete average (0: none)
    uint32_t gather;            // records in the row being gathered
    uint32_t rows_head, rows_used;
    bool prog_ok, prog_clipped;
    bool pending;               // records, rows or a change not yet published
    uint32_t prog_n;
    double prog_enbw_hz;
    uint64_t prog_epoch;        // the record in progress as last transformed: the epoch, its first output and its
    uint64_t prog_start;        // outputs n; while all three hold, its line powers stand
    uint32_t prog_count;
    uint32_t last_state;
};

static void work_free(ZoomWork* w) {
    if (!w) return;
    if (w->fft) fft_reald_destroy(w->fft);
    for (double* p : {w->win, w->winp, w->xr, w->xi, w->fr, w->fi, w->fw, w->P, w->sum, w->acc}) std::free(p);
    std::free(w->rows);
    std::free(w->row_q);
    std::free(w->avg_db);
    std::free(w->prog_db);
    delete[] w->rec_clip;
    delete w;
}

static ZoomWork* work_create(const ZoomSettings* s, double fs, uint32_t R) {
    ZoomWork* w = new (std::nothrow) ZoomWork();
    if (!w) return nullptr;
    const uint32_t N = s->points, L = zoom_lines(N);
    w->N = N;
    w->L = L;
    w->half = (L - 1) / 2;
    w->R = R;
    w->recs = R / N + 2;  // the records that can be in flight at once, each its own entry
    // (The ring holds R outputs, R / N whole records; one more may be partly overwritten and one more be filling.)
    const double fout = fs / static_cast<double>(uint64_t{1} << s->stages), rec_rate = fout / N;
    // g records per row: the fewest that keep the rows at or below kZoomRowsPerSecond, ceil(rec_rate / 100)
    // (interfaces.md, Section 40.1, g = ceil(f_out / (100 N))).
    w->g = rec_rate > kZoomRowsPerSecond ? static_cast<uint32_t>(std::ceil(rec_rate / kZoomRowsPerSecond)) : 1;
    // The result's room, kZoomValues 32-bit values (results_layout.h), holds the average's L values and the record in
    // progress's L, then per row its L values and its record's 64-bit number as two 32-bit values: L + 2.
    w->rows_cap = std::min<uint32_t>(kZoomMaxRows, (kZoomValues - 2 * L) / (L + 2));
    const double row_rate = rec_rate / w->g;
    // The rows of the last 2 s, and one more (interfaces.md, Section 40.1), a design choice: results come at least
    // within 50 ms of new rows (worker_pass), so 2 s of rows always reach back to the previous result.
    w->rows_publish = std::min<uint32_t>(w->rows_cap, static_cast<uint32_t>(std::ceil(2.0 * row_rate)) + 1);
    w->fft = fft_reald_create_reused(N);
    auto alloc = [](size_t n) { return static_cast<double*>(std::calloc(n, sizeof(double))); };
    w->win = alloc(N);
    w->winp = alloc(N);
    w->xr = alloc(N);
    w->xi = alloc(N);
    w->fr = alloc(N + 2);
    w->fi = alloc(N + 2);
    w->fw = alloc(N);
    w->P = alloc(L);
    w->sum = alloc(L);
    w->acc = alloc(L);
    w->rows = static_cast<float*>(std::calloc(static_cast<size_t>(w->rows_cap) * L, sizeof(float)));
    w->row_q = static_cast<uint64_t*>(std::calloc(w->rows_cap, sizeof(uint64_t)));
    w->avg_db = static_cast<float*>(std::calloc(L, sizeof(float)));
    w->prog_db = static_cast<float*>(std::calloc(L, sizeof(float)));
    w->rec_clip = new (std::nothrow) std::atomic<uint64_t>[w->recs]();
    if (!w->fft || !w->win || !w->winp || !w->xr || !w->xi || !w->fr || !w->fi || !w->fw || !w->P || !w->sum ||
        !w->acc || !w->rows || !w->row_q || !w->avg_db || !w->prog_db || !w->rec_clip ||
        !window_fill_d(s->window, N, w->win)) {
        work_free(w);
        return nullptr;
    }
    double sw = 0.0, sw2 = 0.0;
    for (uint32_t i = 0; i < N; ++i) {
        sw += w->win[i];
        sw2 += w->win[i] * w->win[i];
    }
    w->win_sum = sw;
    // The noise bandwidth in lines, N sum w^2 / (sum w)^2 (Heinzel's NENBW, [H] Eq. 21, p. 14, cited in spectrum.cpp).
    w->enbw_bins = sw > 0.0 ? N * sw2 / (sw * sw) : 0.0;
    w->epoch = UINT64_MAX;
    w->target = s->avg_count;
    w->last_state = UINT32_MAX;
    return w;
}

// The line powers P_k = |Z_k|^2 / (sum w)^2, k = -half .. half (P[0] the lowest), of the n outputs counted from
// `start` since the reset, read from the ring, under the window w of length n, padded with zeros to N (plan Eq. 377).
// The transform of N complex points as two real ones: Z_k = A_k + i B_k for k = 0 .. N/2, Z_{N-k} = conj(A_k) +
// i conj(B_k), A and B the transforms of the real and the imaginary parts. The caller checks that the ring did not move
// under the copy.
static void transform(ZoomWork* w, const double* ring, uint64_t start, uint32_t n, const double* win, double wsum,
                      double* P) {
    const uint64_t mask = w->R - 1;
    for (uint32_t i = 0; i < n; ++i) {
        const double* s = ring + 2 * ((start + i) & mask);
        w->xr[i] = win[i] * s[0];
        w->xi[i] = win[i] * s[1];
    }
    for (uint32_t i = n; i < w->N; ++i) w->xr[i] = w->xi[i] = 0.0;
    fft_reald_forward(w->fft, w->xr, w->fr, w->fw);
    fft_reald_forward(w->fft, w->xi, w->fi, w->fw);
    // |Z_k|^2 / (sum w)^2: a component on line k of amplitude a (complex) reads |a|^2, the scaling of spectrum.cpp's
    // welch_power without the one-sided doubling, since a complex record has no mirrored half (plan Eq. 377).
    const double g = 1.0 / (wsum * wsum);
    const int32_t half = static_cast<int32_t>(w->half);
    for (int32_t k = -half; k <= half; ++k) {
        const uint32_t m = static_cast<uint32_t>(k < 0 ? -k : k);
        const double ar = w->fr[2 * m], ai = w->fr[2 * m + 1], br = w->fi[2 * m], bi = w->fi[2 * m + 1];
        // k >= 0: Z_k = A_k + i B_k = (ar + i ai) + i (br + i bi) = (ar - bi) + i (ai + br);
        // k < 0, line N - m: Z_{N-m} = conj(A_m) + i conj(B_m) = (ar - i ai) + i (br - i bi) = (ar + bi) + i (br - ai).
        const double zr = k >= 0 ? ar - bi : ar + bi, zi = k >= 0 ? ai + br : br - ai;
        P[k + half] = (zr * zr + zi * zi) * g;
    }
}

// dBFS in the power scaling of RES_SPECTRUM: 10 log10(2 P), so that a full-scale sine on a line reads 0 dBFS; -300 for
// no power.
// (The tap is z = sqrt(2) x exp(-i theta), plan Eq. 370 (lockin.cpp). A sine x = A cos(theta + phi) at the centre gives
// z = (A / sqrt(2)) (exp(i phi) + exp(-i (2 theta + phi))); the half-bands remove the second term, and the line at the
// centre reads P = |A / sqrt(2)|^2 = A^2 / 2, as welch_power reads a real sine. 2 P = A^2 is 1 for A = 1, a full-scale
// sine: 0 dBFS. The -300 dBFS for a line without power is a design choice, plan Section 99.12.)
static float db_of(double p) {
    return p > 0.0 ? static_cast<float>(10.0 * std::log10(2.0 * p)) : -300.0f;
}

// The newest rows that a result holds, the oldest of them first, and the units of the values.
static uint32_t rows_to_publish(const ZoomWork* w) {
    return std::min(w->rows_used, w->rows_publish);
}

// Publish a result in the zoom's slot (the worker's, or the processing thread's once the worker has stopped).
static void publish(Zoom* z, ZoomWork* w, uint32_t state, uint64_t first_out, uint64_t epoch) {
    ResultBuffer* b = results_begin(z->res, z->slot);
    float* v = results_values(b);
    const uint32_t L = w ? w->L : 0;
    const uint32_t held = w ? rows_to_publish(w) : 0;
    const float none = std::numeric_limits<float>::quiet_NaN();
    if (w) {
        if (w->count > 0) std::memcpy(v, w->avg_db, L * sizeof(float));
        else std::fill(v, v + L, none);
        if (w->prog_ok) std::memcpy(v + L, w->prog_db, L * sizeof(float));
        else std::fill(v + L, v + 2 * L, none);
        float* r = v + 2 * static_cast<size_t>(L);
        uint32_t* q = reinterpret_cast<uint32_t*>(r + static_cast<size_t>(held) * L);
        for (uint32_t i = 0; i < held; ++i) {  // the oldest of the newest `held` first
            const uint32_t slot = (w->rows_head + w->rows_cap - held + i) % w->rows_cap;
            std::memcpy(r + static_cast<size_t>(i) * L, w->rows + static_cast<size_t>(slot) * L, L * sizeof(float));
            q[2 * i] = static_cast<uint32_t>(w->row_q[slot]);
            q[2 * i + 1] = static_cast<uint32_t>(w->row_q[slot] >> 32);
        }
    }
    const uint32_t N = z->set.points, m = z->set.stages;
    const double fout = z->fs / static_cast<double>(uint64_t{1} << m), df = fout / N;
    // span: a record's N outputs cover N 2^m capture frames. Record q's first output lies at first_out + q span and
    // its last at first_out + (q + 1) span - 2^m; each output stands for the input tau frames earlier (zoom.h), and
    // end_index is one past the last, hence the - tau and + 1 below.
    const uint64_t tau = z->chain.tau, span = static_cast<uint64_t>(N) << m;
    b->kind = RES_ZOOM;
    b->channels = 1;
    b->points = w ? 2 * L + held * (L + 2) : 0;
    b->flags = (w && w->complete ? RESF_COMPLETE : 0u) | (w && w->held ? RESF_HELD : 0u);
    // the averaged records' span, as the input indices the outputs stand for (their own less tau)
    if (w && w->count > 0) {
        b->first_index = first_out + w->avg_first * span - tau;
        b->end_index = first_out + (w->avg_last + 1) * span - (uint64_t{1} << m) - tau + 1;
    } else {
        b->first_index = b->end_index = 0;
    }
    b->trigger_time = 0.0;
    b->x0 = -static_cast<double>(w ? w->half : 0) * df;
    b->dx = df;
    b->sample_rate = z->fs;
    b->segments = w ? w->count : 0;
    b->window = z->set.window;
    b->average = AVG_LINEAR;
    b->average_count = w ? w->target : 0;
    b->scaling = SCALE_POWER_DBFS;
    b->enbw_bins = w ? w->enbw_bins : 0.0;
    b->nfft = N;
    b->trigger_channel = 0;
    b->trace_frames = 0;
    b->cross_form = 0;
    b->cross_a = b->cross_b = 0;
    b->hop = N;
    // The records follow one another without overlap (hop = N), so each counts as one independent record.
    b->equivalent_segments = w ? static_cast<double>(w->count) : 0.0;
    ZoomResultInfo info = {};
    info.generation = z->generation;
    info.epoch = epoch;
    info.first_out = first_out;
    info.lost = z->lost.load(std::memory_order_relaxed);
    info.centre_hz = z->centre_hz.load(std::memory_order_relaxed);
    info.tag = z->tag.load(std::memory_order_relaxed);
    info.progress_enbw_hz = w && w->prog_ok ? w->prog_enbw_hz : 0.0;
    info.state = state;
    info.demod = z->set.demod;
    info.stages = m;
    info.lines = L;
    info.progress = w ? w->prog_n : 0;
    info.rows = held;
    info.records_per_row = w ? w->g : 1;
    info.flags = (w && w->avg_clipped ? 1u : 0u) | (w && w->prog_ok && w->prog_clipped ? 2u : 0u) |
                 (w && w->prog_ok ? 4u : 0u);
    info.tau = tau;
    // Byte 152 of the buffer header is where every result kind keeps its own information (results_layout.h, "RES_ZOOM
    // metadata at byte 152 of ResultBuffer", with static_assert(sizeof(ZoomResultInfo) == 96) "within the 104 bytes
    // from byte 152"; interfaces.md, Sections 30.2 and 40.1).
    std::memcpy(reinterpret_cast<uint8_t*>(b) + 152, &info, sizeof(info));
    results_publish(z->res, z->slot, b);
}

// A reset seen: every record, the average and the rows start again.
static void work_restart(ZoomWork* w, uint64_t epoch) {
    w->epoch = epoch;
    w->done = 0;
    w->count = 0;
    w->avg_first = w->avg_last = 0;
    w->complete = false;
    w->avg_clipped = false;
    w->gather = 0;
    w->rows_head = w->rows_used = 0;
    w->prog_ok = false;
    w->prog_n = 0;
    std::fill(w->sum, w->sum + w->L, 0.0);
    std::fill(w->acc, w->acc + w->L, 0.0);
}

static void average_clear(ZoomWork* w) {
    w->count = 0;
    w->avg_first = w->avg_last = 0;
    w->complete = false;
    w->avg_clipped = false;
    std::fill(w->sum, w->sum + w->L, 0.0);
}

// One pass of the worker: every record completed since the last pass into the average and the rows, then, when the
// update is due (or rows wait, or something changed), the record in progress, transformed again only if an output or a
// reset came since its last transform, and a result. Returns whether it published.
static bool worker_pass(Zoom* z, ZoomWork* w, bool update_due, bool rows_may_go) {
    const uint64_t e = z->epoch.load(std::memory_order_acquire);
    const uint64_t wr = z->written.load(std::memory_order_acquire);
    const uint64_t first_out = z->first_out.load(std::memory_order_relaxed);
    bool changed = false, new_rows = false;
    if (e != w->epoch) {
        work_restart(w, e);
        changed = true;
    }
    const uint32_t act = z->avg_action.exchange(0, std::memory_order_acq_rel);
    if (act == ZOOM_AVG_CLEAR + 1) {
        average_clear(w);
        changed = true;
    } else if (act == ZOOM_AVG_STOP + 1) {
        w->held = true;
        changed = true;
    } else if (act == ZOOM_AVG_CONTINUE + 1) {
        w->held = false;
        changed = true;
    }
    const uint32_t target = z->avg_count.load(std::memory_order_relaxed);
    if (target != w->target) {
        w->target = target;
        w->complete = target > 0 && w->count >= target;
        changed = true;
    }
    const uint32_t N = w->N, L = w->L;
    const uint64_t completed = wr / N;
    // records whose first output the writer has overwritten are lost; a row being gathered across them is dropped
    // (The ring holds the outputs wr - R .. wr - 1; record q starts at output q N, so it is whole while q N >= wr - R,
    // and the oldest whole record is q_min = ceil((wr - R) / N).)
    if (completed > w->done && wr > w->R) {
        const uint64_t q_min = (wr - w->R + N - 1) / N;
        if (w->done < q_min) {
            z->lost.fetch_add(q_min - w->done, std::memory_order_relaxed);
            w->done = q_min;
            w->gather = 0;
            std::fill(w->acc, w->acc + L, 0.0);
        }
    }
    while (w->done < completed) {
        const uint64_t q = w->done, start = q * N;
        transform(w, z->ring, start, N, w->win, w->win_sum, w->P);
        // The copy is checked after it is made, as a sequence lock is: the fence keeps the reads of the ring before
        // the loads of epoch and written below, and if the writer has since passed start + R, the copy may hold
        // newer outputs and is counted as lost.
        std::atomic_thread_fence(std::memory_order_acquire);
        if (z->epoch.load(std::memory_order_acquire) != e) return false;  // a reset meanwhile: the next pass restarts
        const uint64_t w2 = z->written.load(std::memory_order_acquire);
        ++w->done;
        if (w2 - start > w->R) {  // overwritten during the copy
            z->lost.fetch_add(1, std::memory_order_relaxed);
            w->gather = 0;
            std::fill(w->acc, w->acc + L, 0.0);
            continue;
        }
        const bool clipped = w->rec_clip[q % w->recs].load(std::memory_order_acquire) == q + 1;
        if (!w->held && !w->complete) {
            for (uint32_t k = 0; k < L; ++k) w->sum[k] += w->P[k];
            if (w->count == 0) w->avg_first = q;
            w->avg_last = q;
            ++w->count;
            w->avg_clipped = w->avg_clipped || clipped;
            w->complete = w->target > 0 && w->count >= w->target;
            const double inv = 1.0 / static_cast<double>(w->count);
            for (uint32_t k = 0; k < L; ++k) w->avg_db[k] = db_of(w->sum[k] * inv);
        }
        for (uint32_t k = 0; k < L; ++k) w->acc[k] += w->P[k];
        if (++w->gather == w->g) {
            float* row = w->rows + static_cast<size_t>(w->rows_head) * L;
            const double inv = 1.0 / w->g;
            for (uint32_t k = 0; k < L; ++k) row[k] = db_of(w->acc[k] * inv);
            w->row_q[w->rows_head] = q;
            w->rows_head = (w->rows_head + 1) % w->rows_cap;
            if (w->rows_used < w->rows_cap) ++w->rows_used;
            w->gather = 0;
            std::fill(w->acc, w->acc + L, 0.0);
            new_rows = true;
        }
        changed = true;
    }
    const uint32_t state = z->state.load(std::memory_order_relaxed);
    if (state != w->last_state || new_rows || changed) w->pending = true;
    // a result at the update rate, and within 50 ms of new records, rows or a change, so that the rows a result holds
    // (those of the last 2 s) always reach back to the previous result
    if (!update_due && !(w->pending && rows_may_go)) return false;
    // (The minimum of 16 outputs is a design choice, plan Section 99.12.)
    // the record in progress: the outputs since the last completed record, from 16 on. It is transformed again only
    // when an output or a reset came since its last transform (plan Section 99.14): at a large m an output comes far
    // more seldom than an update. Meanwhile its line powers stand and only its clipping mark is read again; a change of
    // window makes a new zoom, so the key need not hold the window.
    const uint64_t pstart = completed * N;
    const uint32_t n = static_cast<uint32_t>(wr - pstart);
    w->prog_n = n;
    if (w->prog_ok && w->prog_epoch == e && w->prog_start == pstart && w->prog_count == n) {
        w->prog_clipped = w->rec_clip[completed % w->recs].load(std::memory_order_acquire) == completed + 1;
    } else {
        w->prog_ok = false;
        if (n >= 16 && window_fill_d(z->set.window, n, w->winp)) {
            double s1 = 0.0, s2 = 0.0;
            for (uint32_t i = 0; i < n; ++i) {
                s1 += w->winp[i];
                s2 += w->winp[i] * w->winp[i];
            }
            if (s1 > 0.0) {
                transform(w, z->ring, pstart, n, w->winp, s1, w->P);
                z->progress_transforms.fetch_add(1, std::memory_order_relaxed);
                std::atomic_thread_fence(std::memory_order_acquire);
                const uint64_t w2 = z->written.load(std::memory_order_acquire);
                if (z->epoch.load(std::memory_order_acquire) == e && w2 - pstart <= w->R) {
                    for (uint32_t k = 0; k < L; ++k) w->prog_db[k] = db_of(w->P[k]);
                    const double fout = z->fs / static_cast<double>(uint64_t{1} << z->set.stages);
                    // The window spans n outputs, so its noise bandwidth is NENBW(n) = n s2 / s1^2 bins of
                    // f_out / n each ([H] Eqs. 21 and 22, cited in spectrum.cpp), whatever the zero padding to N.
                    w->prog_enbw_hz = n * s2 / (s1 * s1) * fout / n;
                    w->prog_clipped =
                        w->rec_clip[completed % w->recs].load(std::memory_order_acquire) == completed + 1;
                    w->prog_ok = true;
                    w->prog_epoch = e;
                    w->prog_start = pstart;
                    w->prog_count = n;
                }
            }
        }
    }
    w->last_state = state;
    w->pending = false;
    publish(z, w, state, first_out, e);
    return true;
}

static void worker_main(Zoom* z) {
    using clock = std::chrono::steady_clock;
    ZoomWork* w = z->w;
    auto next_update = clock::now();
    auto last_publish = clock::now() - std::chrono::seconds(1);
    std::unique_lock<std::mutex> lk(z->mu);
    while (!z->quit) {
        const auto now = clock::now();
        // The worker wakes at most 50 ms apart (a design choice, plan Section 99.10 and interfaces.md, Section 40.1),
        // which the ring's quarter-second margin covers five times over (ring_size).
        const auto until = std::min(next_update, now + std::chrono::milliseconds(50));
        z->cv.wait_until(lk, until, [z] { return z->quit || z->wake; });
        if (z->quit) break;
        const bool woken = z->wake;
        z->wake = false;
        lk.unlock();
        const auto t = clock::now();
        const bool due = t >= next_update || woken;
        const bool may = t - last_publish >= std::chrono::milliseconds(50);
        if (worker_pass(z, w, due, may)) last_publish = t;
        if (t >= next_update) {
            const double rate = z->rate_hz.load(std::memory_order_relaxed);
            const auto period = std::chrono::duration_cast<clock::duration>(std::chrono::duration<double>(1.0 / rate));
            next_update += period;
            if (next_update <= t) next_update = t + period;  // fallen behind: the schedule starts again from now
        }
        lk.lock();
    }
}

// ---- the zoom ---------------------------------------------------------------------------------------------------------

// The ring: at least 2 N outputs, and N more than a quarter of a second of outputs (0.25 fout), rounded up to a power
// of two so that an index is reduced by a mask (zoom.h; plan Section 99.10). 0.25 s is a design choice, five of the
// worker's 50 ms wakes.
static uint32_t ring_size(uint32_t N, double fout) {
    const double need = std::max(2.0 * N, N + std::ceil(0.25 * fout));
    uint32_t r = 1;
    while (r < need) r <<= 1;
    return r;
}

static void zoom_free_all(Zoom* z) {
    zoom_chain_free(&z->chain);
    std::free(z->tapbuf);
    std::free(z->turned);
    std::free(z->ring);
    work_free(z->w);
    z->w = nullptr;
}

Zoom* zoom_create(const ZoomSettings* s, double fs, void* res, uint32_t slot, LockinBank* bank, uint64_t generation) {
    if (zoom_settings_problem(s, fs)) return nullptr;
    Zoom* z = new (std::nothrow) Zoom();
    if (!z) return nullptr;
    z->set = *s;
    z->generation = generation;
    z->fs = fs;
    z->res = res;
    z->slot = slot;
    const double fout = fs / static_cast<double>(uint64_t{1} << s->stages);
    z->R = ring_size(s->points, fout);
    z->tapbuf = static_cast<double*>(std::calloc(2 * static_cast<size_t>(kZoomChunk), sizeof(double)));
    z->turned = static_cast<double*>(std::calloc(2 * static_cast<size_t>(kZoomChunk), sizeof(double)));
    z->ring = static_cast<double*>(std::calloc(2 * static_cast<size_t>(z->R), sizeof(double)));
    const bool chain = zoom_chain_init(&z->chain, s->stages, kZoomChunk);
    z->w = chain ? work_create(s, fs, z->R) : nullptr;
    if (!z->tapbuf || !z->turned || !z->ring || !chain || !z->w) {
        zoom_free_all(z);
        delete z;
        return nullptr;
    }
    z->state.store(ZOOM_SETTLING, std::memory_order_relaxed);
    z->rate_hz.store(s->rate_hz, std::memory_order_relaxed);
    z->tag.store(s->tag, std::memory_order_relaxed);
    z->avg_count.store(s->avg_count, std::memory_order_relaxed);
    bank->tap.demod = static_cast<int32_t>(s->demod);
    bank->tap.buf = z->tapbuf;
    bank->tap.cap = kZoomChunk;
    bank->tap.n = 0;
    z->worker = std::thread(worker_main, z);
    return z;
}

void zoom_destroy(Zoom* z, LockinBank* bank, bool publish_off) {
    if (!z) return;
    {
        std::lock_guard<std::mutex> g(z->mu);
        z->quit = true;
    }
    z->cv.notify_all();
    if (z->worker.joinable()) z->worker.join();
    if (bank) {
        bank->tap.demod = -1;
        bank->tap.buf = nullptr;
        bank->tap.cap = 0;
        bank->tap.n = 0;
        bank->tap.active = false;
    }
    if (publish_off) {  // the worker has stopped: the processing thread is the slot's writer again
        ZoomWork* keep = z->w;
        z->w = nullptr;
        z->centre_hz.store(0.0, std::memory_order_relaxed);
        publish(z, nullptr, ZOOM_OFF, 0, z->epoch.load(std::memory_order_relaxed));
        z->w = keep;
    }
    zoom_free_all(z);
    delete z;
}

static void wake_worker(Zoom* z) {
    {
        std::lock_guard<std::mutex> g(z->mu);
        z->wake = true;
    }
    z->cv.notify_all();
}

void zoom_update(Zoom* z, const ZoomSettings* s) {
    z->set.rate_hz = s->rate_hz;
    z->set.avg_count = s->avg_count;
    z->set.tag = s->tag;
    z->rate_hz.store(s->rate_hz, std::memory_order_relaxed);
    z->avg_count.store(s->avg_count, std::memory_order_relaxed);
    z->tag.store(s->tag, std::memory_order_relaxed);
    wake_worker(z);
}

void zoom_average(Zoom* z, ZoomAverageAction a) {
    z->avg_action.store(static_cast<uint32_t>(a) + 1, std::memory_order_release);
    wake_worker(z);
}

// A reset at capture index `first`: the stages cleared, the outputs of the first 2 tau frames to be dropped, and the
// worker told by a new epoch; the reference's marks as they are now.
static void do_reset(Zoom* z, const LockinBank* k, uint64_t first) {
    zoom_chain_reset(&z->chain);
    // 2 tau = sum_j (L_j - 1) 2^j frames is the chain's whole impulse response (plan Eq. 375): an output at or past
    // first + 2 tau depends on no input from before the reset, when the stages held zeros.
    z->valid_from = first + 2 * z->chain.tau;
    z->counting = false;
    z->w_local = 0;
    z->missing = false;
    z->clip_from = z->clip_until = 0;
    for (uint32_t i = 0; i < z->w->recs; ++i) z->w->rec_clip[i].store(0, std::memory_order_relaxed);
    z->written.store(0, std::memory_order_relaxed);
    z->epoch.fetch_add(1, std::memory_order_release);
    z->ref_reset = k->tap.reset_index;
    z->ref_offset = k->tap.offset_phase;
    z->ref_delta = k->delta;
    z->state.store(ZOOM_SETTLING, std::memory_order_relaxed);
}

// A run of frames with a reference into the chain; its outputs at or after valid_from counted into the ring.
static void feed_run(Zoom* z, const double* zin, uint64_t first, uint32_t n) {
    uint64_t idx0 = 0;
    const uint32_t q = zoom_chain_feed(&z->chain, zin, first, n, &idx0);
    const uint64_t step = uint64_t{1} << z->chain.m, mask = z->R - 1;
    const uint32_t N = z->set.points;
    uint64_t w = z->w_local;
    for (uint32_t i = 0; i < q; ++i) {
        const uint64_t idx = idx0 + i * step;
        if (idx < z->valid_from) continue;
        if (!z->counting) {
            z->counting = true;
            z->first_out.store(idx, std::memory_order_relaxed);
            z->state.store(ZOOM_RUNNING, std::memory_order_relaxed);
        }
        if (z->clip_until != 0 && idx >= z->clip_from && idx <= z->clip_until) {
            const uint64_t rec = w / N;
            z->w->rec_clip[rec % z->w->recs].store(rec + 1, std::memory_order_release);
        }
        double* r = z->ring + 2 * (w & mask);
        r[0] = z->chain.out[2 * i];
        r[1] = z->chain.out[2 * i + 1];
        ++w;
    }
    z->w_local = w;
    z->written.store(w, std::memory_order_release);
}

void zoom_feed(Zoom* z, const LockinBank* k) {
    const auto t0 = std::chrono::steady_clock::now();
    const LockinTap* t = &k->tap;
    const uint32_t j = z->set.demod;
    if (!t->active) {  // the demodulator is off: wait for it, from a reset
        z->have_prev = false;
        z->state.store(ZOOM_DEMOD_OFF, std::memory_order_relaxed);
        return;
    }
    const Demodulator* d = &k->d[j];
    const double fz = lockin_ref_hz(k, j);
    z->centre_hz.store(fz, std::memory_order_relaxed);
    char why[160];
    if (zoom_band_problem(fz, z->fs, z->set.stages, why, sizeof(why))) {
        z->have_prev = false;
        z->state.store(ZOOM_OUT_OF_BAND, std::memory_order_relaxed);
        return;
    }
    if (t->n == 0) {  // nothing written (more frames than the tap holds): what follows starts again
        z->have_prev = false;
        return;
    }
    const bool reset = !z->have_prev || t->first != z->next_index || t->reset_index != z->ref_reset ||
                       (d->cfg.ref == REF_GENERATOR && k->delta != z->ref_delta);
    if (reset) do_reset(z, k, t->first);
    z->next_index = t->first + t->n;
    z->have_prev = true;
    // a clipped input sample in this piece (the demodulator's overload_last, 1 + its index) marks the records of the
    // outputs it reaches, from the piece's first frame (a conservative start) to its index + 2 tau
    if (d->overload_last != 0 && d->overload_last > t->first && d->overload_last <= t->first + t->n) {
        const uint64_t until = d->overload_last - 1 + 2 * z->chain.tau;
        if (z->clip_until == 0 || t->first > z->clip_until) z->clip_from = t->first;
        z->clip_until = until;
    }
    // a phase offset set since the reset turns the product; turned back by the difference (zoom.h)
    // The tap is z = sqrt(2) x exp(-i theta) with theta = h P - offset_phase (lockin.cpp, the product written into
    // tap->buf), so z carries exp(+i offset_phase): an offset changed from ref to cur multiplies z by
    // exp(i (cur - ref)), and multiplying by exp(i (ref - cur)) undoes it. The difference of the 64-bit phase words,
    // taken as a signed 64-bit integer, is the shorter turn, in [-pi, pi), scaled by 2 pi / 2^64.
    const double* zin = t->buf;
    const uint32_t n = static_cast<uint32_t>(t->n);
    if (t->offset_phase != z->ref_offset) {
        const double ang = 2.0 * kPi * static_cast<double>(static_cast<int64_t>(z->ref_offset - t->offset_phase)) /
                           kTwoTo64d;
        const double c = std::cos(ang), s = std::sin(ang);
        for (uint32_t i = 0; i < n; ++i) {
            const double re = zin[2 * i], im = zin[2 * i + 1];
            z->turned[2 * i] = re * c - im * s;
            z->turned[2 * i + 1] = re * s + im * c;
        }
        zin = z->turned;
    }
    // runs of frames with a reference; a frame without one (NaN) ends the run, and the next frame with one resets
    uint32_t i = 0;
    while (i < n) {
        if (std::isnan(zin[2 * i])) {
            z->missing = true;
            z->state.store(ZOOM_NO_REFERENCE, std::memory_order_relaxed);
            ++i;
            continue;
        }
        if (z->missing) do_reset(z, k, t->first + i);
        uint32_t e = i + 1;
        while (e < n && !std::isnan(zin[2 * e])) ++e;
        feed_run(z, zin + 2 * i, t->first + i, e - i);
        i = e;
    }
    const uint64_t ns = static_cast<uint64_t>(
        std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now() - t0).count());
    if (ns > z->stall_worst_ns) z->stall_worst_ns = ns;
    if (ns > kZoomStallNs) ++z->stall_count;
}

uint64_t zoom_take_lost(Zoom* z) {
    const uint64_t now = z->lost.load(std::memory_order_relaxed);
    const uint64_t before = z->lost_logged.exchange(now, std::memory_order_relaxed);
    return now - before;
}

uint64_t zoom_take_stall(Zoom* z, uint64_t* count) {
    const uint64_t worst = z->stall_worst_ns;
    if (count) *count = z->stall_count;
    z->stall_worst_ns = 0;
    z->stall_count = 0;
    return worst;
}
