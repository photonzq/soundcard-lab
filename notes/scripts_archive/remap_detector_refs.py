"""One-off edit: give the detector references of Sections 12.6-12.7 their own keys (DT1...), since D1-D14 already
name the Daqarta references. Only the text between '### 12.6' and the 12.8 placeholder is changed; each replacement
must occur exactly as listed, or the script stops without writing.

Run:  python remap_detector_refs.py ../Soundcard_measurement_apps_survey.md
"""

import sys
from pathlib import Path

PAIRS = [
    ("than a 10–20 µs trapezoid [D1; D2]", "than a 10–20 µs trapezoid [DT2; DT3; DT5; DT16]"),
    ("near room temperature [D2, p. 1]", "near room temperature [DT2, p. 1]"),
    ("about a quarter of the light [D3,\npp. 3–5]", "about a quarter of the light [DT3,\npp. 3–5]"),
    ("below 2.5 % for a CZT cube\n[D1; D2; D3; D4; D5]", "below 2.5 % for a CZT cube\n[DT1; DT2; DT3; DT4; DT5; DT6; DT16]"),
    ("0.3–1.8 %/°C at fixed bias [D6]", "0.3–1.8 %/°C at fixed bias [DT7]"),
    ("20 µs shaping time [D7, Fig. 5]", "20 µs shaping time [DT8, Fig. 5]"),
    ("about 255 eV [D8, p. 1; D9, p. 4]", "about 255 eV [DT9, p. 1; DT10, p. 4]"),
    ("230 eV at 0.2 µs [D10, Figs. 2–4]", "230 eV at 0.2 µs [DT11, Figs. 2–4]"),
    ("stays near 131 eV beyond 5 µs [D9]", "stays near 131 eV beyond 5 µs [DT10]"),
    ("at 50 % dead time [D11, p. 3]", "at 50 % dead time [DT12, p. 3]"),
    ("[D12, Table II and\nFig. 10]", "[DT13, Table II and\nFig. 10]"),
    ("flat from\n4 to 8 µs [D13, pp. 6 and 10]", "flat from\n4 to 8 µs [DT14, pp. 6 and 10]"),
    ("by their rise time [D14, p. 1]", "by their rise time [DT15, p. 1]"),
    ("last up to 300 ns [D13, p. 6]", "last up to 300 ns [DT14, p. 6]"),
    ("until a reset returns it [D9; D13]", "until a reset returns it [DT9, p. 2; DT11, p. 2; DT12, p. 2; DT14, p. 6]"),
]


def main(path):
    p = Path(path)
    text = p.read_text(encoding="utf-8")
    start = text.index("### 12.6 Gamma spectroscopy")
    end = text.index("<!-- 12.8 to 12.10")
    block = text[start:end]
    for old, new in PAIRS:
        n = block.count(old)
        if n != 1:
            raise SystemExit(f"expected one occurrence, found {n}: {old!r}")
        block = block.replace(old, new)
    p.write_text(text[:start] + block + text[end:], encoding="utf-8")
    print(f"replaced {len(PAIRS)} citations")


if __name__ == "__main__":
    main(sys.argv[1])
