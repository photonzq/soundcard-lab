"""One-off edit of framework_plan.md, plan Section 155.5's case E made exact after the user asked why the converter's
filter leaves equivalent-time sampling nothing to add and where that filter is: the paragraph now says where the filter
sits (the delta-sigma converter chip, the CS5381's modulator at 6.144 MHz, its decimation filter at the three rate
families, [S4, pp. 7 and 16]), that a fixed sample clock is no obstacle, that only the filter's transition band above
f_s/2 is left to regain, and that the generator trigger, timed from the tone's phase, could do so for a tone whose
period is not a whole number of frames; the earlier sentence that the generator's tones repeat the same fraction at
every trigger was too strong. Figure 461's caption and Table 370's row E follow. Each old text must occur exactly once.

Argument: the path of framework_plan.md.
"""
import sys

EDITS = [
    (
        ("**Case E: equivalent-time sampling.** The engine knows every trigger's time to a fraction of a "
         'frame. Merging the\n'
         'samples of many triggers on a fine grid by that fraction would be random interleaved sampling, '
         'the equivalent-time\n'
         'method of sampling oscilloscopes (Figure 461). That method recovers detail between the samples '
         'of a repetitive signal\n'
         "only because an oscilloscope's front end passes content far above its sample rate. A sound "
         "card's converter removes that\n"
         'content with a fixed digital filter in the converter chip, the decimation filter of its '
         'delta-sigma modulator, before\n'
         'the samples are made. The samples of a band-limited signal describe it completely, and Eq. '
         '(545) reads it between them\n'
         'from a single trace; merging triggers adds only an average, which the triggered average of '
         'Section 52 already gives. For\n'
         "a signal locked to the sample clock, such as the generator's own tones on the same interface, "
         'the fraction repeats at\n'
         'every trigger and no new instants appear at all. Case E is rejected, as the user suspected.'),
        ("**Case E: equivalent-time sampling.** The engine knows every trigger's time to a fraction of a "
         "frame: an edge trigger's\n"
         'crossing is interpolated between the two frames that straddle the level, and the generator '
         'trigger is timed from the\n'
         "tone's own 64-bit phase and the measured offset $\\Delta$, without reading the input "
         '(`engine/src/trigger.h`). Merging\n'
         'the samples of many triggers on a fine grid by that fraction would be random interleaved '
         'sampling, the equivalent-time\n'
         'method of sampling oscilloscopes (Figure 461). A fixed sample clock does not stand in its way, '
         'since the oscilloscopes\n'
         'that use it have one too. What it needs is content above half the sample rate in the samples, '
         'folded by every\n'
         'acquisition, which the merged grid then unfolds. An oscilloscope has that content because its '
         'front end passes\n'
         'frequencies far above half its sample rate and its sampler is the last stage before the '
         "converter. A sound card's\n"
         'converter is built the other way round: its delta-sigma modulator samples the input far faster '
         "than the program's rate,\n"
         'and a fixed digital filter inside the converter chip narrows the band before one value in $R$ '
         'is kept. The Scarlett\n'
         "2i2's CS5381 samples at 6.144 MHz, so that $R$ is 128 at 48 kHz, 64 at 96 kHz and 32 at 192 kHz "
         '[S4, p. 16]. Its filter\n'
         'is flat within 0.1 dB up to $0.47\\,f_\\mathrm{s}$ and at least 95 dB down from '
         '$0.58\\,f_\\mathrm{s}$ at 48 kHz, flat up to\n'
         '$0.45\\,f_\\mathrm{s}$ and 92 dB down from $0.68\\,f_\\mathrm{s}$ at 96 kHz, and flat up to '
         '$0.24\\,f_\\mathrm{s}$ and 97 dB\n'
         'down from $0.78\\,f_\\mathrm{s}$ at 192 kHz [S4, p. 7]. Above the stopband nothing is left to '
         'gain. Below $f_\\mathrm{s}/2$\n'
         'the samples of a single trace already determine the signal, and Eq. (545) reads it between '
         'them; further triggers add\n'
         'only an average, which the triggered average of Section 52 gives. What remains is the '
         'transition band above\n'
         '$f_\\mathrm{s}/2$, from 0.5 to $0.58\\,f_\\mathrm{s}$ at 48 kHz in the CS5381 and wider at the '
         'higher rates, whose content\n'
         'is attenuated by an amount that the data sheet does not give and folds into the top of the band '
         '(Section 26). The\n'
         'generator trigger could unfold it for a tone whose period is not a whole number of frames, '
         "since the trigger's fraction\n"
         'then changes from one trigger to the next; an edge trigger, read from the folded samples '
         'themselves, could not. Either\n'
         "way, what it regained would be the tone's harmonics in that band, at an attenuation and phase "
         'that nothing in the\n'
         'program knows. Case E is therefore rejected, not because the sample clock is fixed but because '
         'the converter has already\n'
         'removed nearly everything that it could add.'),
    ),
    (
        ('*Figure 461. Case E: triggers at random fractions of a frame, their samples merged on a fine '
         "grid by each trigger's\n"
         "fraction. The converter's filter has already removed the content such sampling could add, and "
         'locked tones give the same\n'
         'fraction at every trigger. From `scripts_archive/fig_scope_interp.py`.*'),
        ('*Figure 461. Case E: triggers at many fractions of a frame, timed from the samples or from the '
         "tone's phase, their\n"
         'samples merged on a fine grid. Below half the sample rate one trace already determines the '
         'signal; above it the\n'
         "converter's filter leaves only its transition band, folded and attenuated by an amount the "
         'program does not know. From\n'
         '`scripts_archive/fig_scope_interp.py`.*'),
    ),
    (
        ("| E | Rejected: the converter's filter leaves nothing for it to add | | | | |"),
        ('| E | Rejected: below $f_\\mathrm{s}/2$ one trace already determines the signal; above it the '
         "converter's filter leaves only its transition band, folded | | | | |"),
    ),
]


def main():
    path = sys.argv[1]
    text = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in text else "\n"
    t = text.replace("\r\n", "\n")
    for a, b in EDITS:
        if t.count(a) != 1:
            sys.exit(f"not once ({t.count(a)}): {a[:70]}")
        t = t.replace(a, b)
    open(path, "w", encoding="utf-8", newline="").write(t.replace("\n", nl))
    print("case E corrected")


if __name__ == "__main__":
    main()
