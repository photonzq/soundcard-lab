"""One-off edit of engine/src/spectrum.h and spectrum.cpp after the review of the cross-spectrum (framework_plan.md,
Section 101):

- The plain correlation's normalisation: each cross channel's segment energy sum((w x)^2), averaged with the
  cross-spectrum's own weights in every mode, in place of the channels' displayed power rows, which hold the largest
  value under Peak hold and the power of the complex mean under the vector average, and whose sum weighted the last
  bin as Nyquist's for an odd length too.
- The equivalent count with overlapping segments: what the average is worth in independent segments, 1/q with
  q = sum_i sum_k v_i v_k rho(t_k - t_i), rho the square of the overlap correlation ([H] Eq. 27, p. 19), kept as each
  segment enters; without overlap the old closed form exactly.

Argument: the folder that holds spectrum.h and spectrum.cpp (the repository's engine/src, or a copy of it).
"""
import os
import sys

DIR = sys.argv[1]


def edit(name, pairs):
    p = os.path.join(DIR, name)
    t = open(p, encoding="utf-8", newline="").read()
    crlf = "\r\n" in t
    t = t.replace("\r\n", "\n")
    for old, new in pairs:
        if t.count(old) != 1:
            sys.exit(f"{name}: expected one of {old[:70]!r}, found {t.count(old)}")
        t = t.replace(old, new)
    if crlf:
        t = t.replace("\n", "\r\n")
    open(p, "w", encoding="utf-8", newline="").write(t)
    print("edited", name)


edit("spectrum.h", [
    ("""// The reported equivalent segment count for a mean is the reciprocal of the sum of squared weights. At N segments
// the exponential mean still has equal weights. With new-sample weight a = 1/N, the squared-weight sum then tends
// to a^2 / (1 - (1-a)^2) = 1 / (2N - 1). The estimate assumes independent segments, even when they overlap.
""", """// The reported equivalent segment count (welch_equivalent_segments) is what the average is worth in independent
// segments, 1/q with q = sum_i sum_k v_i v_k rho(t_k - t_i), v_i being the segments' weights (they sum to 1), t_i their
// start indices and rho(s) = OC(s)^2, the square of the overlap correlation of two windows s samples apart,
// OC(s) = sum_n w[n] w[n + s] / sum_n w[n]^2 over the n where both lie in the segment ([H] Eq. 27, p. 19; [H] in
// spectrum.cpp). For white noise the powers |X_k|^2 of two segments, and the products conj(X_a) X_b of two independent
// channels, correlate by rho (Gaussian noise assumed; framework_plan.md, Sections 84.4 and 101). Without overlap, q is
// the sum of squared weights: 1/m for the mean of m segments; and for the exponential mean, whose weights are equal at
// N segments and then take a new-sample weight a = 1/N, a^2 / (1 - (1-a)^2) = 1 / (2N - 1) once settled. Segments
// after a break (welch_break, so every triggered segment of the vector average) are counted independent of those
// before; segments more than kOverlapLagsMax hops apart are counted independent too.
"""),
    ("""// already made, with the same weights (peak hold averages it linearly). Noise that the two channels do not share
// averages away as 1 / sqrt(m) (Rubiola and Vernotte, arXiv:1003.0113, Sections 3 and 6).
""", """// already made, with the same weights (peak hold averages it linearly). Noise that the two channels do not share
// averages away as 1 / sqrt(M), M the equivalent count above (Rubiola and Vernotte, arXiv:1003.0113, Sections 3 and 6).
"""),
    ("""constexpr uint32_t kWindowKinds = 9;  // the window codes are 0 to kWindowKinds - 1
""", """constexpr uint32_t kWindowKinds = 9;  // the window codes are 0 to kWindowKinds - 1
// The most earlier segments the equivalent count follows the overlap with: the page's highest overlap, 96.875 %,
// needs 31; a smaller hop counts segments further back as independent.
constexpr uint32_t kOverlapLagsMax = 256;
"""),
    ("""    double* xacc;     // 2 * (nfft / 2 + 1): the running average of conj(X_a) X_b (re, im)
""", """    double* xacc;     // 2 * (nfft / 2 + 1): the running average of conj(X_a) X_b (re, im)
    double xpow_a;    // the running average, with xacc's weights, of channel a's segment energy sum((w x)^2)
    double xpow_b;    // and of channel b's: the plain correlation's normalisation (welch_correlation)
"""),
    ("""    double* wcorr;        // nfft: the window's circular autocorrelation over its value at lag 0, made when the
                          // first correlation is asked for (welch_correlation)
""", """    double* wcorr;        // nfft: the window's circular autocorrelation over its value at lag 0, made when the
                          // first correlation is asked for (welch_correlation)
    // The equivalent count (above): ovl_extra is q less the sum of squared weights, the overlap's share of q, kept as
    // each segment enters; ovl_w and ovl_t hold the weights and start indices of the newest segments a new one can
    // overlap, oldest first.
    double ovl_extra;
    double* ovl_rho;      // ovl_lags values: OC(j hop)^2, j = 1 .. ovl_lags
    double* ovl_w;        // ovl_lags
    uint64_t* ovl_t;      // ovl_lags
    uint32_t ovl_lags;    // the earlier segments a new one can overlap: (nfft - 1) / hop, at most kOverlapLagsMax
    uint32_t ovl_n;       // segments held in ovl_w and ovl_t
"""),
    ("""// The equivalent number of averaged segments (see above).
double welch_equivalent_segments(const Welch* s);
""", """// What the average is worth in independent segments, overlapping segments counted by their overlap (see above); 0
// before the first segment.
double welch_equivalent_segments(const Welch* s);
"""),
    ("""// i - nfft / 4 frames (positive: channel b later than channel a). Plain: the inverse transform of G_ab over the square
// root of the two channels' mean powers, a correlation coefficient. phat: the inverse transform of G_ab / |G_ab| (the
""", """// i - nfft / 4 frames (positive: channel b later than channel a). Plain: the inverse transform of G_ab over the square
// root of the two channels' mean segment energies, averaged with G_ab's own weights in every mode (Peak hold and the
// vector average included), a correlation coefficient: one signal on both channels reads 1 at its lag. phat: the
// inverse transform of G_ab / |G_ab| (the
"""),
])

edit("spectrum.cpp", [
    ("""    for (uint32_t i = 0; i < n; ++i) {
        s->sum_w += s->window[i];
        s->sum_w2 += s->window[i] * s->window[i];
    }
    return true;
}
""", """    for (uint32_t i = 0; i < n; ++i) {
        s->sum_w += s->window[i];
        s->sum_w2 += s->window[i] * s->window[i];
    }
    // The square of the overlap correlation of segments j hops apart, for the equivalent count (spectrum.h):
    // OC(s) = sum_n w[n] w[n + s] / sum_n w[n]^2 over the n where both lie in the segment ([H] Eq. 27, p. 19).
    s->ovl_lags = (n - 1) / cfg->hop;
    if (s->ovl_lags > kOverlapLagsMax) s->ovl_lags = kOverlapLagsMax;
    if (s->ovl_lags > 0) {
        s->ovl_rho = static_cast<double*>(std::malloc(s->ovl_lags * sizeof(double)));
        s->ovl_w = static_cast<double*>(std::malloc(s->ovl_lags * sizeof(double)));
        s->ovl_t = static_cast<uint64_t*>(std::malloc(s->ovl_lags * sizeof(uint64_t)));
        if (!s->ovl_rho || !s->ovl_w || !s->ovl_t) {
            welch_free(s);
            return false;
        }
        for (uint32_t j = 1; j <= s->ovl_lags; ++j) {
            const uint32_t d = j * cfg->hop;
            double l = 0.0;
            for (uint32_t i = 0; i + d < n; ++i) l += s->window[i] * s->window[i + d];
            const double oc = s->sum_w2 > 0.0 ? l / s->sum_w2 : 0.0;
            s->ovl_rho[j - 1] = oc * oc;
        }
    }
    return true;
}
"""),
    ("""    std::free(s->wcorr);
    std::memset(s, 0, sizeof(*s));
}
""", """    std::free(s->wcorr);
    std::free(s->ovl_rho);
    std::free(s->ovl_w);
    std::free(s->ovl_t);
    std::memset(s, 0, sizeof(*s));
}
"""),
    ("""    s->segments = 0;
    s->rejected = 0;
    s->fill = 0;
    s->have_index = false;
}

void welch_break(Welch* s) { s->fill = 0; }
""", """    s->segments = 0;
    s->rejected = 0;
    s->fill = 0;
    s->have_index = false;
    s->xpow_a = s->xpow_b = 0.0;
    s->ovl_extra = 0.0;
    s->ovl_n = 0;
}

// The segments after a break hold data from another time than those before: the equivalent count takes them as
// independent of those (spectrum.h).
void welch_break(Welch* s) {
    s->fill = 0;
    s->ovl_n = 0;
}
"""),
    ("""        for (uint32_t i = 0; i < n; ++i) s->buf[i] = (x[i] - mean) * s->window[i];
""", """        for (uint32_t i = 0; i < n; ++i) s->buf[i] = (x[i] - mean) * s->window[i];
        // a cross channel's segment energy sum((w x)^2), for the plain correlation's normalisation (welch_correlation)
        double energy = 0.0;
        if (s->cross_form != CROSS_OFF && (c == s->cross_a || c == s->cross_b))
            for (uint32_t i = 0; i < n; ++i) energy += s->buf[i] * s->buf[i];
"""),
    ("""        if (s->cross_form != CROSS_OFF) {
            if (c == s->cross_a) std::memcpy(s->spec_a, s->spec, (n + 2) * sizeof(double));
            if (c == s->cross_b) std::memcpy(s->spec_b, s->spec, (n + 2) * sizeof(double));
        }
""", """        if (s->cross_form != CROSS_OFF) {
            if (c == s->cross_a) {
                std::memcpy(s->spec_a, s->spec, (n + 2) * sizeof(double));
                energy_a = energy;
            }
            if (c == s->cross_b) {
                std::memcpy(s->spec_b, s->spec, (n + 2) * sizeof(double));
                energy_b = energy;
            }
        }
"""),
    ("""    const bool replace = mode == AVG_NONE || s->segments == 0;
""", """    const bool replace = mode == AVG_NONE || s->segments == 0;
    double energy_a = 0.0, energy_b = 0.0;  // the cross channels' segment energies, set in the loop below
"""),
    ("""                s->xacc[2 * k] += (gr - s->xacc[2 * k]) * w;
                s->xacc[2 * k + 1] += (gi - s->xacc[2 * k + 1]) * w;
            }
        }
    }
""", """                s->xacc[2 * k] += (gr - s->xacc[2 * k]) * w;
                s->xacc[2 * k + 1] += (gi - s->xacc[2 * k + 1]) * w;
            }
        }
        // the energies with the products' own weights, so that the correlation's normalisation matches its numerator
        // in every mode (framework_plan.md, Section 101)
        if (replace) {
            s->xpow_a = energy_a;
            s->xpow_b = energy_b;
        } else {
            s->xpow_a += (energy_a - s->xpow_a) * w;
            s->xpow_b += (energy_b - s->xpow_b) * w;
        }
    }
    // The equivalent count (spectrum.h). The segment enters with weight w and the others scale by 1 - w, so
    // q' = (1 - w)^2 q + w^2 + 2 w (1 - w) sum_i v_i rho(t - t_i), the sum over the earlier segments it overlaps, with
    // their weights before this one; the overlap's share, ovl_extra, follows the same rule without the w^2 terms.
    {
        const uint64_t t = s->seg_first_index, hop = s->cfg.hop;
        if (replace) {
            s->ovl_extra = 0.0;
            s->ovl_n = 0;
        } else {
            double near = 0.0;
            for (uint32_t i = 0; i < s->ovl_n; ++i) {
                const uint64_t d = t - s->ovl_t[i], j = d / hop;
                if (d % hop == 0 && j >= 1 && j <= s->ovl_lags) near += s->ovl_w[i] * s->ovl_rho[j - 1];
                s->ovl_w[i] *= 1.0 - w;
            }
            s->ovl_extra = (1.0 - w) * (1.0 - w) * s->ovl_extra + 2.0 * w * (1.0 - w) * near;
        }
        if (s->ovl_lags > 0) {
            if (s->ovl_n == s->ovl_lags) {  // the oldest can overlap no later segment
                std::memmove(s->ovl_w, s->ovl_w + 1, (s->ovl_n - 1) * sizeof(double));
                std::memmove(s->ovl_t, s->ovl_t + 1, (s->ovl_n - 1) * sizeof(uint64_t));
                --s->ovl_n;
            }
            s->ovl_w[s->ovl_n] = replace ? 1.0 : w;
            s->ovl_t[s->ovl_n] = t;
            ++s->ovl_n;
        }
    }
"""),
    ("""double welch_equivalent_segments(const Welch* s) {
    const uint64_t m = s->segments, N = s->cfg.average_count;
    if (s->cfg.average != AVG_EXPONENTIAL || N == 0 || m <= N) return static_cast<double>(m);
    const double a = 1.0 / N, steady = a / (2.0 - a);
    // Each EMA update scales the previous squared-weight sum by (1-a)^2 and adds a^2.
    // It starts at 1/N after the initial arithmetic mean of N segments.
    const double remaining = std::pow(1.0 - a, 2.0 * static_cast<double>(m - N));
    return 1.0 / (steady + (a - steady) * remaining);
}
""", """// Counted independent: the reciprocal of the sum of squared weights.
static double independent_segments(const Welch* s) {
    const uint64_t m = s->segments, N = s->cfg.average_count;
    if (s->cfg.average != AVG_EXPONENTIAL || N == 0 || m <= N) return static_cast<double>(m);
    const double a = 1.0 / N, steady = a / (2.0 - a);
    // Each EMA update scales the previous squared-weight sum by (1-a)^2 and adds a^2.
    // It starts at 1/N after the initial arithmetic mean of N segments.
    const double remaining = std::pow(1.0 - a, 2.0 * static_cast<double>(m - N));
    return 1.0 / (steady + (a - steady) * remaining);
}

// 1/q (spectrum.h): the closed form above while no segment overlaps another, exactly as before; with overlap, fewer.
double welch_equivalent_segments(const Welch* s) {
    const double independent = independent_segments(s);
    if (!(s->ovl_extra > 0.0) || !(independent > 0.0)) return independent;
    return 1.0 / (1.0 / independent + s->ovl_extra);
}
"""),
    ("""    double norm = 1.0;
    if (!phat) {  // the mean power of each channel: (1/N) sum over the whole spectrum of |X_k|^2, as the inverse at lag 0
        const double* aa = s->acc + size_t{s->cross_a} * bins;
        const double* bb = s->acc + size_t{s->cross_b} * bins;
        double pa = aa[0] + aa[bins - 1], pb = bb[0] + bb[bins - 1];
        for (uint32_t k = 1; k + 1 < bins; ++k) { pa += 2.0 * aa[k]; pb += 2.0 * bb[k]; }
        norm = std::sqrt((pa / n) * (pb / n));
        if (!(norm > 0.0)) norm = 1.0;
    }
""", """    double norm = 1.0;
    if (!phat) {
        // Each channel's segment energy sum((w x)^2), the inverse transform at lag 0 of its two-sided |X_k|^2 (Parseval),
        // averaged with the products' own weights in every mode. The displayed power rows would not do: under Peak hold
        // they hold each bin's largest value and under the vector average the power of the complex mean, so that one
        // signal on both channels read below or far above 1 (framework_plan.md, Section 101).
        norm = std::sqrt(s->xpow_a * s->xpow_b);
        if (!(norm > 0.0)) norm = 1.0;
    }
"""),
])
