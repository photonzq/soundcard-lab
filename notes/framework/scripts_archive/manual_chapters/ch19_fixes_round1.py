"""The first round of fixes to notes/manual/ch19_spectrum.md after it was written, as run (from standard input) in the
chapter's folder; kept as the record. Each pair is the old text, which must occur once, and the new.

1. The background figure's caption: the 3D window follows the spectrogram's subtraction, and only Save CSV, the
   Measurements panel and the zoom window keep the raw levels (P172.8).
2. A line that ended in "fractional-" rewrapped as "a fractional octave band".
3. The two 7-term windows: their coefficients differ from the fourth decimal on (not the seventh), and their highest
   sidelobes lie at 7.29 and 11.48 bins.
4. The zoom spectrum's span: the band where the converter's own roll-off is not read, rather than a band it must lie in.
5. The flat band's 0.47 f_s given as the CS5381's decimation filter, cited to its data sheet (P99's [S4]); the
   bibliography entry cirrus_cs5381 was appended to notes/manual/references.bib in the same run.
6. and 7. Two figure lines whose attributes had wrapped onto a line of their own.

Then the prose lines over 120 characters and the lines ending in a hyphen were listed (two long lines remained, fixed
by hand; the one line ending in "-" is inside inline mathematics).
Usage: python ch19_fixes_round1.py, in notes/manual.
"""
p = "ch19_spectrum.md"
t = open(p, encoding="utf-8").read()
fixes = [
    ("bottom level. Save CSV, the Measurements panel and the 3D and zoom windows keep the raw\n"
     "levels.](../framework/figures/framework_bg_subtract.png)",
     "bottom level. The 3D window follows the spectrogram; Save CSV, the Measurements panel and the zoom window keep "
     "the\nraw levels.](../framework/figures/framework_bg_subtract.png)"),
    ("tone reads lower by $10\\log_{10} B_N$ and rises by 3 dB for each doubling of the FFT length. An octave or "
     "fractional-\noctave band in the density view reads its mean density,",
     "tone reads lower by $10\\log_{10} B_N$ and rises by 3 dB for each doubling of the FFT length. An octave or a\n"
     "fractional octave band in the density view reads its mean density,"),
    ("The 7-term Blackman–Harris set is not the window that Albrecht calls by that name; the two 7-term windows differ "
     "in\ntheir seventh decimal and in where their highest sidelobe lies.",
     "The 7-term Blackman–Harris set (code 4) is a different window from Albrecht's (code 8): their coefficients "
     "differ\nfrom the fourth decimal on, and their highest sidelobes lie at 7.29 and 11.48 bins."),
    ("input frames, with $L_j$ the length of step $j$, and settles after $2\\tau$; at $m = 10$ the delay is 29.1 "
     "output periods\n(0.62 s) and the settling 1.24 s. The span must lie within the converter's flat band,",
     "input frames, with $L_j$ the length of step $j$, and settles after $2\\tau$; at $m = 10$ the delay is 29.1 "
     "output periods\n(0.62 s) and the settling 1.24 s. A span read without the converter's own roll-off lies within "
     "its flat band,"),
    ("which the program takes as $f_\\mathrm{flat} = 0.47 f_s$. The $n$ samples of a record are windowed and padded "
     "to $N$,",
     "with $f_\\mathrm{flat} = 0.47 f_s$ for the decimation filter of the CS5381, for example [@cirrus_cs5381, p. 7]. "
     "The $n$\nsamples of a record are windowed and padded to $N$,"),
    ("(b) The amplitude error within half a bin.](../framework/figures/framework_hft144d_check.png)"
     "{#fig:spec-hft144d\nwidth=80%}",
     "(b) The amplitude error within half a\nbin.](../framework/figures/framework_hft144d_check.png)"
     "{#fig:spec-hft144d width=80%}"),
    ("reconstruction covers to within $1.7\\times10^{-4}$ FS.](../framework/figures/framework_scopeint_short.png)"
     "{#fig:spec-scope-sinc\nwidth=80%}",
     "reconstruction covers to within $1.7\\times10^{-4}$\nFS.](../framework/figures/framework_scopeint_short.png)"
     "{#fig:spec-scope-sinc width=80%}"),
]
for old, new in fixes:
    assert t.count(old) == 1, old[:70]
    t = t.replace(old, new)
open(p, "w", encoding="utf-8", newline="\n").write(t)
L = t.split("\n")
long = [(i + 1, len(s)) for i, s in enumerate(L) if len(s) > 120 and not s.startswith("|")]
hyph = [(i + 1, s[-30:]) for i, s in enumerate(L)
        if s.rstrip().endswith("-") and not s.startswith("|") and not s.startswith("$$") and s.strip() != "---"]
print("prose lines over 120:", long or "none")
print("lines ending in a hyphen:", hyph or "none")
