"""The main page's Measurements tip after the DC and RMS rows left its waveform table (the user found them not useful):
the mean and the rms stay as the symbols the AC RMS, the RMS level and the crest factor are made from, no longer named
as rows. Edits the tip's LaTeX source in frontend_edits/info_tips_texts_main.py, which info_tips_apply.py then writes
into index.html (run it with --only m-wave-help). Each old text must occur exactly once.

Run:  python main_no_dc_rms_tip.py
"""
from pathlib import Path

TEXTS = Path(__file__).resolve().parent.parent / "frontend_edits" / "info_tips_texts_main.py"

EDITS = [
    (r"$$\mathrm{DC}=\bar{x}=\frac{1}{M}\sum_i x_i,\qquad \mathrm{RMS}=\sqrt{\frac{1}{M}\sum_i x_i^2},\qquad \mathrm{AC\ RMS}=\sqrt{\mathrm{RMS}^2-\bar{x}^2},$$",
     r"$$\bar{x}=\frac{1}{M}\sum_i x_i,\qquad x_\mathrm{rms}=\sqrt{\frac{1}{M}\sum_i x_i^2},\qquad \mathrm{AC\ RMS}=\sqrt{x_\mathrm{rms}^2-\bar{x}^2},$$"),
    (r"$$\mathrm{RMS\ level}=20\log_{10}\left(\sqrt{2}\,\mathrm{RMS}\right)\ \mathrm{dBFS},$$",
     r"$$\mathrm{RMS\ level}=20\log_{10}\left(\sqrt{2}\,x_\mathrm{rms}\right)\ \mathrm{dBFS},$$"),
    (r"$$\mathrm{crest\ factor}=\frac{\max\left(|x_\mathrm{max}|,|x_\mathrm{min}|\right)}{\mathrm{RMS}},$$",
     r"$$\mathrm{crest\ factor}=\frac{\max\left(|x_\mathrm{max}|,|x_\mathrm{min}|\right)}{x_\mathrm{rms}},$$"),
    ("peak. The RMS includes the DC. The RMS level follows AES17:",
     r"peak, $\bar{x}$ being the mean and $x_\mathrm{rms}$ the rms with the mean in it. The RMS level follows AES17:"),
]


def main():
    t = TEXTS.read_text(encoding="utf-8")
    for old, new in EDITS:
        n = t.count(old)
        if n != 1:
            raise SystemExit(f"{n} matches for {old[:60]!r}")
        t = t.replace(old, new)
    TEXTS.write_text(t, encoding="utf-8")
    print("edited", TEXTS.name)


if __name__ == "__main__":
    main()
