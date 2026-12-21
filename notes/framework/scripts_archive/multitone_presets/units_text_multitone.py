# The Generator page's notes on units still described a multitone's level as each tone's; plan Section 123 made it the
# peak of the tones' sum. Rewrites the Units bubble (generator.html) and the source dialog's units note (generator.js,
# SOURCE_UNITS). Run from the repository root.
import pathlib

edits = {
    "frontend/web/generator.html": [
        ("the rms at the connector of a sine, a sweep, each tone of a multitone and the noises, and for a square, "
         "triangle, sawtooth, sequence or arbitrary waveform, whose level is a peak, the rms of a sine of that peak;",
         "the rms at the connector of a sine, a sweep and the noises, and for a square, triangle, sawtooth, sequence, "
         "arbitrary waveform or multitone (the peak of its tones' sum), whose level is a peak, the rms of a sine of "
         "that peak;"),
    ],
    "frontend/web/generator.js": [
        ('    "(0 dBu = √0.6 V). For the sweep and the noises (RMS level) " +\n'
         '    "it is their rms at the connector, given in V by Level (V rms), Each tone (V rms) and RMS level (V). For the " +\n'
         '    "square, triangle, sawtooth, maximum-length sequence, arbitrary waveform and multitone (the peak of its tones\' " +\n'
         '    "sum), whose level is a peak " +\n'
         '    "a = 10^(L/20) FS, it is the rms of a sine of that peak; Peak (V) gives K·a (for an arbitrary waveform times its " +\n',
         '    "(0 dBu = √0.6 V). For the sweep and the noises (RMS level) it is their rms at the connector, given in V by " +\n'
         '    "Level (V rms) and RMS level (V). For the square, triangle, sawtooth, maximum-length sequence, arbitrary " +\n'
         '    "waveform and multitone (the peak of its tones\' sum), whose level is a peak a = 10^(L/20) FS, it is the rms " +\n'
         '    "of a sine of that peak; Peak (V) gives K·a (for an arbitrary waveform times its " +\n'),
    ],
}
for name, pairs in edits.items():
    p = pathlib.Path(name)
    s = p.read_text(encoding="utf-8")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{name}: expected one match, found {n}: {old[:70]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8", newline="")
    print(name, "written")
