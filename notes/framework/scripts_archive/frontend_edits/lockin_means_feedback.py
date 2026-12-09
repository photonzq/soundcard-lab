"""Interfaces 16.7, the fast demodulators: the setting of two sections becomes a mean over one period of the
demodulation frequency followed by one section (engine/src/feedback.cpp). The header (feedback.h), the bank's means
(lockin.h, lockin.cpp) and the rest were edited directly. Run once on the state before the change; it stops at the
first anchor that is not found exactly once.

    python lockin_means_feedback.py <repository root>
"""
import sys
from pathlib import Path

P = Path(sys.argv[1]) / "engine" / "src" / "feedback.cpp"
s = P.read_text(encoding="utf-8").replace("\r\n", "\n")


def sub(a, b):
    global s
    assert s.count(a) == 1, (a[:70], s.count(a))
    s = s.replace(a, b)


sub('#include <cmath>\n#include <cstring>\n', '#include <cmath>\n#include <cstdlib>\n#include <cstring>\n')
sub('''void fast_init(FastLockin* f, double fs, const RefHistory* refs) {
    std::memset(static_cast<void*>(f), 0, sizeof(*f));
    f->fs = fs;
    f->refs = refs;
    f->next = UINT64_MAX;
    for (uint32_t j = 0; j < kFastDemods; ++j) f->pending.cfg[j].harmonic = f->cfg[j].harmonic = 1;
}''', '''// The one-period mean's history for a sample rate: fs / kFastMeanMinHz frames per demodulator. Called only where no
// capture thread runs (fast_init, fast_restart).
static void mean_history(FastLockin* f, double fs) {
    const uint64_t cap = static_cast<uint64_t>(std::ceil(fs / kFastMeanMinHz));
    if (f->mbuf != nullptr && f->mcap == cap) return;
    std::free(f->mbuf);
    f->mbuf = static_cast<double*>(std::calloc(2 * kFastDemods * static_cast<size_t>(cap), sizeof(double)));
    f->mcap = f->mbuf != nullptr ? cap : 0;
}

uint64_t fast_mean_length(double fs, double fd) {
    const double cap = std::ceil(fs / kFastMeanMinHz);
    if (!(fd > 0.0)) return 1;
    const double L = std::floor(fs / fd + 0.5);  // halves upwards, as llround does for positive values
    return static_cast<uint64_t>(L < 1.0 ? 1.0 : L > cap ? cap : L);
}

void fast_figures(double fs, uint32_t poles, double tau, uint64_t L, double* enbw, double* settle) {
    if (poles == 2) lockin_chain_figures(fs, L, 1, tau, 1, 0, enbw, settle);
    else lockin_filter_figures(1, tau, 0.0, enbw, settle);
}

void fast_init(FastLockin* f, double fs, const RefHistory* refs) {
    std::memset(static_cast<void*>(f), 0, sizeof(*f));
    f->fs = fs;
    f->refs = refs;
    f->next = UINT64_MAX;
    for (uint32_t j = 0; j < kFastDemods; ++j) f->pending.cfg[j].harmonic = f->cfg[j].harmonic = 1;
    mean_history(f, fs);
}''')
sub('''    if (c->ref == FAST_OSCILLATOR && !(c->freq > 0.0 && c->freq * c->harmonic < 0.5 * f->fs))
        return "oscillator Hz not in 0 to fs/2";
    return nullptr;''', '''    if (c->ref == FAST_OSCILLATOR && !(c->freq > 0.0 && c->freq * c->harmonic < 0.5 * f->fs))
        return "oscillator Hz not in 0 to fs/2";
    if (c->poles == 2 && c->ref == FAST_OSCILLATOR && c->freq * c->harmonic < kFastMeanMinHz)
        return "one-period mean needs >= 1 Hz";
    if (c->poles == 2 && f->mbuf == nullptr) return "no memory for the mean";
    return nullptr;''')
sub('''void fast_restart(FastLockin* f, double fs) {
    f->fs = fs;''', '''void fast_restart(FastLockin* f, double fs) {
    f->fs = fs;
    mean_history(f, fs);''')
sub('''        f->alpha[j] = 1.0 - std::exp(-1.0 / (f->fs * n.tau));
        std::memset(f->sr[j], 0, sizeof(f->sr[j]));
        std::memset(f->si[j], 0, sizeof(f->si[j]));
        f->frames_since_set[j] = 0;''', '''        f->alpha[j] = 1.0 - std::exp(-1.0 / (f->fs * n.tau));
        std::memset(f->sr[j], 0, sizeof(f->sr[j]));
        std::memset(f->si[j], 0, sizeof(f->si[j]));
        // the one-period mean starts empty; its length is taken from the first frame's frequency
        f->mL[j] = 1;
        f->mpos[j] = f->mfill[j] = f->mtick[j] = f->mstep[j] = 0;
        f->msum_r[j] = f->msum_i[j] = 0.0;
        double st = 0.0;
        lockin_filter_figures(1, n.tau, 0.0, nullptr, &st);
        f->sec_settle[j] = st * f->fs;
        f->frames_since_set[j] = 0;''')
sub('''void fast_feed(FastLockin* f, const Ring* ring, uint64_t end) {''', '''// The sum of demodulator j's last min(L, filled) mixed values, from its history (once per L frames, and when L
// changes, so that rounding cannot accumulate in the running sum).
static void mean_sum(FastLockin* f, uint32_t j) {
    const double* b = f->mbuf + 2 * static_cast<size_t>(j) * f->mcap;
    const uint64_t L = f->mL[j], n = f->mfill[j] < L ? f->mfill[j] : L;
    double r = 0.0, i = 0.0;
    for (uint64_t q = 1; q <= n; ++q) {
        const uint64_t s = (f->mpos[j] + f->mcap - q) % f->mcap;
        r += b[2 * s];
        i += b[2 * s + 1];
    }
    f->msum_r[j] = r;
    f->msum_i[j] = i;
    f->mtick[j] = 0;
}

void fast_feed(FastLockin* f, const Ring* ring, uint64_t end) {''')
sub('''            uint64_t P = 0;
            bool have = true;
            if (c.ref == FAST_OSCILLATOR) {
                P = f->osc_phase[j];
                f->osc_phase[j] += f->osc_step[j];
            } else {''', '''            uint64_t P = 0, step = 0;  // the reference's phase, and its step per frame here
            bool have = true;
            if (c.ref == FAST_OSCILLATOR) {
                P = f->osc_phase[j];
                step = f->osc_step[j];
                f->osc_phase[j] += f->osc_step[j];
            } else {''')
sub('''                    have = ref_phase_at(&f->refs[c.tone], ni, &P) && ref_phase_at(&f->refs[c.tone], ni + 1, &P1);
                    if (have) P += static_cast<uint64_t>((nd - static_cast<double>(ni)) * static_cast<double>(P1 - P));''',
    '''                    have = ref_phase_at(&f->refs[c.tone], ni, &P) && ref_phase_at(&f->refs[c.tone], ni + 1, &P1);
                    step = P1 - P;
                    if (have) P += static_cast<uint64_t>((nd - static_cast<double>(ni)) * static_cast<double>(step));''')
sub('''            const double a = f->alpha[j];
            for (uint32_t p = 0; p < c.poles; ++p) {
                f->sr[j][p] += a * (ur - f->sr[j][p]);
                f->si[j][p] += a * (ui - f->si[j][p]);
                ur = f->sr[j][p];
                ui = f->si[j][p];
            }
            ++f->frames_since_set[j];''', '''            if (c.poles == 2 && f->mbuf != nullptr) {
                // the mean over one period of f_d: L follows the reference's frequency, here and now
                if (have && step != f->mstep[j]) {
                    f->mstep[j] = step;
                    const double fd = static_cast<double>(step) / 18446744073709551616.0 * c.harmonic * f->fs;
                    const uint64_t L = fast_mean_length(f->fs, fd);
                    if (L != f->mL[j]) {
                        f->mL[j] = L;
                        mean_sum(f, j);
                    }
                }
                double* b = f->mbuf + 2 * static_cast<size_t>(j) * f->mcap;
                const uint64_t L = f->mL[j], pos = f->mpos[j];
                double old_r = 0.0, old_i = 0.0;  // the value that leaves the mean (none while it fills)
                if (f->mfill[j] >= L) {
                    const uint64_t q = (pos + f->mcap - L) % f->mcap;
                    old_r = b[2 * q];
                    old_i = b[2 * q + 1];
                }
                b[2 * pos] = ur;
                b[2 * pos + 1] = ui;
                f->mpos[j] = (pos + 1) % f->mcap;
                if (f->mfill[j] < f->mcap) ++f->mfill[j];
                f->msum_r[j] += ur - old_r;
                f->msum_i[j] += ui - old_i;
                if (++f->mtick[j] >= L) mean_sum(f, j);
                ur = f->msum_r[j] / static_cast<double>(L);
                ui = f->msum_i[j] / static_cast<double>(L);
            }
            const double a = f->alpha[j];
            const uint32_t sections = c.poles == 2 ? 1 : c.poles;  // poles 2: the mean, then one section
            for (uint32_t p = 0; p < sections; ++p) {
                f->sr[j][p] += a * (ur - f->sr[j][p]);
                f->si[j][p] += a * (ui - f->si[j][p]);
                ur = f->sr[j][p];
                ui = f->si[j][p];
            }
            ++f->frames_since_set[j];''')
sub('''    for (uint32_t j = 0; j < kFastDemods; ++j) {
        const FastConfig& c = f->cfg[j];
        double settle = 0.0;
        lockin_filter_figures(c.poles ? c.poles : 1, c.tau > 0 ? c.tau : 1.0, 0.0, nullptr, &settle);
        const uint32_t last = c.poles ? c.poles - 1 : 0;
        f->out[j].index = end ? end - 1 : 0;
        f->out[j].x = f->sr[j][last];
        f->out[j].y = f->si[j][last];
        f->out[j].valid = c.on && !f->ref_missing[j] && static_cast<double>(f->frames_since_set[j]) >= settle * f->fs;
    }''', '''    for (uint32_t j = 0; j < kFastDemods; ++j) {
        const FastConfig& c = f->cfg[j];
        // settled: the section's settling time after the mean has filled (an upper bound of the chain's)
        const double settle = f->sec_settle[j] + (c.poles == 2 ? static_cast<double>(f->mL[j]) : 0.0);
        f->out[j].index = end ? end - 1 : 0;
        f->out[j].x = f->sr[j][0];
        f->out[j].y = f->si[j][0];
        f->out[j].valid = c.on && !f->ref_missing[j] && static_cast<double>(f->frames_since_set[j]) >= settle;
        f->out[j].L = c.poles == 2 ? f->mL[j] : 0;
    }''')
P.write_text(s, encoding="utf-8", newline="\n")
print("done")
