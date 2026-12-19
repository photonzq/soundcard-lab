"""One-off edit after the review of the cross-spectrum (framework_plan.md, Section 101): the seven lines that the
review's edits made longer than 120 characters wrapped, two comments in engine/src/spectrum.cpp and five statements in
engine/diagnostics/spectrum_extras_checks.cpp. The words, the code and the checks' output are unchanged, except that
the second comment names Section 101.1 in place of Section 101.

Argument: the repository root.
"""
import sys
from pathlib import Path

EDITS = {
    "engine/src/spectrum.cpp": [
        ("""    // (framework_plan.md, Section 101.3): a narrow window, such as the default HFT144D, holds little of a delay near the
    // edge of the lags in a frame.
""", """    // (framework_plan.md, Section 101.3): a narrow window, such as the default HFT144D, holds little of a delay near
    // the edge of the lags in a frame.
"""),
        ("""        // Each channel's segment energy sum((w x)^2), the inverse transform at lag 0 of its two-sided |X_k|^2 (Parseval),
        // averaged with the products' own weights in every mode. The displayed power rows would not do: under Peak hold
        // they hold each bin's largest value and under the vector average the power of the complex mean, so that one
        // signal on both channels read below or far above 1 (framework_plan.md, Section 101).
""", """        // Each channel's segment energy sum((w x)^2), the inverse transform at lag 0 of its two-sided |X_k|^2
        // (Parseval), averaged with the products' own weights in every mode. The displayed power rows would not do:
        // under Peak hold they hold each bin's largest value and under the vector average the power of the complex
        // mean, so that one signal on both channels read below or far above 1 (framework_plan.md, Section 101.1).
"""),
    ],
    "engine/diagnostics/spectrum_extras_checks.cpp": [
        ("""                        const double v = level * g(rng) + 0.3 * std::sin(2.0 * 3.14159265358979323846 * 50.0 * i / n + phase);
""", """                        const double v =
                            level * g(rng) + 0.3 * std::sin(2.0 * 3.14159265358979323846 * 50.0 * i / n + phase);
"""),
        ("""            check("Hann, 75 %, a hold of 10 segments in the middle: equivalent count", welch_equivalent_segments(&w), want,
                  1e-9 * want);
""", """            check("Hann, 75 %, a hold of 10 segments in the middle: equivalent count", welch_equivalent_segments(&w),
                  want, 1e-9 * want);
"""),
        ("""            check("vector average, 30 triggered segments overlapping by half: counted independent", welch_equivalent_segments(&w),
                  30.0, 0.0);
""", """            check("vector average, 30 triggered segments overlapping by half: counted independent",
                  welch_equivalent_segments(&w), 30.0, 0.0);
"""),
        ("""    std::printf("9. the correlation forms take Hann whatever the spectrum's window; the phase transform is not divided\\n");
""", """    std::printf("9. the correlation forms take Hann whatever the spectrum's window;"
                " the phase transform is not divided\\n");
"""),
        ("""                const std::string what = std::string(win == WIN_HANN ? "spectrum's window Hann" : "spectrum's window HFT144D") +
                                         ", " + (phat ? "phase transform" : "plain") + ", a clean delay of 170 frames";
""", """                const std::string what =
                    std::string(win == WIN_HANN ? "spectrum's window Hann" : "spectrum's window HFT144D") + ", " +
                    (phat ? "phase transform" : "plain") + ", a clean delay of 170 frames";
"""),
    ],
}


def main():
    root = Path(sys.argv[1])
    for rel, edits in EDITS.items():
        path = root / rel
        text = path.read_text(encoding="utf-8")
        crlf = "\r\n" in text
        text = text.replace("\r\n", "\n")
        for old, new in edits:
            if text.count(old) != 1:
                sys.exit(f"{rel}: the text to replace is there {text.count(old)} times: {old[:70]!r}")
            text = text.replace(old, new)
        long_lines = [i + 1 for i, line in enumerate(text.split("\n")) if len(line) > 120]
        if crlf:
            text = text.replace("\n", "\r\n")
        path.write_bytes(text.encode("utf-8"))
        print(rel, "edited; lines over 120 characters now:", long_lines)


if __name__ == "__main__":
    main()
