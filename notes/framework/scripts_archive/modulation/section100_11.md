### 100.11 The modulation in the generator as decided

The user answered the questions of Tables 235 and 238: the modulating row gives all it plays, the product stays exact
below zero, frequency modulation by a row or an input takes the corrected integral, the level set stays the carrier's,
the carrier can be suppressed, the units are those of the list below (without the jitter in seconds), only the Generator
page's rows are modulated, a movable separator divides the page, the preview's plots lie side by side, and the preview
gains longer spans and a trigger on a modulator. With the first choices (Section 100.10), the design is:

1. **A modulation box on each row**, after the filter box (design A, Figure 270), holds two parts that may be on at
   once: an amplitude modulation, and an angle modulation that is none, PM or FM. Each part has its depth or deviation
   and its own modulating signal.
2. **The filter acts first.** The amplitude modulation multiplies the row's filtered value, a tone's exact response or a
   streaming source's filtered output; phase and frequency modulation are added to the carrier's 64-bit phase after the
   filter's response at the carrier (Eq. 396). The depth and the deviation set are those played.
3. **The kinds and the rows.** Amplitude modulation applies to every kind but DC, and phase and frequency modulation to
   tones, waves (played from their harmonics while modulated) and tables played as one cycle (Table 233). Only the rows
   set on the Generator page are modulated: the tones and sources, and the inputs' pass-through rows in amplitude. A
   sweep of the Sweeps page that borrows a row plays unmodulated, and the FRA's excitation is never modulated.
4. **The modulating signals** are, for each part, the row's own oscillator, another row or an input. The oscillator is a
   sine, triangle, square or sawtooth with a frequency and a phase; a square or sawtooth is band-limited for the product
   it enters, below $0.45\,f_s - f_c$ for an amplitude modulation, and for phase and frequency modulation the band rule
   takes the lines of one period's complex envelope (Section 100.10). Another row gives all it plays, after its own
   modulation, so modulations pass on along a chain; a loop is refused, and the modulating rows are computed first in
   each block. An input comes through the pass-through's ring, filtered or raw, late by the pass-through's offset. A
   row's or an input's signal counts in full scale: depth, radians and hertz per FS.
5. **Amplitude modulation** keeps the factor $1 + m\,s[n]$ as it is, also below zero, so the product stays exact and an
   overmodulation reverses the carrier's phase. A box suppresses the carrier, leaving the double-sideband product
   $m\,s[n]\,x[n]$. The level set stays the carrier's; the peak grows to $A(1 + m)$, and the page warns before the
   output's level limit would clip.
6. **Frequency modulation by another row or an input** integrates the modulating signal by a running sum corrected by a
   symmetric FIR of 32 taps: exact to $4.3 \times 10^{-10}$ up to $0.30\,f_s$ and 16 frames late (Table 237). By the
   row's own oscillator it takes the closed forms, Eq. (392) for a sine.
7. **The units** are, for amplitude modulation, the depth in % and the sideband's level in dBc; for phase modulation,
   the peak deviation in rad and in degrees; and for frequency modulation, the peak deviation in Hz and in % of the
   carrier, with the index $\Delta f/f_m$ beside it.
8. **The phase references** of tones and sources stay the unmodulated carrier's, for the lock-in, the FRA, the feedback
   controller and the scope's trigger. Each modulator's phase reference is published beside the tones', so that the
   preview can trigger on it.
9. **Changes** keep the output smooth: depths and phase indices move over the command queue's ramp, and the deviation
   and the modulating frequency of a frequency modulation change with the phase term continuous (Section 100.5).
10. **The page** puts the block diagram, with its units, messages and output stream, in an upper panel across the
    window's width, and Output in time and Output spectrum side by side in a lower panel, half the width each, with the
    preview settings folded above them (Figure 274). A movable separator lies between the panels, as between the plots
    and a side bar (`interfaces.md`, Section 9.5), and the page remembers its position; the diagram scrolls inside the
    upper panel when it is taller. The preview's time span gains 2, 5 and 10 s, and its trigger a modulator's phase.
11. **Three software settings** keep their cases until the build sets them (Table 235): the band rule's floor ($-140$,
    $-120$ or $-150$ dBc), its action (refuse the setting or warn), and the modulator's phase origin (the modulation's
    start, or output frame 0).
12. **The interfaces, the gateway, the REST front end, the presets and the checks** follow Section 100.9.
