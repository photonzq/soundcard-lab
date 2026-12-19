"""C4, its engine part (performance_review.md, "Suggested optimizations"; framework_plan.md, Section 104): with overload
rejection on, welch_feed read every completed segment again for a clipped sample, so each sample was read nfft / hop
times (32 at 96.875 % overlap). The newest clipped sample's index is now kept while the segment fills (clip_end, 1 plus
that index), and a segment clipped exactly when clip_end lies past its first index: one comparison, the same segments
rejected. A break or a clear forgets it, since the samples before them are in no later segment. core_checks gains
check_clip_scan: the rejected count against a direct test of every segment, across a break and a restart of the indices.
Run after fix_c1c2_skip.py (the same block of welch_feed). Argument: the repository root.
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
    uint64_t clip_end;    // reject_overload: 1 + the index of the newest sample at or above 0.999 FS fed since the
                          // last break or clear, 0 for none; a segment clipped when it lies past the segment's first
"""),
])

edit("engine/src/spectrum.cpp", [
    ("""    s->segments = 0;
    s->rejected = 0;
    s->skip_before = 0;""",
     """    s->segments = 0;
    s->rejected = 0;
    s->clip_end = 0;
    s->skip_before = 0;"""),
    ("""void welch_break(Welch* s) {
    s->fill = 0;""",
     """void welch_break(Welch* s) {
    s->fill = 0;
    s->clip_end = 0;  // the samples before a break are in no later segment"""),
    ("""        for (uint32_t c = 0; c < ch; ++c) s->segment[size_t{c} * n + s->fill] = fr[c];
        if (++s->fill == n) {""",
     """        for (uint32_t c = 0; c < ch; ++c) s->segment[size_t{c} * n + s->fill] = fr[c];
        if (s->cfg.reject_overload)  // the newest clipped sample, so that a segment's test is one comparison
            for (uint32_t c = 0; c < ch; ++c)
                if (!(std::fabs(fr[c]) < 0.999f)) s->clip_end = first_index + f + 1;
        if (++s->fill == n) {"""),
    ("""                // a segment that clipped is counted and left out, when the user asks for it (Section 51)
                bool clipped = false;
                if (s->cfg.reject_overload)
                    for (size_t i = 0; i < size_t{n} * ch && !clipped; ++i) clipped = !(std::fabs(s->segment[i]) < 0.999f);""",
     """                // a segment that clipped is counted and left out, when the user asks for it (Section 51): it holds
                // a clipped sample exactly when the newest one lies at or after its first frame (framework_plan.md,
                // Section 104), where every sample of the segment used to be read again
                const bool clipped = s->cfg.reject_overload && s->clip_end > s->seg_first_index;"""),
])

CHECK = r"""
// Overload rejection by the newest clipped sample (framework_plan.md, Section 104): the segments a linear average of
// 1024 points and a hop of 256 rejects are those holding a sample at or above 0.999 FS, counted directly segment by
// segment; two channels of a tone with a clipped sample at 40 places, fed in packets of 333 frames, a gap of 5000
// frames after frame 20 000, and a restart of the indices at 0 after frame 35 000.
static void check_clip_scan() {
    std::printf("spectrum: overload rejection from the newest clipped sample\n");
    const uint32_t n = 1024, hop = 256, ch = 2;
    WelchConfig wc = {n, hop, ch, WIN_HANN, 48000.0, true, AVG_LINEAR, 0, true, false};
    Welch w;
    welch_init(&w, &wc);
    const uint64_t total = 50000;
    std::vector<float> x(total * ch);
    uint64_t lcg = 5;
    std::vector<bool> clip(total, false);
    for (uint64_t i = 0; i < total; ++i)
        for (uint32_t c = 0; c < ch; ++c) x[i * ch + c] = static_cast<float>(0.5 * std::sin(0.01 * i + c));
    for (int k = 0; k < 40; ++k) {
        lcg = lcg * 6364136223846793005ull + 1442695040888963407ull;
        const uint64_t i = (lcg >> 20) % total;
        x[i * ch + (k & 1)] = (k % 3 == 0) ? -1.0f : 1.0f;
        clip[i] = true;
    }
    // the three runs, as (first frame of the data, its index, frames): the gap and the restart are breaks
    const uint64_t runs[3][3] = {{0, 0, 20000}, {20000, 25000, 15000}, {35000, 0, 15000}};
    uint64_t expected = 0, segs = 0;
    for (const auto& r : runs) {
        for (uint64_t f = 0; f < r[2]; f += 333)
            welch_feed(&w, x.data() + (r[0] + f) * ch, std::min<uint64_t>(333, r[2] - f), r[1] + f);
        for (uint64_t start = 0; start + n <= r[2]; start += hop) {  // the run's segments, tested directly
            bool hit = false;
            for (uint64_t i = start; i < start + n && !hit; ++i) hit = clip[r[0] + i];
            expected += hit;
            ++segs;
        }
    }
    check("segments rejected, against a direct test of each", static_cast<double>(w.rejected),
          static_cast<double>(expected), 0);
    check("segments averaged and rejected, all of them", static_cast<double>(w.segments + w.rejected),
          static_cast<double>(segs), 0);
    check("some segments rejected and some kept (1 = yes)", expected > 0 && expected < segs ? 1.0 : 0.0, 1.0, 0);
    welch_free(&w);
}
"""

edit("engine/diagnostics/core_checks.cpp", [
    ("""// ---- oscillator""", CHECK.lstrip("\n") + """
// ---- oscillator"""),
    ("""    check_latest_frame_skip();
""", """    check_latest_frame_skip();
    check_clip_scan();
"""),
])
