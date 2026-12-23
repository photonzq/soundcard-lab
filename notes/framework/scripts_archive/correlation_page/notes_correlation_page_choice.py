r"""Plan Section 145.7: the user's choice of design B, an averager of the correlation page's own, on the condition that its
mathematics does not depend on the spectrum's; the code read shows that it does not (welch_correlation and
process_segment in engine/src/spectrum.cpp read only the averager's own state), and names the three things a build
settles: the averaging modes offered, an accumulator per pair, and the autocorrelation normalised by its own value at
lag 0. Inserted after Section 145.6 (before Section 146 if that is there); no new numbers. Runs after
notes_correlation_page_design.py; the file keeps its line endings.

Usage: python notes_correlation_page_choice.py <repository root>"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "decay_views"))
from md_wrap import wrap_md  # noqa: E402


def bullet(text):
    lines = wrap_md(text, width=118).split("\n")
    return "\n".join(["- " + lines[0]] + ["  " + line for line in lines[1:]])


root = Path(sys.argv[1])
p = root / "notes" / "framework" / "framework_plan.md"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
plan = raw.replace("\r\n", "\n")
if "\n### 145.7 " in plan:
    raise SystemExit("Section 145.7 is there already")
if "\n### 145.6 " not in plan:
    raise SystemExit("Section 145.6 is missing")

S = ["### 145.7 The user's choice: an averager of its own, whose mathematics owes nothing to the spectrum",
     wrap_md(
         "The user chose design B, an averager of the page's own (Figure 426), on the condition that its mathematics "
         "does not depend on the spectrum's. It does not. The correlation is computed by `welch_correlation` from the "
         "averager's own state alone: the averaged products of the pair, `xacc`; the pair's segment energies averaged "
         "with the products' own weights, `xpow_a` and `xpow_b`; the window's circular autocorrelation, from the "
         "averager's own window; and its record length, which sets the lags (`engine/src/spectrum.cpp`). The averaging "
         "in `process_segment` weighs each new record by the averager's own mode and count. None of it reads the main "
         "spectrum's scaling, units, level axis, window or average, so a second averager built from the same code "
         "shares its functions with the spectrum but no state and no setting. The spectrum's present correlation is "
         "computed the same way from the spectrum's own instance, which is why it follows the spectrum's settings now."),
     wrap_md("Three things a build of design B settles, none of which changes the mathematics:"),
     "\n".join(bullet(b) for b in [
         "**The averaging modes.** Under Peak hold the power average of each input keeps each bin's largest value, and "
         "under the vector average it is the power of the mean rotated to the trigger (`process_segment`); neither is "
         "an average the autocorrelation can use, as Section 101.1 found for the plain correlation's normalisation. The "
         "averager offers the linear and the exponential average and the latest record only, and no trigger.",
         "**More than one pair.** The averager holds one pair (`welch_set_cross`, one `xacc`); several pairs need an "
         "accumulator of products and energies per pair, each computed from the inputs' transforms, which every pair "
         "and autocorrelation share, one transform per input for every record.",
         "**The autocorrelation's normalisation.** Each autocorrelation is the inverse transform of its input's averaged "
         "power over its own value at lag 0, which by Parseval's theorem is the input's mean segment energy, so that it "
         "reads exactly 1 at lag 0 in every mode offered.",
     ]),
     wrap_md(
         "The other choices of Table 346 remain open: the estimator, the inputs and pairs, the settings of the peak "
         "identification, the main page afterwards, and older presets and programs.")]
block = "\n\n".join(S) + "\n"
at = plan.find("\n## 146. ")
if at >= 0:
    plan = plan[:at + 1] + block + "\n" + plan[at + 1:]
else:
    plan = plan.rstrip("\n") + "\n\n" + block
p.write_bytes((plan.replace("\n", "\r\n") if crlf else plan).encode("utf-8"))
print("plan Section 145.7 written")
