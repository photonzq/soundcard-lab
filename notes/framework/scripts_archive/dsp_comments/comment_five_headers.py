"""Comments, citations and the sources of constants for the five engine headers that the five reviewers' file lists
left out: demod.h, playback.h, seqlock.h, harmonic_sum.h and gen_mod_coeffs.h (with the same text put into
modulation/integrator_coefficients.py's template, which writes gen_mod_coeffs.h). Comments only. Sources read for
them: IEEE Std 1241-2010 Annex B.1 (pp. 108-109, the repository's copy); Boehm 2012 (the authors' version, Figures 1
and 6, Section 2); Linux v6.12 include/linux/seqlock.h; the C++20 draft N4861 ([intro.races] paragraph 21,
[atomics.fences] paragraph 2); Boost 1.86.0 polynomial_horner3_8.hpp; the Intel SDM 325462-093 Vol. 3A Table 14-1;
framework_plan.md Sections 48.2 and 133.2. Keeps each file's line ends; refuses unless each passage occurs once. Run
from the repository root.
"""
import sys

GEN_MOD_BLOCK = [
    "//",
    "// Why the FIR (the derivation in integrator_coefficients.py's docstring): the running sum acc[n] = acc[n - 1] + x[n]",
    "// has the response 1 / (1 - exp(-i w)) = exp(i w / 2) / (2 i sin(w / 2)) at w = 2 pi f / fs, while the integral of a",
    "// signal counted in frames has 1 / (i w): the running sum is too large by (w / 2) / sin(w / 2), 1.7 % at 0.1 fs and",
    "// 16.5 % at 0.3 fs, and leads by half a frame. A symmetric FIR of even length L has exp(-i w (L - 1) / 2) A(w) with",
    "// A(w) = sum_{k=0}^{L/2-1} 2 c_k cos(w (k + 1/2)), where c_k = kModFir[L/2 + k] = kModFir[L/2 - 1 - k]; with",
    "// A(w) = 2 sin(w / 2) / w the FIR and the running sum together give exp(-i w (L/2 - 1)) / (i w), the integral",
    "// L/2 - 1 = 15 frames late (kModFirDelay). The c_k are the least-squares fit of A(w) to that target on 8001",
    "// frequencies from 0 to 0.30 fs (numpy.linalg.lstsq). For the taps below, scripts_archive/dsp_comments/",
    "// gen_mod_coeffs_check.py finds the largest relative error of the whole against the late integral 4.5e-11 up to",
    "// 0.10 fs, 5.7e-11 up to 0.20 fs and 4.4e-10 up to 0.30 fs (the plan's Table 237 quotes 4.3e-10), and 1.5e-2 up to",
    "// 0.40 fs, beyond the fitted band; a DC gain of 1 - 4.1e-11; a delay from the phase at 1e-4 fs of 15.000000 frames;",
    "// and no response at fs/2, as for every symmetric FIR of even length (each cos(pi (k + 1/2)) is 0). The script's",
    "// fit, run with NumPy 2.3.5, gives these taps bit for bit.",
]

EDITS = {
    "engine/src/demod.h": [
        ("""// demodulated against the same phi and divided, so phi need not be exact.
#pragma once""",
         """// demodulated against the same phi and divided, so phi need not be exact.
//
// The fit is the known-frequency least-squares sine fit of IEEE Std 1241-2010, "IEEE Standard for Terminology and
// Test Methods for Analog-to-Digital Converters", Annex B.1, https://doi.org/10.1109/IEEESTD.2011.5692956: Eq. (B.1)
// on p. 108 minimises sum_n (x[n] - A0 cos(2 pi f0 t_n) - B0 sin(2 pi f0 t_n) - C0)^2, and Eq. (B.6) on p. 109 is its
// solution by the normal equations, s0 = (D0^T D0)^(-1) D0^T x, with the columns cos, sin and 1 in D0 (Eq. (B.2)).
// Here the phase 2 pi f0 t_n is phi(n) above, and two things differ. Each squared difference is weighted by the Hann
// window w[n] (its periodic form, demod.cpp), so that the normal equations become D^T W D s = D^T W x with
// W = diag(w): the weighted Gram matrix D^T W D is (cc, cs; cs, ss) of struct Demod and D^T W x is (sum_c, sum_s),
// and other tones of the input leak into the fit only through the Hann window's low side lobes, not through the
// rectangular window's that the unweighted sums of Eq. (B.1) imply. And there is no constant term C0: a constant d
// in x adds d sum w cos(phi) and d sum w sin(phi) to the right-hand side, sums that the window keeps small once it
// spans a few periods of the reference. demod_result solves the 2 x 2 system by Cramer's rule, refusing a nearly
// singular one (demod.cpp).
#pragma once"""),
        ("""struct DemodRef {
    uint64_t index0;
    uint64_t phase0;
    uint64_t step;
    double extra_rad;
};""",
         """struct DemodRef {
    uint64_t index0;   // the input frame at which the reference has the phase phase0
    uint64_t phase0;   // the reference's 64-bit phase there (2^64 = one cycle, nco.h)
    uint64_t step;     // its advance per frame, f / fs x 2^64 (nco_step, nco.h)
    double extra_rad;  // a phase in radians added at every frame (for an output reference, Delta's fraction of a frame)
};"""),
        ("""    uint64_t frames;
};""",
         """    uint64_t frames;  // the frames summed, those inside the window
};"""),
        ("""// The amplitude A and phase theta of the weighted fit to A sin(phi + theta), both zero for an unresolved basis.""",
         """// The amplitude A and phase theta of the weighted fit to A sin(phi + theta), both zero for an unresolved basis.
// A is the peak amplitude, not the rms value, and theta the phase against sin(phi): with the fit's
// C cos(phi) + S sin(phi), A = hypot(C, S) and theta = atan2(C, S) (demod.cpp; IEEE 1241-2010, Eq. (B.9), p. 109, gives
// the same amplitude for its cosine form)."""),
    ],
    "engine/src/seqlock.h": [
        ("""// (framework plan, Eq. 8). The writer never waits; a reader copies again if its copy overlapped an update.
//
// The copy of the fields races with the writer by design, as in every seqlock; the sequence count tells the reader
// whether to keep it. ThreadSanitizer reports such copies, and the check runner accepts that.""",
         """// (framework plan, Eq. 8). The writer never waits; a reader copies again if its copy overlapped an update.
//
// The protocol is the seqlock of H.-J. Boehm, "Can seqlocks get along with programming language memory models?",
// Proceedings of the 2012 ACM SIGPLAN Workshop on Memory Systems Performance and Correctness (MSPC '12), pp. 12-20,
// 2012, https://doi.org/10.1145/2247684.2247688 (read in the authors' version, whose pages are cited). The reader is
// his Figure 6 (p. 5), the "seqlock reader with acquire fence": load the count with acquire, copy the fields, an
// acquire fence, load the count again with relaxed order, and keep the copy only if both loads saw the same even count
// (seq_read_begin and seq_read_valid below). The writer is the Linux kernel's seqcount writer (Linux v6.12,
// include/linux/seqlock.h, GPL-2.0: do_raw_write_seqcount_begin, lines 405-410, increments the count and then issues
// smp_wmb(); do_raw_write_seqcount_end, lines 426-431, issues smp_wmb() and then increments it), with a release fence
// and a release store in place of the two smp_wmb(); the kernel's reader likewise loads the count with acquire
// (__seqprop_sequence, lines 209-212) and, after the copy, issues smp_rmb() before comparing (do_read_seqcount_retry,
// lines 385-389). Unlike the kernel's read_seqcount_begin, which waits while the count is odd, seq_read_begin returns
// an odd count at once and seq_read_valid then refuses the copy, so that a reader never spins inside these functions.
// The 64-bit count does not wrap in practice: at 10^9 updates a second, 2^63 updates take 9.2e9 s, 292 years.
//
// The copy of the fields races with the writer by design, as in every seqlock; the sequence count tells the reader
// whether to keep it. ThreadSanitizer reports such copies, and the check runner accepts that. Formally the race is
// undefined behaviour: the fields are copied with plain loads while the writer may store to them, and the C++
// standard makes any data race between two conflicting accesses, at least one of them not atomic, undefined (C++20
// draft N4861, [intro.races] paragraph 21). Boehm's Figure 6 avoids it by reading the fields as relaxed atomics,
// which also gives the reader's acquire fence an atomic read through which it synchronizes with the writer (N4861,
// [atomics.fences] paragraph 2); his Figure 1 (p. 2) is the version with plain loads, which his Section 2 (p. 2)
// shows to be incorrect under that rule. Here a torn copy is always refused by the count, and the copied fields are
// plain so that they can be copied whole; making them relaxed atomics would remove the formal race at the cost of a
// field-by-field copy."""),
    ],
    "engine/src/harmonic_sum.h": [
        ("""// processors and systems that have them. The copies agree to rounding (about 1e-14 of the sum of |C_k|).""",
         """// processors and systems that have them. The copies agree to rounding (within 10^-13 of the sum of |C_k| by the
// checks, 2 to 4 x 10^-15 of it measured; below).
//
// The four chains are Eq. 514 (framework_plan.md, Section 133.2) with M = 4: sum_{k=1}^{K} C_k z^k =
// sum_{r=1}^{4} z^r sum_{j>=0} C_{r+4j} w^j with w = z^4, each inner sum by Horner's rule in w, so that the four chains
// of multiplications and additions do not wait for one another. The same split with two chains in x^2 is Boost.Math's
// "second order Horners rule" (Boost 1.86.0, boost/math/tools/detail/polynomial_horner3_8.hpp, line 8, and its
// evaluate_polynomial_c_imp for 8 coefficients, lines 90-106: two chains t[0] and t[1] in x2 = x * x, joined as
// t[0] x + t[1]; Boost Software License, Version 1.0). The figures (plan Section 133.2, Table 331;
// scripts_archive/harmonic_playback/harmonic_bench.cpp, built with g++ 13.3 and -O3 on the Linux test computer's
// Intel Core i7-7567U, for K = 864, 1728 and 2047 over 192 000 frames): one chain 3.30 to 3.38 ns a harmonic, four
// chains 1.22 to 1.26 ns, 2.7 times less, eight chains slower than four (SSE2's sixteen registers no longer hold eight
// chains), and AVX2 with fused multiply-add 0.95 ns, 1.29 times less again. Every method stays within 2 to 4 parts in
// 10^15 of sum_k |C_k| of a long double reference, and dsp_checks (check_harmonic_sum_and_budget) requires each copy,
// and the two copies against each other, to stay below 10^-13 of it. A fused multiply-add rounds once where the
// portable copy rounds twice, so the AVX2 copy's waveform differs from the portable one in its last bits."""),
    ],
    "engine/src/gen_mod_coeffs.h": [
        ("""// a least-squares fit of 2 sin(w / 2) / w from 0 to 0.3 fs; do not edit by hand.
#pragma once""",
         "// a least-squares fit of 2 sin(w / 2) / w from 0 to 0.3 fs; do not edit by hand.\n" + "\n".join(GEN_MOD_BLOCK)
         + "\n#pragma once"),
    ],
    "engine/src/playback.h": [
        ("""constexpr uint32_t kPlaybackMaxChannels = 8;
constexpr uint64_t kPlaybackMinFrames = uint64_t{1} << 12;
constexpr uint64_t kPlaybackMaxFrames = uint64_t{1} << 22;""",
         """// Up to 8 channels in one ring, a design choice (framework_plan.md, Section 48.2, Table 92).
constexpr uint32_t kPlaybackMaxChannels = 8;
// The ring's capacity C in frames: the smallest power of two that holds T_r = 4 s at the output's rate, within
// 2^12 <= C <= 2^22 (plan Section 48.2, Eq. 180; playback_capacity_for below, which the gateway calls with
// kRingSeconds = 4.0 in gateway/src/stream_play.cpp). At 48 kHz 4 s are 192 000 frames, so C = 2^18 = 262 144 frames
// (5.46 s), 2 MiB for a stereo ring. The cap 2^22 = 4 194 304 frames holds 4 s up to 4 194 304 / 4 = 1 048 576 Hz,
// so that it binds only above that rate, and the largest ring takes 2^22 x 8 channels x 4 bytes = 128 MiB; the floor
// 2^12 = 4096 frames holds 4 s only below 1024 Hz, so that it binds only there. The plan states both bounds without
// a reason: they are design choices.
constexpr uint64_t kPlaybackMinFrames = uint64_t{1} << 12;
constexpr uint64_t kPlaybackMaxFrames = uint64_t{1} << 22;"""),
        ("""struct PlaybackHeader {
    char magic[8];         // kPlaybackMagic""",
         """// The header: the fields the client writes once at creation, then the client's controls and the render thread's
// state, each group starting on its own 64-byte boundary (alignas(64)), and the frames after the header at the next
// 64-byte boundary (playback_data_offset; plan Section 48.2, Table 97). 64 bytes is the cache line of the x86-64
// processors (Intel 64 and IA-32 Architectures Software Developer's Manual, order number 325462-093, Vol. 3A,
// Chapter 14, Table 14-1, p. 14-2: a 64-byte line for the L1 data cache of the Core i7, Core 2 and Atom processors),
// so that a line holds the fields of one writer only, and the client's stores and the render thread's stores do not
// pull the same line back and forth between their cores.
struct PlaybackHeader {
    char magic[8];         // kPlaybackMagic"""),
        ("""// The smallest power of two of at least `seconds` at `sample_rate`, within the limits above.""",
         """// The smallest power of two of at least `seconds` at `sample_rate`, within the limits above (plan Eq. 180)."""),
        ("""inline float playback_gain(const PlaybackHeader* h, uint32_t c) {""",
         """// Each channel's gain travels as the 32 bits of a float in an atomic integer, copied with memcpy, so that the render
// thread reads a whole value the client wrote, without a lock. Relaxed order suffices for the gains and the routings:
// each is one value that depends on no other field, and the render thread fades from the old value to the new one
// over one block whenever it changes.
inline float playback_gain(const PlaybackHeader* h, uint32_t c) {"""),
    ],
    "notes/framework/scripts_archive/modulation/integrator_coefficients.py": [
        ("""        f"// a least-squares fit of 2 sin(w / 2) / w from 0 to {TOP} fs; do not edit by hand.",
        "#pragma once",""",
         """        f"// a least-squares fit of 2 sin(w / 2) / w from 0 to {TOP} fs; do not edit by hand.",
""" + "\n".join("        " + repr(line) + "," for line in GEN_MOD_BLOCK) + """
        "#pragma once","""),
    ],
}

for path, edits in EDITS.items():
    raw = open(path, "rb").read().decode("utf-8")
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    for old, new in edits:
        if text.count(old) != 1:
            sys.exit(f"refused: {path}: a passage found {text.count(old)} times: {old[:70]!r}")
    for old, new in edits:
        text = text.replace(old, new)
    open(path, "wb").write((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
    print("edited", path)
