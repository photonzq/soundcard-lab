r"""Plan Section 145.10: the user's choice that the channels the correlation page offers come from a list of active
inputs and outputs that the gateway holds as a setting for every page, which each browser also keeps and writes back
under the kept forms' rule; and the user's question whether an input can be correlated with the generator's signal:
it can, from the output ring the engine writes, aligned by the offset between the rings, on one clock; what it shows,
what it takes, and the cases. Inserted after Section 145.9 (before Section 146 if that is there); no new numbers. Runs
after notes_correlation_page_nocompat.py; the file keeps its line endings.

Usage: python notes_correlation_page_channels.py <repository root>"""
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
if "\n### 145.10 " in plan:
    raise SystemExit("Section 145.10 is there already")
if "\n### 145.9 " not in plan:
    raise SystemExit("Section 145.9 is missing")

S = ["### 145.10 The active channels as a setting of the gateway, and a correlation with the generator's signal",
     wrap_md(
         "The user chose where the page's list of channels comes from, in place of the main page's ticks kept in one "
         "browser (Section 145.8), and asked whether an input can be correlated with the generator's signal."),
     wrap_md("**The active channels, a setting of the gateway for every page.**"),
     "\n".join(bullet(b) for b in [
         "The gateway holds a list of the active channels, the inputs and, where they matter, the outputs, as one "
         "setting for every page and every browser. The correlation page builds its entries from it: an "
         "autocorrelation for each active input, a cross-correlation for each pair of active inputs, and, below, one "
         "for each active output with each active input.",
         "Each browser keeps a copy and writes it to the gateway, by the rule of the kept forms (`follow.js`, "
         "`ScmFollow`; Section 86.14): while the gateway holds none, as after it starts, a page sends the copy its "
         "browser kept; once the gateway holds one, every page follows it, the field with the focus and a change sent "
         "but not yet shown held back, and the browser's copy follows it too. A page opened in another browser then "
         "shows the same list.",
     ]),
     wrap_md(
         "How the list stands to the main page's scope and spectrum ticks, which pick the channels each plot draws and "
         "are kept in one browser now (`scm-ui:/:plot-scope-hidden`, `scm-ui:/:plot-spectrum-hidden`), is a case for "
         "the user:"),
     "\n".join(bullet(b) for b in [
         "**One list for both.** The active channels replace the scope's and the spectrum's ticks: both plots draw the "
         "active channels, and ticking a channel on the main page changes the list every page uses.",
         "**The list around the ticks.** The active channels are set in one place (the main page's Input and Output "
         "panels, or the Settings dialog), and the scope's and the spectrum's ticks keep choosing, per plot and in the "
         "browser as now, among the active channels only.",
     ]),
     wrap_md("**A correlation with the generator's signal: possible, from the output ring.**"),
     "\n".join(bullet(b) for b in [
         "**The signal is there.** The engine writes every sample it gives the output device into the output stream's "
         "ring, which the Generator page's preview reads now (`preview_monitor`, the trace `out_scope`: \"the samples "
         "given to the output device\"). An output channel can therefore be one side of a pair, as an input is.",
         "**Aligned by the offset between the rings.** The input and the output rings count their own frames. The "
         "averager pairs the input's frames from $n_\\mathrm{in}$ with the output's from $n_\\mathrm{out} = "
         "n_\\mathrm{in} - \\Delta$ (Eq. 14), $\\Delta$ being the offset between the two streams: the FRA's delay "
         "kept (command 79, which the engine holds; Section 89.7) or the gateway's offset record (`delta` in the "
         "state, measured by the loopback probe or typed; Section 18), handed to the averager with its settings. The "
         "engine's cross-spectrum of a stimulus and a response aligns its two signals the same way "
         "(`engine/src/xspectrum.h`). With $\\Delta$ measured over a cable loopback, the peak then gives the delay "
         "of the device under test beyond the interface's own loop; with no offset, the lag holds the whole loop's "
         "latency, the output's queue and the input's buffer, which the lags must reach (29.87 ms at 8192 points at "
         "48 kHz with the circular form; a longer record or the linear form of Eq. 527 beyond).",
         "**One clock.** The output and the input run at one rate on one device clock, as the Sweeps runner already "
         "requires one rate. With two devices whose clocks differ by $\\varepsilon$, the lag moves by $\\varepsilon "
         "f_s$ frames each second, $50 \\times 10^{-6} \\times 48\\,000 = 2.4$ frames a second for 50 ppm at 48 kHz, "
         "and a long average smears the peak by as much.",
         "**What it shows.** With a broadband stimulus, noise, an MLS or a sweep, the correlation of an output with an "
         "input is the path's impulse response convolved with the stimulus's own autocorrelation: its peak gives the "
         "path's delay and its shape that of the impulse response; the phase transform keeps the delay's peak sharp "
         "whatever the stimulus's colour. With music it gives the delay through the device while it plays. With a "
         "tone it repeats at the tone's period, as the sine of Figure 428 does. Its counterpart in frequency, the "
         "cross-spectrum over the stimulus's power, $H_1 = G_{xy}/G_{xx}$, is what `xspectrum.h` gives the FRA.",
         "**A loopback input does it already.** An interface whose inputs include a digital loopback of its outputs, as "
         "the E2x2, carries the generator's signal on an input, so a pair of that input and an analog input gives the "
         "same correlation on one ring and one clock, with no offset to apply.",
         "**What it takes.** The averager reads the output ring as well as the input ring, which the engine's live "
         "analysis does not do now (it reads the capture streams; the gateway's preview reads the output mapping); the "
         "offset comes with its settings; the page lists \"Out 1 - Ch 1 cross\" and its like for the active outputs, "
         "and says whether the lags are aligned by an offset and by which.",
     ]),
     wrap_md("The cases left:"),
     "\n".join(bullet(b) for b in [
         "**The active list and the main page's ticks:** one list for both, or the list around the ticks (above).",
         "**The offset of an output's pair:** the FRA's delay kept, the gateway's offset record, or none, the lag then "
         "holding the loop's latency; or the page offering the three.",
         "**Which outputs are active:** those a source plays on, as the gateway knows from the sources' outputs, or "
         "those ticked in the list.",
         "**The record lengths, the average's modes and counts, and their defaults,** set when the page is built.",
     ])]
block = "\n\n".join(S) + "\n"
at = plan.find("\n## 146. ")
if at >= 0:
    plan = plan[:at + 1] + block + "\n" + plan[at + 1:]
else:
    plan = plan.rstrip("\n") + "\n\n" + block
p.write_bytes((plan.replace("\n", "\r\n") if crlf else plan).encode("utf-8"))
print("plan Section 145.10 written")
