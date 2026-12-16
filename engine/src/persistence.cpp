// The scope's persistence: see persistence.h and notes/framework/interfaces.md, Section 24.
#include "persistence.h"
#include "vector_kernels.h"

#include <algorithm>
#include <climits>
#include <cmath>
#include <cstdlib>
#include <cstring>

namespace {

// The weight's exponent at which the buffer is rescaled: exp(600) = 3.8e260, far inside a double's range, and the sum of
// a whole history of such weights stays below 1e300 for any length of at least one record.
constexpr double kRescaleExponent = 600.0;

double lambda_of(const PersistConfig* c) { return c->length > 0.0 ? std::log(255.0) / c->length : 0.0; }

// Hits only grow between uniform rescalings, so we know the exact peak without a second
// full-image scan. Record a conservative row range to avoid reading empty margins.
inline void include_rows(PersistExtent* extent, uint32_t first, uint32_t end) {
    extent->first = std::min(extent->first, first);
    extent->end = std::max(extent->end, end);
}

inline void hit(Persist* p, double* buf, PersistExtent* extent, int32_t row, int32_t col, double w) {
    if (row < 0 || col < 0 || row >= static_cast<int32_t>(p->cfg.height) || col >= static_cast<int32_t>(p->cfg.width))
        return;
    const double v = buf[static_cast<uint64_t>(row) * p->cfg.width + static_cast<uint32_t>(col)] += w;
    include_rows(extent, row, row + 1);
    if (v > extent->peak) extent->peak = v;
}

// Per record: the span of rows each column's line crosses, then one weight per pixel of every span.
void add_per_record(Persist* p, double* buf, PersistExtent* extent, const double* xs, const double* ys, uint64_t n, double w) {
    const int32_t W = static_cast<int32_t>(p->cfg.width), H = static_cast<int32_t>(p->cfg.height);
    for (int32_t c = 0; c < W; ++c) {
        p->lo[c] = INT32_MAX;
        p->hi[c] = INT32_MIN;
    }
    auto mark = [&](int32_t c, double y1, double y2) {
        if (c < 0 || c >= W) return;
        const int32_t r1 = static_cast<int32_t>(std::floor(y1 < y2 ? y1 : y2));
        const int32_t r2 = static_cast<int32_t>(std::floor(y1 < y2 ? y2 : y1));
        if (r1 < p->lo[c]) p->lo[c] = r1;
        if (r2 > p->hi[c]) p->hi[c] = r2;
    };
    if (n == 1) mark(static_cast<int32_t>(std::floor(xs[0])), ys[0], ys[0]);
    for (uint64_t j = 1; j < n; ++j) {
        const double xa = xs[j - 1], ya = ys[j - 1], xb = xs[j], yb = ys[j];
        const int32_t ca = static_cast<int32_t>(std::floor(xa)), cb = static_cast<int32_t>(std::floor(xb));
        if (cb < 0 || ca >= W) continue;
        const int32_t c0 = ca < 0 ? 0 : ca, c1 = cb > W - 1 ? W - 1 : cb;
        for (int32_t c = c0; c <= c1; ++c) {
            // the line's levels where it enters and leaves column c
            const double xl = xa > c ? xa : static_cast<double>(c), xr = xb < c + 1 ? xb : static_cast<double>(c + 1);
            const double dx = xb - xa;
            const double yl = dx > 0.0 ? ya + (yb - ya) * (xl - xa) / dx : ya;
            const double yr = dx > 0.0 ? ya + (yb - ya) * (xr - xa) / dx : yb;
            mark(c, yl, yr);
        }
    }
    double m = extent->peak;
    for (int32_t c = 0; c < W; ++c) {
        int32_t lo = p->lo[c], hi = p->hi[c];
        if (lo > hi || hi < 0 || lo > H - 1) continue;  // no line in this column, or all of it outside the levels
        if (lo < 0) lo = 0;
        if (hi > H - 1) hi = H - 1;
        include_rows(extent, lo, hi + 1);
        for (int32_t r = lo; r <= hi; ++r) {
            const double v = buf[static_cast<uint64_t>(r) * W + c] += w;
            m = v > m ? v : m;
        }
    }
    extent->peak = m;
}

// The parameter range [*t0, *t1] of the line x = a + d t, 0 <= t <= 1, that lies in [0, size); false if none.
bool clip_axis(double a, double d, double size, double* t0, double* t1) {
    if (d == 0.0) return a >= 0.0 && a < size;
    double ta = (0.0 - a) / d, tb = (size - a) / d;
    if (ta > tb) std::swap(ta, tb);
    if (ta > *t0) *t0 = ta;
    if (tb < *t1) *t1 = tb;
    return *t0 < *t1;
}

// Per sample: the interval from sample a to sample b adds w in all, each pixel the share of the interval's time that
// its straight line spends in the pixel. The time runs linearly along the line, so a pixel's share is the parameter
// range t (0 at a, 1 at b) that the line spends in it: the line is walked from one pixel border to the next, after
// being clipped to the picture, so that a line far outside the levels costs nothing.
void add_interval(Persist* p, double* buf, PersistExtent* extent, double xa, double ya, double xb, double yb, double w) {
    const double dx = xb - xa, dy = yb - ya;
    double t0 = 0.0, t1 = 1.0;
    if (!clip_axis(xa, dx, p->cfg.width, &t0, &t1) || !clip_axis(ya, dy, p->cfg.height, &t0, &t1)) return;
    const int sx = dx > 0.0 ? 1 : (dx < 0.0 ? -1 : 0), sy = dy > 0.0 ? 1 : (dy < 0.0 ? -1 : 0);
    const double px = xa + dx * t0, py = ya + dy * t0;
    int32_t cx = static_cast<int32_t>(std::floor(px)), cy = static_cast<int32_t>(std::floor(py));
    if (sx < 0 && px == cx) --cx;  // on a border and moving down: the pixel below it
    if (sy < 0 && py == cy) --cy;
    const double inf = 1e300;
    const double step_x = sx != 0 ? 1.0 / std::fabs(dx) : inf, step_y = sy != 0 ? 1.0 / std::fabs(dy) : inf;
    double next_x = sx > 0 ? (cx + 1 - xa) / dx : (sx < 0 ? (cx - xa) / dx : inf);
    double next_y = sy > 0 ? (cy + 1 - ya) / dy : (sy < 0 ? (cy - ya) / dy : inf);
    // At most one step per column and row the clipped line crosses, and a few more for rounding at the ends.
    int64_t guard = static_cast<int64_t>(std::fabs(dx * (t1 - t0)) + std::fabs(dy * (t1 - t0))) + 4;
    double t = t0;
    while (guard-- > 0) {
        const double tn = std::min(std::min(next_x, next_y), t1);
        if (tn > t) hit(p, buf, extent, cy, cx, w * (tn - t));
        if (tn >= t1) break;
        t = tn;
        if (next_x <= next_y) {
            cx += sx;
            next_x += step_x;
        } else {
            cy += sy;
            next_y += step_y;
        }
    }
}

void add_per_sample(Persist* p, double* buf, PersistExtent* extent, const double* xs, const double* ys, uint64_t n, double w) {
    if (n == 1) hit(p, buf, extent, static_cast<int32_t>(std::floor(ys[0])), static_cast<int32_t>(std::floor(xs[0])), w);
    for (uint64_t j = 1; j < n; ++j) add_interval(p, buf, extent, xs[j - 1], ys[j - 1], xs[j], ys[j], w);
}

}  // namespace

bool persist_set(Persist* p, const PersistConfig* cfg, uint32_t stream_channels) {
    if (cfg->width < kPersistMinSize || cfg->width > kPersistMaxWidth || cfg->width % 4 != 0 ||
        cfg->height < kPersistMinSize || cfg->height > kPersistMaxHeight || !std::isfinite(cfg->length))
        return false;
    const bool xy = (cfg->flags & PERSIST_XY) != 0;
    // an X-Y picture is one picture of two of the stream's channels, its range along x and its range along y
    const uint32_t ch = xy ? (stream_channels > 0 ? 1u : 0u)
                           : (stream_channels < kPersistMaxChannels ? stream_channels : kPersistMaxChannels);
    if (ch == 0) return false;
    if (xy && (cfg->x_channel >= stream_channels || cfg->y_channel >= stream_channels || !(cfg->x_min < cfg->x_max) ||
               !std::isfinite(cfg->x_min) || !std::isfinite(cfg->x_max)))
        return false;
    for (uint32_t c = 0; c < ch; ++c)
        if (!(cfg->y_min[c] < cfg->y_max[c]) || !std::isfinite(cfg->y_min[c]) || !std::isfinite(cfg->y_max[c]))
            return false;
    const uint64_t need = static_cast<uint64_t>(cfg->width) * cfg->height * ch;
    if (need > p->capacity || p->hits == nullptr) {
        double* h = static_cast<double*>(std::realloc(p->hits, sizeof(double) * need));
        if (!h) return false;
        p->hits = h;
        p->capacity = need;
    }
    if (!p->lo) {
        p->lo = static_cast<int32_t*>(std::malloc(sizeof(int32_t) * kPersistMaxWidth));
        p->hi = static_cast<int32_t*>(std::malloc(sizeof(int32_t) * kPersistMaxWidth));
        if (!p->lo || !p->hi) return false;
    }
    // the trigger times for persist_held, with a length in seconds on the scope
    if ((cfg->flags & PERSIST_SECONDS) && !xy && !p->times) {
        p->times = static_cast<double*>(std::malloc(sizeof(double) * kPersistHeldTimes));
        if (!p->times) return false;
    }
    p->cfg = *cfg;
    p->channels = ch;
    p->lambda = lambda_of(cfg);
    persist_clear(p);
    return true;
}

void persist_clear(Persist* p) {
    if (p->hits) {
        const uint64_t px = static_cast<uint64_t>(p->cfg.width) * p->cfg.height;
        std::memset(p->hits, 0, sizeof(double) * px * p->channels);
    }
    for (auto& extent : p->extent) extent = {0.0, p->cfg.height, 0};
    p->have_u0 = false;
    p->u0 = p->last_u = 0.0;
    p->records = p->skipped = 0;
    p->last_end = 0;
    p->xy_have_last = false;
    p->xy_span_at = p->xy_spans = 0;
    p->times_at = p->times_n = 0;
    p->times_lost = false;
    p->times_lost_u = 0.0;
    ++p->generation;
}

void persist_free(Persist* p) {
    std::free(p->hits);
    std::free(p->coords);
    std::free(p->lo);
    std::free(p->hi);
    std::free(p->times);
    std::memset(p, 0, sizeof(*p));
}

// PERSIST_SECONDS on the scope: the trigger time u (s) of a trace just counted, for persist_held. The times at or
// before u - length are dropped; a time below the newest (a stream counted afresh) starts the ring again; with the ring
// full the oldest is overwritten and remembered as lost.
static void held_time_add(Persist* p, double u) {
    constexpr uint32_t cap = kPersistHeldTimes;
    if (p->times_n > 0 && u < p->times[(p->times_at + p->times_n - 1) % cap]) {
        p->times_n = 0;
        p->times_lost = false;
    }
    const double lo = u - p->cfg.length;
    while (p->times_n > 0 && p->times[p->times_at] <= lo) {
        p->times_at = (p->times_at + 1) % cap;
        --p->times_n;
    }
    if (p->times_lost && p->times_lost_u <= lo) p->times_lost = false;
    if (p->times_n == cap) {
        p->times_lost = true;
        p->times_lost_u = p->times[p->times_at];
        p->times_at = (p->times_at + 1) % cap;
        --p->times_n;
    }
    p->times[(p->times_at + p->times_n) % cap] = u;
    ++p->times_n;
}

bool persist_add(Persist* p, const float* frames, uint32_t stride, uint64_t first_index, uint64_t n, double trigger_time,
                 uint64_t pre_frames, uint64_t span, double fs) {
    if (!p->hits || n == 0 || span == 0) return false;
    if (first_index < p->last_end) {  // it overlaps the trace counted before it
        ++p->skipped;
        return false;
    }
    // Grow only on a longer trace, before changing any weights. The two arrays are shared by the channels.
    if (n > p->coord_frames) {
        if (n > SIZE_MAX / (2 * sizeof(double))) return false;
        auto* coords = static_cast<double*>(std::realloc(p->coords, 2 * sizeof(double) * n));
        if (!coords) return false;
        p->coords = coords;
        p->coord_frames = n;
    }
    const double u = (p->cfg.flags & PERSIST_SECONDS) ? trigger_time / fs : static_cast<double>(p->records);
    if (!p->have_u0) {
        p->u0 = u;
        p->have_u0 = true;
    }
    double e = p->lambda * (u - p->u0);
    const uint64_t px = static_cast<uint64_t>(p->cfg.width) * p->cfg.height;
    if (e > kRescaleExponent) {  // rescale every hit to the new origin; the shares do not change
        const double f = std::exp(-e);
        for (uint32_t c = 0; c < p->channels; ++c) {
            auto& area = p->extent[c];
            double* buf = p->hits + c * px;
            for (uint64_t i = area.first * p->cfg.width; i < area.end * p->cfg.width; ++i) buf[i] *= f;
            area.peak *= f;  // uniform nonnegative scaling preserves the maximum even with rounding
        }
        p->u0 = u;
        e = 0.0;
    }
    const double w = std::exp(e);
    // Columns: the time from the trace's pre-trigger start, (first_index + j - trigger_time + pre_frames) frames,
    // over the span; rows: the level from the top of the channel's range.
    const double xscale = static_cast<double>(p->cfg.width) / static_cast<double>(span);
    const double x0 = (static_cast<double>(first_index) - trigger_time + static_cast<double>(pre_frames)) * xscale;
    double* xs = p->coords;
    double* ys = xs + n;
    for (uint64_t j = 0; j < n; ++j) xs[j] = x0 + static_cast<double>(j) * xscale;
    for (uint32_t c = 0; c < p->channels; ++c) {
        const double top = p->cfg.y_max[c], rows_per_level = p->cfg.height / (static_cast<double>(p->cfg.y_max[c]) -
                                                                                 p->cfg.y_min[c]);
        for (uint64_t j = 0; j < n; ++j) ys[j] = (top - frames[j * stride + c]) * rows_per_level;
        double* buf = p->hits + c * px;
        if (p->cfg.flags & PERSIST_PER_SAMPLE)
            add_per_sample(p, buf, &p->extent[c], xs, ys, n, w);
        else
            add_per_record(p, buf, &p->extent[c], xs, ys, n, w);
    }
    p->last_end = first_index + n;
    p->last_u = u;
    ++p->records;
    if ((p->cfg.flags & PERSIST_SECONDS) && p->times) held_time_add(p, u);
    return true;
}

// PERSIST_XY: the frames of the last `length` seconds, round(length * rate), or 0 when the length is infinite or the
// rate unknown.
static uint64_t xy_window(const Persist* p) {
    if (!(p->cfg.length > 0.0) || !(p->cfg.rate > 0.0)) return 0;
    return static_cast<uint64_t>(std::llround(p->cfg.length * p->cfg.rate));
}

static uint32_t xy_newest(const Persist* p) { return (p->xy_span_at + p->xy_spans - 1) % kPersistXySpans; }

// PERSIST_XY: the frame numbers first .. first + n - 1 counted. They grow the newest span when they follow it, or open
// a span of their own after a break; numbers lower than the newest span's end (a stream counted afresh) start the
// spans again. The spans that end before the last `length` seconds, reckoned from this run's end, are dropped; with
// the ring full the two oldest are taken as one.
static void xy_span_add(Persist* p, uint64_t first, uint64_t n) {
    const uint64_t end = first + n, w = xy_window(p);
    if (p->xy_spans > 0 && first < p->xy_span_end[xy_newest(p)]) p->xy_spans = 0;
    while (w > 0 && end > w && p->xy_spans > 0 && p->xy_span_end[p->xy_span_at] <= end - w) {
        p->xy_span_at = (p->xy_span_at + 1) % kPersistXySpans;
        --p->xy_spans;
    }
    if (p->xy_spans > 0 && first == p->xy_span_end[xy_newest(p)]) {
        p->xy_span_end[xy_newest(p)] = end;
        return;
    }
    if (p->xy_spans == kPersistXySpans) {  // full: the two oldest as one, the frames lost between them counted
        const uint32_t second = (p->xy_span_at + 1) % kPersistXySpans;
        p->xy_span_first[second] = p->xy_span_first[p->xy_span_at];
        p->xy_span_at = second;
        --p->xy_spans;
    }
    const uint32_t k = (p->xy_span_at + p->xy_spans) % kPersistXySpans;
    p->xy_span_first[k] = first;
    p->xy_span_end[k] = end;
    ++p->xy_spans;
}

bool persist_add_xy(Persist* p, const float* frames, uint32_t stride, uint64_t first_index, uint64_t n, double u,
                    bool joined) {
    if (!p->hits || n == 0 || !(p->cfg.flags & PERSIST_XY)) return false;
    const bool join = joined && p->xy_have_last && first_index == p->last_end;
    const uint64_t m = n + (join ? 1 : 0);  // with the latest frame before the run, so that the line goes on
    if (m > p->coord_frames) {
        if (m > SIZE_MAX / (2 * sizeof(double))) return false;
        auto* coords = static_cast<double*>(std::realloc(p->coords, 2 * sizeof(double) * m));
        if (!coords) return false;
        p->coords = coords;
        p->coord_frames = m;
    }
    if (!p->have_u0) {
        p->u0 = u;
        p->have_u0 = true;
    }
    double e = p->lambda * (u - p->u0);
    if (e > kRescaleExponent) {  // as in persist_add: every hit rescaled to the new origin, the shares kept
        const double f = std::exp(-e);
        auto& area = p->extent[0];
        for (uint64_t i = area.first * p->cfg.width; i < area.end * p->cfg.width; ++i) p->hits[i] *= f;
        area.peak *= f;
        p->u0 = u;
        e = 0.0;
    }
    const double w = std::exp(e);
    // Columns: channel X's level from the left of its range; rows: channel Y's from the top of its range (Eq. 280).
    const double xscale = p->cfg.width / (static_cast<double>(p->cfg.x_max) - p->cfg.x_min);
    const double yscale = p->cfg.height / (static_cast<double>(p->cfg.y_max[0]) - p->cfg.y_min[0]);
    const double left = p->cfg.x_min, top = p->cfg.y_max[0];
    double* xs = p->coords;
    double* ys = xs + m;
    uint64_t k = 0;
    if (join) {
        xs[0] = p->xy_last_x;
        ys[0] = p->xy_last_y;
        k = 1;
    }
    const uint32_t cx = p->cfg.x_channel, cy = p->cfg.y_channel;
    for (uint64_t j = 0; j < n; ++j, ++k) {
        xs[k] = (frames[j * stride + cx] - left) * xscale;
        ys[k] = (top - frames[j * stride + cy]) * yscale;
    }
    add_per_sample(p, p->hits, &p->extent[0], xs, ys, m, w);
    p->xy_last_x = xs[m - 1];
    p->xy_last_y = ys[m - 1];
    p->xy_have_last = true;
    p->last_end = first_index + n;
    p->last_u = u;
    p->records += n;  // an X-Y picture counts frames
    xy_span_add(p, first_index, n);
    return true;
}

double persist_fade(const Persist* p, double now_s) {
    if (!(p->cfg.flags & PERSIST_SECONDS) || p->records == 0 || now_s <= p->last_u) return 1.0;
    return std::exp(-p->lambda * (now_s - p->last_u));
}

uint64_t persist_xy_held(const Persist* p) {
    if (!(p->cfg.flags & PERSIST_XY)) return 0;
    const uint64_t w = xy_window(p);
    if (w == 0) return p->records;  // an infinite length: every frame since the last clear
    if (p->xy_spans == 0) return 0;
    const uint64_t end = p->xy_span_end[xy_newest(p)], lo = end > w ? end - w : 0;
    uint64_t held = 0;
    for (uint32_t k = 0; k < p->xy_spans; ++k) {
        const uint32_t i = (p->xy_span_at + k) % kPersistXySpans;
        const uint64_t a = std::max(p->xy_span_first[i], lo);
        if (p->xy_span_end[i] > a) held += p->xy_span_end[i] - a;
    }
    return std::min(held, p->records);
}

uint64_t persist_held(const Persist* p, double now_s) {
    if (p->cfg.flags & PERSIST_XY) return persist_xy_held(p);
    if (!(p->cfg.length > 0.0)) return p->records;  // an infinite length: every trace since the last clear
    if (!(p->cfg.flags & PERSIST_SECONDS)) {        // the last round(length) traces
        const uint64_t n = static_cast<uint64_t>(std::max(1LL, std::llround(p->cfg.length)));
        return std::min(n, p->records);
    }
    if (!p->times || p->times_n == 0) return 0;
    constexpr uint32_t cap = kPersistHeldTimes;
    const double oldest = p->times[p->times_at], newest = p->times[(p->times_at + p->times_n - 1) % cap];
    const double lo = std::max(now_s, newest) - p->cfg.length;
    uint32_t a = 0, b = p->times_n;  // the first time after lo, by bisection: the times increase
    while (a < b) {
        const uint32_t m = a + (b - a) / 2;
        if (p->times[(p->times_at + m) % cap] <= lo)
            a = m + 1;
        else
            b = m;
    }
    uint64_t held = p->times_n - a;
    // More traces within the length than the ring holds: those before its oldest time at the rate of those it holds.
    if (a == 0 && p->times_lost && p->times_lost_u > lo && held > 1 && newest > oldest)
        held += static_cast<uint64_t>(std::llround((oldest - lo) * static_cast<double>(held - 1) / (newest - oldest)));
    return std::min(held, p->records);
}

void persist_encode(const Persist* p, uint32_t channel, double fade, uint8_t* out) {
    const uint64_t px = static_cast<uint64_t>(p->cfg.width) * p->cfg.height;
    if (!p->hits || channel >= p->channels || p->records == 0) {
        std::memset(out, 0, px);
        return;
    }
    const auto& area = p->extent[channel];
    const double peak = area.peak;
    if (!(peak > 0.0) || !(fade > 0.0)) {
        std::memset(out, 0, px);
        return;
    }
    const uint64_t first = area.first * p->cfg.width, end = area.end * p->cfg.width;
    std::memset(out, 0, first);
    vk_sqrt_u8(p->hits + channel * px + first, end - first, fade / peak, out + first);
    std::memset(out + end, 0, px - end);
}

void persist_rows(const Persist* p, uint32_t* first, uint32_t* end) {
    uint32_t a = p->cfg.height, b = 0;
    if (p->hits && p->records > 0)
        for (uint32_t c = 0; c < p->channels; ++c) {
            a = std::min(a, p->extent[c].first);
            b = std::max(b, p->extent[c].end);
        }
    if (b > p->cfg.height) b = p->cfg.height;
    if (a >= b) a = b = 0;
    *first = a;
    *end = b;
}
