"""C1, C2 (performance_review.md, "Suggested optimizations"; framework_plan.md, Section 104): the latest-frame spectrum
no longer transforms segments that cannot be published. live.cpp publishes the newest segment once it ends at least
P = min_publish_frames after the end last published; every segment ending before that would be overwritten unseen.
Before each feed live.cpp now sets the Welch's skip_before to that end (latest-frame mode, not triggered, P > 0, after
a first publication), and welch_feed leaves out the transform of a segment ending before it, after checking it for
clipping as before, so the count of rejected segments stays. And since the publication follows the feed, only the last
segment a feed completes can stay in the accumulator: with skip_ahead set (the same mode) and no overload rejection,
welch_feed transforms only that one (with rejection the last could be clipped and an earlier one stay, so it does not
look ahead). The segment that stays is transformed as before, so the published spectra, their cross rows and their
counts stay bit for bit; only Hold keeps the spectrum last published, where it took one up to a publication interval
newer. core_checks gains check_latest_frame_skip: two Welch fed the same frames under the publication rule, one
skipping, publish the same ends and the same spectra, with and without overload rejection. Argument: the repository
root.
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


edit("engine/src/spectrum.h", [
    ("""    uint64_t rejected;    // segments left out since the average started, for a clipped sample (reject_overload)
""",
     """    uint64_t rejected;    // segments left out since the average started, for a clipped sample (reject_overload)
    uint64_t skip_before; // latest-frame mode: a segment ending before this index is checked for clipping but not
                          // transformed, since a later one is published first; live.cpp sets it before each feed, 0:
                          // none (framework_plan.md, Section 104)
    uint64_t skipped;     // segments so left untransformed since the average started
    bool skip_ahead;      // latest-frame mode published after the feed, without overload rejection: of the segments a
                          // feed completes only the last can stay, so the others are not transformed; live.cpp sets it
"""),
])

edit("engine/src/spectrum.cpp", [
    ("""    const uint32_t n = s->cfg.nfft, ch = s->cfg.channels;
    uint32_t done = 0;
    for (uint64_t f = 0; f < n_frames; ++f) {""",
     """    const uint32_t n = s->cfg.nfft, ch = s->cfg.channels;
    uint32_t done = 0;
    // With skip_ahead, the frame at which this feed's last segment completes: only that one can stay in acc after the
    // feed, so the segments completing before it are not transformed (framework_plan.md, Section 104). The first
    // completes when fill reaches n, the others every hop frames after it.
    uint64_t f_last = UINT64_MAX;
    if (s->skip_ahead && s->cfg.average == AVG_NONE && !s->cfg.reject_overload && s->fill + n_frames >= n) {
        const uint64_t f0 = n - s->fill - 1;
        f_last = f0 + (n_frames - 1 - f0) / s->cfg.hop * s->cfg.hop;
    }
    for (uint64_t f = 0; f < n_frames; ++f) {"""),
    ("""    s->segments = 0;
    s->rejected = 0;
    s->fill = 0;
    s->have_index = false;""",
     """    s->segments = 0;
    s->rejected = 0;
    s->skip_before = 0;
    s->skipped = 0;
    s->fill = 0;
    s->have_index = false;"""),
    ("""                if (clipped) {
                    ++s->rejected;
                } else {
                    process_segment(s);
                    ++done;
                }""",
     """                if (clipped) {
                    ++s->rejected;
                } else if (s->cfg.average == AVG_NONE &&
                           (s->seg_first_index + n < s->skip_before || (f_last != UINT64_MAX && f != f_last))) {
                    ++s->skipped;  // a later segment is published first: this one's transform would go unseen
                } else {
                    process_segment(s);
                    ++done;
                }"""),
])

edit("engine/src/live.cpp", [
    ("""        if (L->spectrum_on && L->welch_ready && !L->spectrum_triggered) {
            if (pc->after_break) welch_break(&L->welch);
            welch_feed(&L->welch, data, pc->frames, pc->first_index);
        }""",
     """        if (L->spectrum_on && L->welch_ready && !L->spectrum_triggered) {
            if (pc->after_break) welch_break(&L->welch);
            // The latest-frame mode publishes the first segment ending min_publish_frames after the end last published
            // (below); the segments ending before it would be overwritten unseen, so they are not transformed
            // (framework_plan.md, Section 104; performance_review.md, C1).
            L->welch.skip_before =
                L->welch.cfg.average == AVG_NONE && L->min_publish_frames > 0 && L->last_spectrum_end > 0
                    ? L->last_spectrum_end + L->min_publish_frames
                    : 0;
            L->welch.skip_ahead = L->welch.cfg.average == AVG_NONE && L->min_publish_frames > 0;
            welch_feed(&L->welch, data, pc->frames, pc->first_index);
        }"""),
])

CHECK = r"""
// The latest-frame spectrum leaves out the transforms that cannot be published (framework_plan.md, Section 104): two
// Welch fed the same frames, both published by live.cpp's rule (the newest segment, once it ends at least P frames
// after the end last published), one told to skip what cannot be published, publish the same ends and bit for bit the
// same spectra. At 48 kHz, 1024 points, a hop of 32 frames (96.875 %), P = 1600 frames (a thirtieth of a second), two
// channels of a tone in noise, fed in packets of 480 frames for 2 s: a publication at every fourth packet boundary,
// 1920 frames apart, 50 in all. Without overload rejection the skipping one transforms only each feed's last segment
// that can stay, one in 60; with rejection and a clipped sample every 7001 frames it transforms every segment from
// P after the last publication on, 11 in 60, and rejects the same segments.
static void check_latest_frame_skip() {
    std::printf("spectrum: the latest-frame mode skips the transforms it cannot publish\n");
    for (int reject = 0; reject < 2; ++reject) {
        const uint32_t n = 1024, hop = 32, ch = 2;
        const uint64_t P = 1600, total = 96000, packet = 480;
        WelchConfig wc = {n, hop, ch, WIN_HANN, 48000.0, true, AVG_NONE, 0, reject != 0, false};
        Welch a, b;
        welch_init(&a, &wc);
        welch_init(&b, &wc);
        std::vector<float> x(total * ch);
        uint64_t lcg = 99;
        for (uint64_t i = 0; i < total; ++i)
            for (uint32_t c = 0; c < ch; ++c) {
                lcg = lcg * 6364136223846793005ull + 1442695040888963407ull;
                const double noise = static_cast<double>(lcg >> 11) / 4503599627370496.0 - 1.0;
                const double t = static_cast<double>(i) / 48000.0;
                double v = 0.3 * std::sin(2.0 * kPiD * 1000.0 * (c + 1) * t) + 1e-3 * noise;
                if (reject && i % 7001 == 3000 && c == 1) v = 1.0;  // a clipped sample now and then
                x[i * ch + c] = static_cast<float>(v);
            }
        uint64_t last_a = 0, last_b = 0, pubs = 0, same = 0, ends = 0, mismatch = 0, done_a = 0;
        std::vector<double> pa(n / 2 + 1), pb(n / 2 + 1);
        for (uint64_t f = 0; f < total; f += packet) {
            a.skip_before = last_a > 0 ? last_a + P : 0;
            a.skip_ahead = true;
            done_a += welch_feed(&a, x.data() + f * ch, packet, f);
            welch_feed(&b, x.data() + f * ch, packet, f);
            const bool pub_a = a.segments > 0 && a.acc_end_index != last_a && a.acc_end_index >= last_a + P;
            const bool pub_b = b.segments > 0 && b.acc_end_index != last_b && b.acc_end_index >= last_b + P;
            if (pub_a != pub_b) {  // one publishes and the other not
                ++mismatch;
                if (pub_a) last_a = a.acc_end_index;
                if (pub_b) last_b = b.acc_end_index;
                continue;
            }
            if (!pub_a) continue;
            ++pubs;
            ends += a.acc_end_index == b.acc_end_index;
            bool eq = true;
            for (uint32_t c = 0; c < ch; ++c) {
                welch_power(&a, c, pa.data());
                welch_power(&b, c, pb.data());
                eq = eq && std::memcmp(pa.data(), pb.data(), pa.size() * sizeof(double)) == 0;
            }
            same += eq;
            last_a = a.acc_end_index;
            last_b = b.acc_end_index;
        }
        const char* tag = reject ? "with overload rejection" : "without overload rejection";
        char what[160];
        std::snprintf(what, sizeof(what), "%s: packets where only one of the two published", tag);
        check(what, static_cast<double>(mismatch), 0.0, 0);
        std::snprintf(what, sizeof(what), "%s: publications at the same ends (of %llu)", tag,
                      static_cast<unsigned long long>(pubs));
        check(what, static_cast<double>(ends), static_cast<double>(pubs), 0);
        std::snprintf(what, sizeof(what), "%s: published spectra bit for bit the same", tag);
        check(what, static_cast<double>(same), static_cast<double>(pubs), 0);
        if (!reject) {
            std::snprintf(what, sizeof(what), "%s: publications, one every 1920 frames (50)", tag);
            check(what, static_cast<double>(pubs), 50.0, 0);
        }
        std::snprintf(what, sizeof(what), "%s: segments rejected alike", tag);
        check(what, static_cast<double>(a.rejected), static_cast<double>(b.rejected), 0);
        if (!reject) {  // one transform per publication, and one in the packet before the first: 51 of 2969 segments
            std::snprintf(what, sizeof(what), "%s: transforms by the skipping one (51 of 2969 segments)", tag);
            check(what, static_cast<double>(done_a), 51.0, 0);
        } else {  // the segments from P after the last publication to the next packet boundary: at most 11 each
            std::snprintf(what, sizeof(what), "%s: transforms by the skipping one, at most 11 a publication (1 = yes)",
                          tag);
            check(what, done_a <= 11 * pubs + 11 ? 1.0 : 0.0, 1.0, 0);
        }
        std::snprintf(what, sizeof(what), "%s: every segment transformed, skipped or rejected (2969)", tag);
        check(what, static_cast<double>(done_a + a.skipped + a.rejected), 2969.0, 0);
        welch_free(&a);
        welch_free(&b);
    }
}
"""

edit("engine/diagnostics/core_checks.cpp", [
    ("""// ---- oscillator""", CHECK.lstrip("\n") + """
// ---- oscillator"""),
    ("""    check_complete_average_published();
""", """    check_complete_average_published();
    check_latest_frame_skip();
"""),
])
