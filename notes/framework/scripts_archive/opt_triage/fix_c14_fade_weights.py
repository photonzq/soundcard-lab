"""C14 (performance_review.md, "Suggested optimizations"): harmonic_value (engine/src/generator.cpp), the harmonic
playback of tables and filtered waves, evaluated the raised-cosine fade of every harmonic between 0.40 fs and 0.45 fs
with a cosine at every frame (about 0.05 / f of them: 96 a frame for 100 Hz at 192 kHz), although at a fixed step they
are the same every frame. They are now kept per thread for the step last seen (the render thread renders one source's
frames in a row, so a source's block fills them at most once), with the same expressions; the loop runs the faded
harmonics with their weights and the others without the multiplication by 1.0, which changes no bit. At most 230
harmonics are faded (Eq. in the note); a step needing more falls back to the old loop. Argument: the repository root.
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


edit("engine/src/generator.cpp", [
    ("""// Harmonic playback: Re(sum_k w_k C_k z^k) with z = exp(i 2 pi phi), by Horner's rule in double, over the harmonics
// below 0.45 fs at the current frequency; harmonics between 0.40 fs and 0.45 fs are faded by a raised cosine so that
// a change of frequency moves none in or out abruptly. The result is the table's band-limited waveform, without
// aliasing and with the precision of double arithmetic (about K * 1e-16 for K harmonics).
static double harmonic_value(const Generator* g, const Source* s, uint64_t n) {""",
     """// The raised-cosine weights of the harmonics faded at one step, k0 to k0 + n - 1 (those with k f > 0.40 up to the
// most harmonic_value plays at that step), kept for the frames that follow: at a fixed frequency they are the same
// every frame (performance_review.md, "Suggested optimizations", C14). Per thread; a new step fills them afresh. At most
// 0.05 x 2047 / 0.45 + 3 = 230 are faded, so 256 always suffice; fade_weights returns null otherwise and the caller
// evaluates them as before.
struct FadeWeights {
    uint64_t step;  // 0: none kept (a step of 0 plays nothing)
    uint32_t k0, n;
    double w[256];
};
static thread_local FadeWeights t_fade;

static const FadeWeights* fade_weights(uint64_t step, double f) {
    FadeWeights& c = t_fade;
    if (c.step == step) return c.n <= 256 ? &c : nullptr;
    c.step = step;
    c.n = 0;
    c.k0 = UINT32_MAX;  // no harmonic faded
    const double kmax = 0.45 / f;
    const uint32_t k1 = kmax >= kMaxCycleHarmonics ? kMaxCycleHarmonics : static_cast<uint32_t>(kmax);
    const double kf = 0.40 / f;
    if (!(kf < static_cast<double>(k1))) return &c;
    uint32_t k = kf < 1.0 ? 1u : static_cast<uint32_t>(kf);  // the first k with k f > 0.40, as the loop tests it
    while (k > 1 && (k - 1) * f > 0.40) --k;
    while (k <= k1 && !(k * f > 0.40)) ++k;
    if (k > k1) return &c;
    c.k0 = k;
    c.n = k1 - k + 1;
    if (c.n > 256) return nullptr;
    for (uint32_t j = 0; j < c.n; ++j) {
        const double fk = (k + j) * f;
        c.w[j] = 0.5 + 0.5 * std::cos(kPi * (fk - 0.40) / 0.05);
    }
    return &c;
}

// Harmonic playback: Re(sum_k w_k C_k z^k) with z = exp(i 2 pi phi), by Horner's rule in double, over the harmonics
// below 0.45 fs at the current frequency; harmonics between 0.40 fs and 0.45 fs are faded by a raised cosine so that
// a change of frequency moves none in or out abruptly. The result is the table's band-limited waveform, without
// aliasing and with the precision of double arithmetic (about K * 1e-16 for K harmonics).
static double harmonic_value(const Generator* g, const Source* s, uint64_t n) {"""),
    ("""    double zr, zi;
    nco_cos_sin_exact(P, &zr, &zi);
    const double* c = s->coef;
    double ar = 0.0, ai = 0.0;
    for (uint32_t k = K; k >= 1; --k) {
        double w = 1.0, fk = k * f;
        if (fk > 0.40) w = 0.5 + 0.5 * std::cos(kPi * (fk - 0.40) / 0.05);
        double cr = w * c[2 * (k - 1)], ci = w * c[2 * (k - 1) + 1];
        double tr = ar * zr - ai * zi + cr, ti = ar * zi + ai * zr + ci;
        ar = tr;
        ai = ti;
    }
    (void)g;""",
     """    double zr, zi;
    nco_cos_sin_exact(P, &zr, &zi);
    const double* c = s->coef;
    double ar = 0.0, ai = 0.0;
    const FadeWeights* fw = fade_weights(step, f);
    if (fw != nullptr) {  // the faded harmonics with their kept weights, then the rest, whose weight is 1
        uint32_t k = K;
        for (; k >= fw->k0 && k >= 1; --k) {
            const double w = fw->w[k - fw->k0];
            double cr = w * c[2 * (k - 1)], ci = w * c[2 * (k - 1) + 1];
            double tr = ar * zr - ai * zi + cr, ti = ar * zi + ai * zr + ci;
            ar = tr;
            ai = ti;
        }
        for (; k >= 1; --k) {
            double cr = c[2 * (k - 1)], ci = c[2 * (k - 1) + 1];
            double tr = ar * zr - ai * zi + cr, ti = ar * zi + ai * zr + ci;
            ar = tr;
            ai = ti;
        }
    } else {
        for (uint32_t k = K; k >= 1; --k) {
            double w = 1.0, fk = k * f;
            if (fk > 0.40) w = 0.5 + 0.5 * std::cos(kPi * (fk - 0.40) / 0.05);
            double cr = w * c[2 * (k - 1)], ci = w * c[2 * (k - 1) + 1];
            double tr = ar * zr - ai * zi + cr, ti = ar * zi + ai * zr + ci;
            ar = tr;
            ai = ti;
        }
    }
    (void)g;"""),
])
