"""C9 (performance_review.md, "Suggested optimizations"): meas_peak_frequency (gateway/src/measure.cpp) transformed a
constant trace, digital silence among them, at 4 x 2^ceil(log2 n) points (8 388 608 and 224 MiB of arrays for 10 s at
192 kHz) only to find every bin zero and return NaN; the main readout calls it for every channel whose spectrum gives no
fundamental, up to five times a second under the gateway's lock. The minimum and maximum are now tracked in the mean's
loop and a constant trace returns NaN before anything is allocated. For a trace of float samples (every trace the
gateway holds) the result is the same as before: n equal float values sum exactly below 2^29 frames, so the old mean
equalled every sample and the old transform was all zeros. Only a constant trace of doubles whose mean rounds gave
anything else: the frequency of a side lobe of the rounding residue, where NaN is what the function's comment promises.
main_check gains three constant traces. Argument: the repository root.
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


edit("gateway/src/measure.cpp", [
    ("""    const uint64_t nfft = 4 * pow2;
    double mean = 0.0;
    for (uint64_t i = 0; i < n; ++i) mean += y[i];
    mean /= static_cast<double>(n);""",
     """    const uint64_t nfft = 4 * pow2;
    double mean = 0.0, mx = y[0], mn = y[0];
    for (uint64_t i = 0; i < n; ++i) {
        mean += y[i];
        mx = std::max(mx, y[i]);
        mn = std::min(mn, y[i]);
    }
    // A constant trace, digital silence among them, holds no line: NaN without the transform and its arrays, 224 MiB
    // for 10 s at 192 kHz (performance_review.md, "Suggested optimizations", C9).
    if (mx == mn) return kNaN;
    mean /= static_cast<double>(n);"""),
])

edit("gateway/checks/main_check.cpp", [
    ("""        check_num("crossing_frequency " + nm, meas_crossing_frequency(y.data(), frames, 48000.0, kNaN), D(v, "crossing"), 0, 1e-9);
    }
""",
     """        check_num("crossing_frequency " + nm, meas_crossing_frequency(y.data(), frames, 48000.0, kNaN), D(v, "crossing"), 0, 1e-9);
    }
    // A constant trace holds no line, digital silence and a constant offset alike (performance_review.md, "Suggested
    // optimizations", C9): NaN, found before any transform.
    for (const double v0 : {0.0, 0.25, -1.0 / 32768.0}) {
        const std::vector<double> y(4096, v0);
        check_num("peak_frequency of a constant " + num_text(v0), meas_peak_frequency(y.data(), y.size(), 48000.0), kNaN, 0);
    }
"""),
])
