"""The generator's arbitrary caps removed (plan Section 57, the user's picks): the file playback's gain (any finite
gain, the output's level limit stays), the pass-through's gain (no -60 dB floor; its gain limit, any finite value,
stays the ceiling), the pass-through's margin (up to half the input ring, as its latency), the native arbitrary table
(the 32-bit length only; the engine copies it from the client's mapping), and the cycle-mode table (any length; each
frame still sums at most 2047 harmonics, the render thread's budget, and none above 0.45 fs). The pages offer periodic
noise and multitone periods from 16 to 4194304 samples and a duty from 0 to 100 %. The MLS order stays 2 to 20, the
taps table's range. Run once from the repository's root; refuses if an anchor is missing."""

import re
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(".")


def patch(rel, pairs, counts=None):
    p = ROOT / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for i, (a, b) in enumerate(pairs):
        n = counts[i] if counts else 1
        if s.count(a) != n:
            raise SystemExit(f"{rel}: anchor found {s.count(a)} times (want {n}): {a[:70]!r}")
        s = s.replace(a, b)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("patched", rel)


patch("engine/src/gen_commands.h", [
    ("""constexpr uint32_t kMaxArbTable = 262144;         // ~5.46 s at 48 kHz (1 MB of float32)
constexpr uint32_t kMaxArbHarmonicTable = 4096;   // cycle mode (TABLE_HARMONIC): at most 2047 harmonics""",
     """// A table's length is limited only by its 32-bit field and memory (plan Section 57); in cycle mode any length is
// kept, and each frame sums at most kMaxCycleHarmonics of its harmonics (generator.h).
constexpr uint32_t kMaxArbTable = 0xFFFFFFFFu - 1u;"""),
])

patch("engine/src/generator.h", [
    ("""constexpr uint32_t kMaxSources = 16;
""", """constexpr uint32_t kMaxSources = 16;
// A cycle-mode table keeps all its harmonics; each frame sums at most this many (the render thread's budget, as the
// 4096-sample table of before allowed; plan Section 57) and none above 0.45 fs.
constexpr uint32_t kMaxCycleHarmonics = 2047;
"""),
])

patch("engine/src/gen_commands.cpp", [
    ("""            if (r->table_len < 3 || r->table_len > kMaxArbHarmonicTable)
                REFUSE("cycle table: 3 to 4096 samples");""",
     """            if (r->table_len < 3) REFUSE("cycle table: at least 3 samples");"""),
])

patch("engine/src/generator.cpp", [
    ("""    uint32_t K = s->n_coef;
    const double kmax = 0.45 / f;
    if (kmax < K) K = static_cast<uint32_t>(kmax);""",
     """    // at most the harmonics below 0.45 fs, and kMaxCycleHarmonics a frame (the render thread's budget; plan Section 57)
    uint32_t K = s->n_coef < kMaxCycleHarmonics ? s->n_coef : kMaxCycleHarmonics;
    const double kmax = 0.45 / f;
    if (kmax < K) K = static_cast<uint32_t>(kmax);"""),
])

patch("engine/apps/engine_main.cpp", [
    ("""                    if (r->args[1] > 10.0 * (1.0 + 1e-9)) {
                        DETAIL("requested: stream gain %.2f dB; at most +20 dB", 20.0 * std::log10(r->args[1]));
                        fail(r, &status, 3, "gain above +20 dB");
                        break;
                    }""",
     """                    if (!(std::isfinite(r->args[1]) && r->args[1] >= 0.0)) {  // any gain (plan Section 57)
                        DETAIL("requested: stream gain %g (linear); it must be finite and not negative", r->args[1]);
                        fail(r, &status, 3, "gain not a finite number");
                        break;
                    }"""),
    ("""                    if (q.amplitude > 0.0 && q.amplitude < 1e-3 * (1.0 - 1e-9)) {
                        fail(r, &status, 3, "gain below -60 dB");
                        break;
                    }
""", ""),
    ("""                if (!(margin > 0.0 && margin <= 0.05)) {
                    fail(r, &status, 3, "margin not in 0 to 50 ms");
                    break;
                }""",
     """                if (!(margin > 0.0 && margin <= 0.5 * o.ring_seconds)) {  // as the latency (plan Section 57)
                    DETAIL("requested: margin %g s; above 0 and at most half the input ring, %g s", margin,
                           0.5 * o.ring_seconds);
                    fail(r, &status, 3, "margin out of range");
                    break;
                }"""),
    ("""                if (!(glim >= -60.0 && glim <= 40.0)) {
                    fail(r, &status, 3, "gain limit not in -60 to 40 dB");
                    break;
                }""",
     """                if (!std::isfinite(glim)) {  // any gain limit (plan Section 57)
                    fail(r, &status, 3, "gain limit not a number");
                    break;
                }"""),
])

patch("frontend/web/generator.html", [
    ('<input id="d-gain" data-kind="pass" type="number" min="-60" max="40" step="0.5" value="0">',
     '<input id="d-gain" data-kind="pass" type="number" step="0.5" value="0">'),
    ('<input id="d-str-gain" type="number" min="-60" max="20" step="0.5" value="0">',
     '<input id="d-str-gain" type="number" step="0.5" value="0">'),
    ('<input id="d-plimit" type="number" min="-60" max="40" step="1" value="0">',
     '<input id="d-plimit" type="number" step="1" value="0">'),
    ('<input id="d-duty" data-kind="wave" type="number" min="1" max="99" step="any" value="50">',
     '<input id="d-duty" data-kind="wave" type="number" min="0" max="100" step="any" value="50">'),
])

# the periodic noise's and the multitone's period: 16 to 4194304 samples (the engine takes any power of two from 16)
SMALL = (16, 32, 64, 128, 256, 512, 1024, 2048)
LARGE = (524288, 1048576, 2097152, 4194304)
for rel, sel, ind in (("frontend/web/generator.html", "d-period", "            "),
                      ("frontend/web/index.html", "src-period", "                    ")):
    head = f'<select id="{sel}" data-kind="periodic multitone">\n'
    first = f'{ind}<option value="4096">4096</option>\n'
    last = f'{ind}<option value="262144">262144</option>\n'
    patch(rel, [
        (head + first, head + "".join(f'{ind}<option value="{n}">{n}</option>\n' for n in SMALL) + first),
        (last + ind[:-4] + "</select>\n" + ind[:-4] + f'<label for="{sel.split("-")[0]}-order"',
         last + "".join(f'{ind}<option value="{n}">{n}</option>\n' for n in LARGE) + ind[:-4] + "</select>\n" +
         ind[:-4] + f'<label for="{sel.split("-")[0]}-order"'),
    ])

patch("gateway/src/generator.cpp", [
    ("""    // If a long WAV/recording exceeds the cycle harmonic limit (4096 samples) while sub==0, default to native loop.
    if (s.sub == 0 && prep.samples.size() > kMaxArbHarmonicTable) s.sub = 1;""",
     """    // A long WAV or recording uploaded while the row is in cycle mode starts as a native loop, which it nearly always
    // is; cycle mode stays available for a table of any length (plan Section 57).
    constexpr size_t kCycleDefaultMax = 4096;
    if (s.sub == 0 && prep.samples.size() > kCycleDefaultMax) s.sub = 1;"""),
])
