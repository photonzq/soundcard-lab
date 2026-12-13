// The offset's estimation (delta_est.h): a port of frontend/scm_client/delta.py.
#include "delta_est.h"

#include <algorithm>
#include <atomic>
#include <cmath>
#include <limits>

#include "engine_link.h"
#include "fft.h"

std::vector<BlockRecord> delta_recent_records(StreamMap* s, size_t n) {
    std::vector<BlockRecord> recs;
    const BlockRing& b = s->v.blocks;
    const uint64_t cap = b.capacity;
    const uint64_t c1 = b.count->load(std::memory_order_acquire);
    uint64_t limit = std::min<uint64_t>(std::min<uint64_t>(c1, cap - 1), n);
    if (limit == 0) return recs;
    recs.resize(static_cast<size_t>(limit));
    for (uint64_t j = 0; j < limit; ++j) recs[static_cast<size_t>(j)] = b.recs[(c1 - 1 - j) & (cap - 1)];
    std::atomic_thread_fence(std::memory_order_acquire);
    const uint64_t c2 = b.count->load(std::memory_order_relaxed);
    const uint64_t oldest = c2 + 1 > cap ? c2 + 1 - cap : 0;
    // recs[j] has sequence number c1 - 1 - j: those older than the oldest that cannot have been overwritten go
    const uint64_t keep = c1 > oldest ? std::min<uint64_t>(limit, c1 - oldest) : 0;
    recs.resize(static_cast<size_t>(keep));
    return recs;
}

bool delta_coarse_from_records(const std::vector<BlockRecord>& out_recs, const std::vector<BlockRecord>& in_recs,
                               double rate, double* coarse) {
    // USB packet timing makes any single pair noisy. Extrapolate each position
    // to one common instant, then take the median on each side. Subtract times
    // before scaling to keep precision even after a long system uptime.
    double epoch = 0;
    auto position = [&](const std::vector<BlockRecord>& records, bool capture) {
        std::vector<double> positions;
        for (const auto& r : records) {
            if (!r.qpc_100ns || !r.frames || (r.flags & (BLK_GAP | BLK_TIMESTAMP_ERROR))) continue;
            if (!epoch) epoch = static_cast<double>(r.qpc_100ns);
            const double dt = (epoch - static_cast<double>(r.qpc_100ns)) * 1e-7;
            positions.push_back(static_cast<double>(capture ? r.first_index : r.device_position) + dt * rate);
        }
        if (positions.empty()) return std::numeric_limits<double>::quiet_NaN();
        std::sort(positions.begin(), positions.end());
        const size_t m = positions.size();
        return (positions[(m - 1) / 2] + positions[m / 2]) / 2;
    };
    const double output = position(out_recs, false);
    const double input = position(in_recs, true);
    if (!std::isfinite(input) || !std::isfinite(output)) return false;
    *coarse = input - output;
    return true;
}

bool delta_coarse_offset(StreamMap* out_stream, StreamMap* in_stream, double rate, double* coarse) {
    return delta_coarse_from_records(delta_recent_records(out_stream), delta_recent_records(in_stream), rate, coarse);
}

bool delta_output_queue_from_records(const std::vector<BlockRecord>& out_recs, double rate, double* t_q) {
    std::vector<int64_t> q;
    for (const BlockRecord& r : out_recs)
        if (r.qpc_100ns != 0 && r.frames > 0 && !(r.flags & (BLK_GAP | BLK_TIMESTAMP_ERROR)))
            q.push_back(static_cast<int64_t>(r.first_index) - static_cast<int64_t>(r.device_position));
    if (q.empty()) return false;
    std::sort(q.begin(), q.end());
    const size_t m = q.size();
    // NumPy's median: the middle value, or the mean of the two middle values (as doubles)
    const double med = (m % 2 == 1) ? static_cast<double>(q[m / 2])
                                    : (static_cast<double>(q[m / 2 - 1]) + static_cast<double>(q[m / 2])) / 2.0;
    *t_q = med / rate;
    return true;
}

bool delta_output_queue(StreamMap* out_stream, double rate, double* t_q) {
    return delta_output_queue_from_records(delta_recent_records(out_stream), rate, t_q);
}

void delta_loop_estimate(double t_q, double t_x, double* loop_s, double* crossover_hz, double polls, double margin_deg) {
    // The integrator contributes -90 degrees. A pure delay T contributes -360 f T degrees, so the
    // remaining phase margin is 90 - 360 f T before counting any additional filter phase.
    const double t = t_q + t_x + polls;
    *loop_s = t;
    *crossover_hz = (90.0 - margin_deg) / (360.0 * t);
}

bool delta_correlate(const double* x, size_t nx, const double* y, size_t ny, int64_t min_lag, int64_t max_lag,
                     int64_t guard, XcorrResult* out) {
    if (nx == 0 || ny == 0) return false;
    // Zero-padding separates the positive and negative lags. The inverse of conj(X) Y then gives
    // r[l] = sum_m x[m] y[m+l], so a delayed capture produces a positive peak lag.
    size_t n = 1;
    while (n < nx + ny) n <<= 1;
    const int64_t lo = std::max<int64_t>(min_lag, -(static_cast<int64_t>(nx) - 1));
    const int64_t hi = std::min<int64_t>(max_lag, static_cast<int64_t>(ny) - 1);
    if (lo > hi) return false;
    FftRealD* plan = fft_reald_create(static_cast<uint32_t>(n));
    if (plan == nullptr) return false;
    std::vector<double> buf(n, 0.0), work(n), X(2 * (n / 2 + 1)), Y(2 * (n / 2 + 1));
    std::copy(x, x + nx, buf.begin());
    fft_reald_forward(plan, buf.data(), X.data(), work.data());
    std::fill(buf.begin(), buf.end(), 0.0);
    std::copy(y, y + ny, buf.begin());
    fft_reald_forward(plan, buf.data(), Y.data(), work.data());
    const size_t nb = n / 2 + 1;
    std::vector<std::complex<double>> S(nb);
    std::vector<double> half(2 * nb);
    for (size_t k = 0; k < nb; ++k) {
        S[k] = std::conj(std::complex<double>(X[2 * k], X[2 * k + 1])) * std::complex<double>(Y[2 * k], Y[2 * k + 1]);
        half[2 * k] = S[k].real();
        half[2 * k + 1] = S[k].imag();
    }
    std::vector<double> r(n);
    fft_reald_inverse(plan, half.data(), r.data());
    fft_reald_destroy(plan);

    const size_t nl = static_cast<size_t>(hi - lo + 1);
    std::vector<double> vals(nl);
    for (size_t i = 0; i < nl; ++i) {
        int64_t l = lo + static_cast<int64_t>(i);
        int64_t idx = l % static_cast<int64_t>(n);
        if (idx < 0) idx += static_cast<int64_t>(n);
        vals[i] = r[static_cast<size_t>(idx)];
    }
    size_t j = 0;
    for (size_t i = 1; i < nl; ++i)
        if (std::fabs(vals[i]) > std::fabs(vals[j])) j = i;
    const int64_t best = lo + static_cast<int64_t>(j);
    const double peak = vals[j];
    const bool inverted = peak < 0;
    double frac = 0.0;
    if (j > 0 && j < nl - 1) {
        const double sgn = inverted ? -1.0 : 1.0;
        const double a = sgn * vals[j - 1], b = sgn * peak, c = sgn * vals[j + 1];
        const double den = a - 2.0 * b + c;
        if (den < 0.0) frac = 0.5 * (a - c) / den;
    }
    double slope = 0.0;
    if (delta_phase_slope_fraction(S, best, n, 0.1, &slope, inverted)) frac = slope;
    double ey = 0.0, ex = 0.0;
    for (size_t m = 0; m < nx; ++m) {
        const int64_t jj = static_cast<int64_t>(m) + best;
        if (jj >= 0 && jj < static_cast<int64_t>(ny)) ey += y[jj] * y[jj];
        ex += x[m] * x[m];
    }
    const double quality = ex > 0 && ey > 0 ? std::fabs(peak) / std::sqrt(ex * ey) : 0.0;
    double second = 0.0;
    int64_t second_lag = best;
    bool any_away = false;
    size_t ja = 0;
    for (size_t i = 0; i < nl; ++i) {
        const int64_t l = lo + static_cast<int64_t>(i);
        if (std::llabs(l - best) <= guard) continue;
        if (!any_away || std::fabs(vals[i]) > std::fabs(vals[ja])) ja = i;
        any_away = true;
    }
    if (any_away) {
        second = std::fabs(vals[ja]);
        second_lag = lo + static_cast<int64_t>(ja);
    }
    out->lag = static_cast<double>(best) + frac;
    out->peak = peak;
    out->quality = quality;
    out->ratio = !(quality > 0) ? 0.0 :
                 second > 0 ? std::fabs(peak) / second : std::numeric_limits<double>::infinity();
    out->next_from_peak = second_lag - best;
    out->at_edge = j == 0 || j == nl - 1;
    out->delta = 0.0;
    return true;
}

bool delta_fine_offset(StreamMap* out_stream, StreamMap* in_stream, uint32_t out_channel, uint32_t in_channel,
                       int64_t start, int64_t frames, double coarse, int64_t window, int64_t guard, XcorrResult* out) {
    const int64_t a = start + frames / 4, n = frames / 2;
    std::vector<float> xs, ys;
    const bool have_x = a >= 0 && stream_copy_range(out_stream, static_cast<uint64_t>(a), static_cast<uint64_t>(a + n), &xs);
    // Python's int(round(coarse)): to the nearest integer, halves to the even one
    // Soon after a reopen the left side of the search can predate the stream.
    // Clip only that side. The burst itself can already be fully recorded.
    const int64_t center = a + static_cast<int64_t>(std::nearbyint(coarse));
    const int64_t frm = std::max<int64_t>(0, center - window);
    const int64_t last = center + window - frm;
    if (!have_x || last < 1) return false;
    if (!stream_copy_range(in_stream, static_cast<uint64_t>(frm), static_cast<uint64_t>(frm + n + last), &ys))
        return false;
    const uint32_t cho = out_stream->channels, chi = in_stream->channels;
    if (out_channel >= cho || in_channel >= chi) return false;
    std::vector<double> x(static_cast<size_t>(n)), y(static_cast<size_t>(n + last));
    for (size_t i = 0; i < x.size(); ++i) x[i] = xs[i * cho + out_channel];
    for (size_t i = 0; i < y.size(); ++i) y[i] = ys[i * chi + in_channel];
    if (!delta_correlate(x.data(), x.size(), y.data(), y.size(), 0, last, guard, out)) return false;
    out->delta = static_cast<double>(frm) + out->lag - static_cast<double>(a);
    return true;
}
