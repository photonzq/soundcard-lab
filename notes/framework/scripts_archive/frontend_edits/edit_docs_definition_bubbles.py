"""interfaces.md Section 9.3 after the definition bubbles: the rule that every quantity whose definition can confuse
carries its definition with equations, where each sits, how the bubbles are written, and the details the bubbles
state that a reader might not expect. Run once; it stops at the first anchor that is not found exactly once.

    python edit_docs_definition_bubbles.py <repository root>
"""
import sys
from pathlib import Path

P = Path(sys.argv[1]) / "notes" / "framework" / "interfaces.md"
s = P.read_text(encoding="utf-8").replace("\r\n", "\n")
a = """   info-math` (460 px wide at most, the block equations spaced). `frontend/checks/info_icons_check.js` checks the markup of
   every page and the behaviour.
"""
b = """   info-math` (460 px wide at most, the block equations spaced); inside a heading, a summary or a label it is a
   `<span>`. `frontend/checks/info_icons_check.js` checks the markup of every page and the behaviour.
5. **Definitions.** The user asked that every quantity whose definition can confuse carry its definition with
   equations, as the coherence does. Each bubble states what the program computes, read from its code (the engine,
   the gateway or the page), with every symbol defined, the units and the reference levels. They sit as follows:

   | Page | Where | What it defines |
   |---|---|---|
   | Main | Spectrum plot | The FFT, the power per bin and the dBFS level, a tone's and a noise floor's reading, the window's noise bandwidth |
   | Main | Averaging | The update weights of each mode, the hop, the equivalent number of frames |
   | Main | Cross-spectrum | The averaged cross-spectrum, real part and magnitude, the expected fall of uncorrelated noise |
   | Main | Measurements | DC, RMS, AC RMS, RMS in dBFS, crest factor, the frequency from crossings |
   | Main | Measurements' band | Fundamental, harmonics (Harmonics $H$ counts the 2nd to the $(H+1)$-th), THD, THD+N, SINAD, SNR, noise, A weighting, ENOB, dynamic range |
   | Main | Octave bands | The IEC 61260-1 bands and the power summed per band |
   | Lock-in | Demodulators | The mixing, $X$, $Y$, $R$, θ, R in dB, the reference conventions, the ratio, overload |
   | Lock-in | Filter | Sections, synchronous mean, the rate rule, the noise bandwidth, settling |
   | Lock-in | Strip chart | The statistics and Auto phase |
   | Lock-in | Output-to-input offset | The cross-correlation, quality and the peak ratio |
   | Lock-in | Fast demodulator, Controller, PLL | The fast filters, the controller's law, the PLL's loop, phase error, amplitude and lock |
   | FRA | Magnitude, Phase, Group delay | Single-channel $H$, $H_1$, $H_2$, the alignment delay, normalization, smoothing, the phase, the group delay |
   | FRA | Coherence, Distortion, Distortion and Gain against level | γ², HD and THD of the stepped sine, the level sweep's figures |
   | FRA | Impulse response, Impulse gate | The regularized division, time zero, the gate and its spectrum |
   | Impedance | Fixture, Representation, At the cursor | $Z$ from $H_m$, the input type as a stand-in, the series and parallel values, $Q$, $D$, γ² and the flags |
   | Meters | Beside Reset Leq and holds | The weightings, the time weightings, $L_\\mathrm{eq}$, Max, the interval readings and their dBFS |
   | Generator | Kind, Frequency (tone) | What each kind's level means, the noises, multitone phases, periodic noise, MLS, sweeps; the tone, its phase from frame 0, the bin lock |

   The bubbles are written in LaTeX in `scripts_archive/frontend_edits/definition_bubbles.py` and converted to MathML
   there, so that the pages carry plain MathML. A bubble must follow the code: a change of what a quantity means
   changes its bubble in the same commit. A bubble is not placed inside an element whose text a script rewrites
   (`textContent` would remove the icon), such as the generator's level label.
"""
assert s.count(a) == 1, s.count(a)
s = s.replace(a, b)
P.write_text(s, encoding="utf-8", newline="\n")
print("done")
