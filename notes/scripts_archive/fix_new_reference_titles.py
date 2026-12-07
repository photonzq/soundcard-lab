"""One-off edit: replace the descriptive titles of five new references with the titles and authors that Crossref and
the arXiv API return (checked 2026-12-07). Each old string must occur exactly once, or nothing is written.

Run:  python fix_new_reference_titles.py ../Soundcard_measurement_apps_survey.md
"""

import sys
from pathlib import Path

PAIRS = [
    ("- [DT3] R. Hawrami et al., CsI(Tl) crystal growth and performance, arXiv:2106.10403.",
     "- [DT3] R. Hawrami, A. Farsoni, H. Sabet, D. Szydel et al., \"Growth and evaluation of improved CsI:Tl and NaI:Tl "
     "scintillators\", arXiv:2106.10403, pp. 1–5."),
    ("- [DT19] M. Wünschek et al., silicon drift detector line position versus temperature, arXiv:1103.2254, p. 10 and Fig. 6.",
     "- [DT19] B. K. Wuenschek, Y. Fujiwara, T. Hashimoto, R. S. Hayano, M. Iio et al., \"Temperature dependencies of the "
     "energy and time resolution of silicon drift detectors\", arXiv:1103.2254, p. 10 and Fig. 6."),
    ("- [DT20] W. Wen et al., temperature correction of NaI(Tl) spectra, Sensors 24, 2621 (2024), Table 2.",
     "- [DT20] S. Wen, R. Zhou, \"Temperature peak-drift correction method for NaI(Tl) detectors using the background "
     "peak\", Sensors 24, 2621 (2024), Table 2."),
    ("- [GS9] J. M. Dudley, two-peak gain and zero stabilisation of pulse-height spectra, Nucl. Instrum. Methods 25, 297–313 (1963).",
     "- [GS9] R. A. Dudley, R. Scarpatetti, \"Stabilization of a gamma scintillation spectrometer against zero and gain "
     "drifts\", Nucl. Instrum. Methods 25, 297–313 (1963)."),
    ("- [GS11] U. Tavčar, J. Bojkovski, S. Beguš, Johnson-noise thermometry with a sound card, Measurement 225, 114077 (2024).",
     "- [GS11] R. Tavčar, J. Bojkovski, S. Beguš, \"Sound-card-based Johnson noise thermometer\", Measurement 225, 114077 "
     "(2024)."),
]


def main(path):
    p = Path(path)
    text = p.read_text(encoding="utf-8")
    for old, new in PAIRS:
        n = text.count(old)
        if n != 1:
            raise SystemExit(f"expected one occurrence, found {n}: {old[:60]!r}")
        text = text.replace(old, new)
    p.write_text(text, encoding="utf-8")
    print(f"replaced {len(PAIRS)} references")


if __name__ == "__main__":
    main(sys.argv[1])
