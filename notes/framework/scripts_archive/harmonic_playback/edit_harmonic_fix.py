"""The harmonic playback's fix as the user chose it (framework_plan.md, Section 133.4): four interleaved chains with an
AVX2 and FMA copy chosen at run time (engine/src/harmonic_sum.*, new files written beside this script's edits), a
budget of 2047 harmonics a frame at 192 kHz across all the sources, and a console line naming the generator when a
block takes longer to render than it lasts. The edits to existing files: generator.h/.cpp, output.h/.cpp,
engine_main.cpp, engine/CMakeLists.txt and dsp_checks.cpp. Each edit replaces a text found exactly once; the files keep
their line ends. Run from the repository's root.
"""
import pathlib

EDITS = {
    "engine/src/generator.h": [
        ("""constexpr uint32_t kMaxCycleHarmonics = 2047;
""",
         """constexpr uint32_t kMaxCycleHarmonics = 2047;
// The harmonics all the sources together play, a second: 2047 a frame at 192 kHz, 4094 at 96 kHz, 8188 at 48 kHz (the
// user's choice; framework_plan.md, Section 133.4). Fixed, so that the played waveform does not depend on the computer.
constexpr double kHarmonicsPerSecond = 2047.0 * 192000.0;
"""),
        ("""    uint64_t play_flush_seen;
    uint32_t play_low_water;  // frames the ring must hold, past a block, for a starved source to resume
};
""",
         """    uint64_t play_flush_seen;
    uint32_t play_low_water;  // frames the ring must hold, past a block, for a starved source to resume
    // SRC_TABLE, TABLE_HARMONIC: the band's lowering over fs that the harmonics' budget sets for this block (0: none),
    // used as amplitude modulation's cut is (framework_plan.md, Section 133.4)
    double budget_cut;
};
"""),
        ("""    PassBlock pass;  // the pass-through's frames for the block being rendered (zeros: none)
};
""",
         """    PassBlock pass;  // the pass-through's frames for the block being rendered (zeros: none)
    uint32_t harmonics_frame;  // the harmonics a frame the sources play in the block being rendered (Section 133.4)
};
"""),
    ],
    "engine/src/generator.cpp": [
        ("""#include "fft.h"
#include "playback.h"
""",
         """#include "fft.h"
#include "harmonic_sum.h"
#include "playback.h"
"""),
        ("""// The raised-cosine weights of the harmonics faded at one step and cut, k0 to k0 + n - 1 (those counted above 0.40 up
// to the most harmonic_value plays there), kept for the frames that follow: at a fixed frequency they are the same every
// frame (performance_review.md, "Suggested optimizations", C14). Per thread; a new step or cut fills them afresh.
// Without a cut at most 0.05 x 2047 / 0.45 + 3 = 230 are faded, so 256 suffice; with a cut more can be, and
// fade_weights returns null when more than 256 are and the caller evaluates them as before.
struct FadeWeights {
    uint64_t step;  // 0: none kept (a step of 0 plays nothing)
    double cut;
    uint32_t k0, n;
    double w[256];
};""",
         """// The raised-cosine weights of the harmonics faded at one step and cut, k0 to k0 + n - 1 (those counted above 0.40 up
// to the most harmonic_value plays there), kept for the frames that follow: at a fixed frequency they are the same every
// frame (performance_review.md, "Suggested optimizations", C14). Per thread; a new step or cut fills them afresh.
// Without a cut at most 0.05 x 2047 / 0.45 + 3 = 230 are faded; with a cut, amplitude modulation's or the harmonics'
// budget's, up to all the harmonics played, so the weights hold kMaxCycleHarmonics (framework_plan.md, Section 133.4).
struct FadeWeights {
    uint64_t step;  // 0: none kept (a step of 0 plays nothing)
    double cut;
    uint32_t k0, n;
    double w[kMaxCycleHarmonics];
};"""),
        ("""    if (c.step == step && c.cut == cut) return c.n <= 256 ? &c : nullptr;
""",
         """    if (c.step == step && c.cut == cut) return &c;
"""),
        ("""    c.k0 = k;
    c.n = k1 - k + 1;
    if (c.n > 256) return nullptr;
""",
         """    c.k0 = k;
    c.n = k1 - k + 1;
"""),
        ("""    double zr, zi;
    nco_cos_sin_exact(P, &zr, &zi);
    const double* c = s->coef;
    double ar = 0.0, ai = 0.0;
    const FadeWeights* fw = fade_weights(step, f, cut);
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
            double w = 1.0, fk = counted_at(k, f, cut);
            if (fk > 0.40) w = 0.5 + 0.5 * std::cos(kPi * (fk - 0.40) / 0.05);
            double cr = w * c[2 * (k - 1)], ci = w * c[2 * (k - 1) + 1];
            double tr = ar * zr - ai * zi + cr, ti = ar * zi + ai * zr + ci;
            ar = tr;
            ai = ti;
        }
    }
    (void)g;
    return ar * zr - ai * zi;  // Re(acc * z)
}
""",
         """    double zr, zi;
    nco_cos_sin_exact(P, &zr, &zi);
    const FadeWeights* fw = fade_weights(step, f, cut);
    (void)g;
    // the faded harmonics with their kept weights, the rest with 1, by four interleaved chains, the AVX2 and FMA copy
    // on the processors that have them (harmonic_sum.h; framework_plan.md, Section 133.4)
    return harmonic_sum(s->coef, K, fw->n != 0 ? fw->k0 : UINT32_MAX, fw->w, zr, zi);
}
"""),
        ("""    const double cut = gain != nullptr && am_top_hz > 0.0 ? (am_top_hz < 0.45 * fs ? am_top_hz : 0.45 * fs) / fs : 0.0;
""",
         """    double cut = gain != nullptr && am_top_hz > 0.0 ? (am_top_hz < 0.45 * fs ? am_top_hz : 0.45 * fs) / fs : 0.0;
    if (s->budget_cut > cut) cut = s->budget_cut;  // the harmonics' budget lowers the band further (Section 133.4)
"""),
        ("""void gen_render(Generator* g, uint64_t first, uint32_t frames, float* out) {
    const uint32_t ch = g->channels;
    std::memset(out, 0, static_cast<size_t>(frames) * ch * sizeof(float));
""",
         """// The harmonics all the sources play in a frame stay within kHarmonicsPerSecond / fs, 2047 a frame at 192 kHz (the
// user's choice; framework_plan.md, Section 133.4). When the harmonic sources together would play more, each plays its
// share K r, r being the budget over their sum, its band lowered through the cut that amplitude modulation uses (plan
// Section 129), so that its top harmonics are faded as at 0.45 fs. Counted at the block's first frame, at a modulated
// row's highest frequency and with its sidebands' room, as harmonic_value counts them; a change of the sources moves
// the shares at the next block. g->harmonics_frame keeps the total, for the render thread's timing (output.cpp).
static void harmonic_budget(Generator* g, uint64_t first, uint32_t frames) {
    const double fs = static_cast<double>(g->sample_rate);
    const GenMod* gm = g->mod;
    uint32_t K[kMaxSources] = {};
    double f[kMaxSources] = {}, cut0[kMaxSources] = {};
    uint64_t total = 0;
    for (uint32_t si = 0; si < g->n_sources; ++si) {
        Source* s = &g->src[si];
        s->budget_cut = 0.0;
        if (s->kind != SRC_TABLE || s->table_play != TABLE_HARMONIC || s->n_coef == 0) continue;
        if (s->start_index >= first + frames) continue;  // not playing yet in this block
        uint64_t step = tone_step_at(&s->tone, first);
        double cut = 0.0;
        if (gm != nullptr && gm->on && s->slot < kModRows && gm->row[s->slot].on) {
            const double peak_hz = gen_mod_peak_hz(g, s->slot), am_top_hz = gen_mod_am_top_hz(g, s->slot);
            if (peak_hz > 0.0) step += nco_step(peak_hz < 0.49 * fs ? peak_hz : 0.49 * fs, fs);
            if (am_top_hz > 0.0) cut = (am_top_hz < 0.45 * fs ? am_top_hz : 0.45 * fs) / fs;
        }
        const double fk = static_cast<double>(step) / kTwoTo64;
        if (!(fk > 0.0)) continue;
        uint32_t k = s->n_coef < kMaxCycleHarmonics ? s->n_coef : kMaxCycleHarmonics;
        if (0.45 / fk < static_cast<double>(k)) k = static_cast<uint32_t>(0.45 / fk);
        k = harmonics_with_cut(k, fk, cut);
        K[si] = k;
        f[si] = fk;
        cut0[si] = cut;
        total += k;
    }
    const double budget = kHarmonicsPerSecond / fs;
    if (static_cast<double>(total) <= budget) {
        g->harmonics_frame = static_cast<uint32_t>(total);
        return;
    }
    const double r = budget / static_cast<double>(total);
    uint64_t played = 0;
    for (uint32_t si = 0; si < g->n_sources; ++si) {
        if (K[si] == 0) continue;
        uint32_t share = static_cast<uint32_t>(static_cast<double>(K[si]) * r);
        if (share < 1) share = 1;
        // the cut that leaves `share` harmonics: harmonics_with_cut keeps those up to (0.45 - cut) / f = share + 1/2
        const double cut = 0.45 - (static_cast<double>(share) + 0.5) * f[si];
        if (cut > cut0[si]) g->src[si].budget_cut = cut;
        played += share < K[si] ? share : K[si];
    }
    g->harmonics_frame = static_cast<uint32_t>(played);
}

void gen_render(Generator* g, uint64_t first, uint32_t frames, float* out) {
    const uint32_t ch = g->channels;
    std::memset(out, 0, static_cast<size_t>(frames) * ch * sizeof(float));
    harmonic_budget(g, first, frames);
"""),
    ],
    "engine/src/output.h": [
        ("""    std::atomic<uint32_t> reset_request;
    std::atomic<uint32_t> reset_done;
};
""",
         """    std::atomic<uint32_t> reset_request;
    std::atomic<uint32_t> reset_done;
    // The generator's blocks that took longer to render than they last, the longest of them as millionths of its
    // block, and the harmonics a frame it played (framework_plan.md, Section 133.4): the render thread counts them, the
    // engine's main loop says so on the console, since the underrun that follows comes from the generator.
    std::atomic<uint64_t> slow_renders;
    std::atomic<uint32_t> slow_worst_ppm;
    std::atomic<uint32_t> slow_harmonics;
};
"""),
    ],
    "engine/src/output.cpp": [
        ("""#include <cmath>
#include <cstdlib>
#include <cstring>
""",
         """#include <chrono>
#include <cmath>
#include <cstdlib>
#include <cstring>
"""),
        ("""    o->counters.reset_request.store(0, std::memory_order_relaxed);
    o->counters.reset_done.store(0, std::memory_order_relaxed);
    output_new_session(o);
""",
         """    o->counters.reset_request.store(0, std::memory_order_relaxed);
    o->counters.reset_done.store(0, std::memory_order_relaxed);
    o->counters.slow_renders.store(0, std::memory_order_relaxed);
    o->counters.slow_worst_ppm.store(0, std::memory_order_relaxed);
    o->counters.slow_harmonics.store(0, std::memory_order_relaxed);
    output_new_session(o);
"""),
        ("""    bool muted = stopped();
    if (!muted) {
        gen_render(o->gen, n0, frames, o->scratch);
        muted = stopped();
    }
""",
         """    bool muted = stopped();
    if (!muted) {
        // timed: a block that takes longer to render than it lasts is counted, the longest kept with its harmonics a
        // frame, for the console (framework_plan.md, Section 133.4)
        const auto t0 = std::chrono::steady_clock::now();
        gen_render(o->gen, n0, frames, o->scratch);
        const double ns = static_cast<double>(
            std::chrono::duration_cast<std::chrono::nanoseconds>(std::chrono::steady_clock::now() - t0).count());
        const double block_ns = o->sample_rate > 0 ? 1e9 * frames / o->sample_rate : 0.0;
        if (block_ns > 0.0 && ns > block_ns) {
            o->counters.slow_renders.fetch_add(1, std::memory_order_relaxed);
            const double ppm = 1e6 * ns / block_ns;
            const uint32_t q = ppm < 4e9 ? static_cast<uint32_t>(ppm) : 4000000000u;
            if (q > o->counters.slow_worst_ppm.load(std::memory_order_relaxed)) {
                o->counters.slow_harmonics.store(o->gen->harmonics_frame, std::memory_order_relaxed);
                o->counters.slow_worst_ppm.store(q, std::memory_order_relaxed);
            }
        }
        muted = stopped();
    }
"""),
    ],
    "engine/apps/engine_main.cpp": [
        ("""#include "harmonics.h"
#include "harmonics_command.h"
""",
         """#include "harmonic_sum.h"
#include "harmonics.h"
#include "harmonics_command.h"
"""),
        ("""    uint64_t last_gaps = 0, last_repeats = 0, last_time_mm = 0, last_clipped = 0;
""",
         """    uint64_t last_gaps = 0, last_repeats = 0, last_time_mm = 0, last_clipped = 0;
    uint64_t last_slow_renders = 0, t_slow_said = 0;  // the generator's slow blocks said so far (Section 133.4)
    log_status("harmonic playback: %s", harmonic_sum_uses_avx2() ? "four chains, AVX2 and FMA"
                                                                 : "four chains, the portable code");
"""),
        ("""                if (cl != last_clipped) {
                    log_status("output level limit clipped %llu samples (+%llu)",
                               static_cast<unsigned long long>(cl),
                               static_cast<unsigned long long>(cl - last_clipped));
                    last_clipped = cl;
                }
""",
         """                if (cl != last_clipped) {
                    log_status("output level limit clipped %llu samples (+%llu)",
                               static_cast<unsigned long long>(cl),
                               static_cast<unsigned long long>(cl - last_clipped));
                    last_clipped = cl;
                }
                // the generator's blocks that took longer to render than they last, at most once a second: the
                // underrun that follows comes from the generator, not from the device (plan Section 133.4)
                OutputCounters& oc = host.slots[rslot].output.counters;
                const uint64_t sr = oc.slow_renders.load(std::memory_order_relaxed);
                if (sr != last_slow_renders && t - t_slow_said >= 1000) {
                    const uint32_t worst = oc.slow_worst_ppm.exchange(0, std::memory_order_relaxed);
                    log_status("generator: %llu block(s) took longer to render than they last (the longest %.0f %% of "
                               "its block, %u harmonics a frame)",
                               static_cast<unsigned long long>(sr - last_slow_renders), worst / 1e4,
                               oc.slow_harmonics.load(std::memory_order_relaxed));
                    last_slow_renders = sr;
                    t_slow_said = t;
                }
"""),
    ],
    "engine/CMakeLists.txt": [
        ("""add_library(engine_core STATIC
    src/sample.cpp
""",
         """add_library(engine_core STATIC
    src/harmonic_sum.cpp
    src/sample.cpp
"""),
        ("""target_include_directories(engine_core PUBLIC src)
""",
         """target_include_directories(engine_core PUBLIC src)
# The harmonic playback's sum (framework_plan.md, Section 133.4): on x86-64 a second copy built for AVX2 and FMA, which
# harmonic_sum.cpp chooses at run time on the processors and systems that have them; that file includes nothing the
# rest of the engine shares, so no code built for AVX2 reaches a processor without it.
if(CMAKE_SYSTEM_PROCESSOR MATCHES "^(x86_64|AMD64|amd64|x64|X64)$")
    target_sources(engine_core PRIVATE src/harmonic_sum_avx2.cpp)
    target_compile_definitions(engine_core PRIVATE SCM_HARMONIC_AVX2)
    if(MSVC)
        set_source_files_properties(src/harmonic_sum_avx2.cpp PROPERTIES COMPILE_OPTIONS "/arch:AVX2")
    else()
        set_source_files_properties(src/harmonic_sum_avx2.cpp PROPERTIES COMPILE_OPTIONS "-mavx2;-mfma")
    endif()
endif()
"""),
    ],
    "engine/diagnostics/dsp_checks.cpp": [
        ("""#include "harmonics.h"
#include "ingest.h"
""",
         """#include "harmonic_sum.h"
#include "harmonics.h"
#include "ingest.h"
"""),
        ("""    check_spectrum_requests();
""",
         """    check_harmonic_sum_and_budget();
    check_spectrum_requests();
"""),
        ("""static void check_spectrum_requests() {
""",
         """// The harmonic playback's sum by four interleaved chains (framework_plan.md, Section 133.4): the portable copy and the
// copy in use (AVX2 and FMA where the processor has them) against a long double sum of the same harmonics, for one to
// 2047 harmonics, with and without fade weights, relative to the sum of |C_k|; and the harmonics' budget across the
// sources: two 30 Hz harmonic tables at 192 kHz share 2047 a frame, one plays its 2047, and at 48 kHz two play in full.
static void check_harmonic_sum_and_budget() {
    std::printf("harmonic playback: four chains, the AVX2 and FMA copy, the budget (plan Section 133.4)\\n");
    std::printf("  the copy in use: %s\\n", harmonic_sum_uses_avx2() ? "AVX2 and FMA" : "the portable code");
    uint64_t seed = 12345;
    auto next = [&]() {  // a uniform value in [-1, 1)
        seed = seed * 6364136223846793005ULL + 1442695040888963407ULL;
        return static_cast<double>(seed >> 11) / 4503599627370496.0 - 1.0;
    };
    std::vector<double> c(2 * kMaxCycleHarmonics), w(kMaxCycleHarmonics);
    for (double& x : c) x = next();
    for (double& x : w) x = 0.5 + 0.5 * next();
    double worst_generic = 0.0, worst_used = 0.0, worst_apart = 0.0;
    for (uint32_t K : {1u, 2u, 3u, 4u, 5u, 7u, 64u, 863u, 864u, 2047u}) {
        double l1 = 0.0;
        for (uint32_t k = 0; k < K; ++k) l1 += std::hypot(c[2 * k], c[2 * k + 1]);
        for (uint32_t k0 : {UINT32_MAX, 1u, K > 6 ? K - 5 : 1u, K > 230 ? K - 229 : 1u}) {
            for (int p = 0; p < 7; ++p) {
                const long double phi = 2.0L * 3.141592653589793238462643383279502884L * (p + 0.37L) / 7.0L;
                const double zr = static_cast<double>(cosl(phi)), zi = static_cast<double>(sinl(phi));
                long double ref = 0.0L;
                for (uint32_t k = 1; k <= K; ++k) {
                    const long double v = k >= k0 ? w[k - k0] : 1.0L;
                    ref += v * (c[2 * (k - 1)] * cosl(k * phi) - c[2 * (k - 1) + 1] * sinl(k * phi));
                }
                const double a = harmonic_sum_generic(c.data(), K, k0, w.data(), zr, zi);
                const double b = harmonic_sum(c.data(), K, k0, w.data(), zr, zi);
                worst_generic = std::max(worst_generic, static_cast<double>(std::fabs(a - ref)) / l1);
                worst_used = std::max(worst_used, static_cast<double>(std::fabs(b - ref)) / l1);
                worst_apart = std::max(worst_apart, std::fabs(a - b) / l1);
            }
        }
    }
    check("the portable copy against long double, over sum |C| (below 1e-13)", worst_generic < 1e-13 ? 0 : 1, 0, 0);
    check("the copy in use against long double, over sum |C| (below 1e-13)", worst_used < 1e-13 ? 0 : 1, 0, 0);
    check("the two copies apart, over sum |C| (below 1e-13)", worst_apart < 1e-13 ? 0 : 1, 0, 0);
    std::printf("    largest differences: portable %.3g, in use %.3g, apart %.3g\\n", worst_generic, worst_used,
                worst_apart);
    // the budget: a square's table at 30 Hz, 2047 harmonics below 0.45 fs at 192 kHz (0.45 x 192000 / 30 = 2880)
    std::vector<float> sq(4096);
    for (size_t i = 0; i < sq.size(); ++i) sq[i] = i < sq.size() / 2 ? 0.5f : -0.5f;
    std::vector<float> out(480 * 2);
    for (int n_src : {1, 2}) {
        Generator g;
        gen_init(&g, 1, 192000);
        for (int i = 0; i < n_src; ++i)
            gen_add_table(&g, 1, sq.data(), 4096, TABLE_HARMONIC, 30.0, 0.25, 0, UINT64_MAX, 0);
        gen_render(&g, 0, 480, out.data());
        char name[160];
        std::snprintf(name, sizeof(name), "%d source(s) at 30 Hz, 192 kHz: harmonics a frame (budget 2047)", n_src);
        check(name, g.harmonics_frame, n_src == 1 ? 2047 : 2046, 0);
        std::snprintf(name, sizeof(name), "  the first source's band lowered by the budget (1 = lowered)");
        check(name, g.src[0].budget_cut > 0.0 ? 1 : 0, n_src == 1 ? 0 : 1, 0);
        gen_free(&g);
    }
    {
        Generator g;
        gen_init(&g, 1, 48000);
        for (int i = 0; i < 2; ++i) gen_add_table(&g, 1, sq.data(), 4096, TABLE_HARMONIC, 30.0, 0.25, 0, UINT64_MAX, 0);
        gen_render(&g, 0, 480, out.data());
        check("2 sources at 30 Hz, 48 kHz: harmonics a frame, 720 each in full (budget 8188)", g.harmonics_frame, 1440,
              0);
        gen_free(&g);
    }
}

static void check_spectrum_requests() {
"""),
    ],
}


def main():
    for path, edits in EDITS.items():
        p = pathlib.Path(path)
        raw = p.read_bytes()
        if b"\0" in raw:
            raise SystemExit(f"{path}: a NUL byte, the file was read stale")
        crlf = b"\r\n" in raw
        text = raw.decode("utf-8").replace("\r\n", "\n")
        for old, new in edits:
            if text.count(old) != 1:
                raise SystemExit(f"{path}: not found once: {old[:80]!r}")
            text = text.replace(old, new)
        if crlf:
            text = text.replace("\n", "\r\n")
        p.write_bytes(text.encode("utf-8"))
        print("edited", path, len(edits))


if __name__ == "__main__":
    main()
