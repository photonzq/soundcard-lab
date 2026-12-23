r"""Plan Section 145.8: the user's choices for the correlation page after design B: both estimators, chosen on the page; a
list of the correlations to compute, each ticked on its own (an autocorrelation per input, a cross-correlation per pair),
offering with more than two inputs only those the main page's scope or spectrum shows; one peak per curve as now plus a
peak found within a region dragged on the trace or typed; and the main page without the correlation forms and without a
link. What the choices imply (the cost per entry, where the offered inputs come from, the autocorrelation's automatic
peak past its lag-0 lobe, the drag armed by a button) and the cases left. Inserted after Section 145.7 (before Section
146 if that is there); no new numbers. Runs after notes_correlation_page_choice.py; the file keeps its line endings.

Usage: python notes_correlation_page_choices2.py <repository root>"""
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
if "\n### 145.8 " in plan:
    raise SystemExit("Section 145.8 is there already")
if "\n### 145.7 " not in plan:
    raise SystemExit("Section 145.7 is missing")

S = ["### 145.8 The user's choices for the page: the correlations listed one by one, and a peak found in a region",
     wrap_md("The user chose the rest of Table 346, all but the older presets and programs:"),
     "\n".join(bullet(b) for b in [
         "**Both estimators, chosen on the page.** A list picks the circular, windowed estimator of the main page now or "
         "the linear, zero-padded one of Eq. 527, and the averager computes the one picked (Section 145.4).",
         "**The correlations listed one by one, each computed only while ticked.** The page lists an autocorrelation for "
         "each input offered, \"Ch 1 auto\", \"Ch 2 auto\", and a cross-correlation for each pair of them, \"Ch 1 - Ch "
         "2 cross\" (a positive lag meaning the second later, as now), so that an interface with inputs that carry "
         "nothing worth correlating, as the E2x2's digital loopback inputs, costs nothing for them and the plot shows "
         "only the curves wanted. With two inputs both are offered; with more, only those the main page's scope or "
         "spectrum shows, the channels its Measurements tables take (Section 68). Invert second becomes a box of each "
         "cross entry.",
         "**One peak per curve, as now, and a peak found within a region.** Each curve gives its largest peak, refined "
         "by Eq. 194, as the main page's correlation does now. On the page, a region dragged on the trace, or its start "
         "and stop lags typed, gives the peak within it: its lag in ms and frames and its height, by the same rule.",
         "**The main page without the correlation.** The Cross-spectrum box keeps the magnitude, the real part and the "
         "signed real part; its correlation forms, its lag range, side plot and readout go, with no link to the new "
         "page, which the list of pages reaches.",
     ]),
     wrap_md("What the choices imply for a build:"),
     "\n".join(bullet(b) for b in [
         "**The cost follows the entries ticked.** The averager transforms each input that a ticked entry uses once per "
         "record, and keeps an accumulator of products for each ticked cross entry; an autocorrelation adds no "
         "transform to an input another entry already uses. By Eq. 509 one input at 48 kHz with 8192 points at 50 % "
         "overlap takes about 0.038 % of a core, half the pair's 0.075 %.",
         "**Where the offered inputs come from.** The main page keeps its scope's and its spectrum's ticks in the "
         "browser, under `scm-ui:/:plot-scope-hidden` and `scm-ui:/:plot-spectrum-hidden` (the channels unticked, "
         "from 0; channels 1 and 2 until a box is ticked; `app.js`, `channelTicks` in `plot.js`). The correlation page, "
         "served from the same gateway, reads them from the same browser's storage; another browser holds its own, or "
         "none, and would then offer every input.",
         "**The autocorrelation's automatic peak lies past its lag-0 lobe.** An autocorrelation's largest value is "
         "always its 1 at lag 0, so its one automatic peak is sought from the first zero crossing after lag 0 on: the "
         "strongest echo or period. A curve that does not cross zero within the lags has no automatic peak, and the "
         "region gives one where wanted.",
         "**The drag that finds a peak is armed by a button,** as the Zoom button arms a zoom (interfaces.md, "
         "Section 9.8), so that a drag on the trace does not do both. The page finds the region's peak in the curve it "
         "draws, with the gateway's rule (`meas_correlation_peak` limited to the region), so that it needs no message.",
     ]),
     wrap_md("The cases left for the user:"),
     "\n".join(bullet(b) for b in [
         "**The offered inputs in another browser:** every input, as above, or the main page's ticks kept by the "
         "gateway in its state, so that every browser and the presets share them.",
         "**Older presets and programs** that ask the spectrum for a correlation: a preset's `cross: correlation` moved "
         "to the page's list with a note, or refused with a note; command 37's forms 3 and 4 and the readout's "
         "`correlation` kept for programs, or refused with the reason by name.",
         "**The record lengths, the average's modes and counts, and their defaults** on the page, which the user sets "
         "when it is built.",
     ])]
block = "\n\n".join(S) + "\n"
at = plan.find("\n## 146. ")
if at >= 0:
    plan = plan[:at + 1] + block + "\n" + plan[at + 1:]
else:
    plan = plan.rstrip("\n") + "\n\n" + block
p.write_bytes((plan.replace("\n", "\r\n") if crlf else plan).encode("utf-8"))
print("plan Section 145.8 written")
