"""Plan Section 146 (design, nothing built): the curve fit over a band taken from the zoom, several fits of one
measurement in the list, each fit's band shown, and whether a fitted delay makes a band's fit more sensitive to noise
(Table 347, Figures 429 to 431); this folder's rows in the archive README; the ignore line of its local folder; and the
commit through a temporary index (main's tree with these paths alone replaced).

The plan, the README and .gitignore are main's versions with these edits, applied to the working files right before
the commit; the scripts, the records and the figures, this work's own files, go in as they are (the figures as their
bytes). Then main moves with its old value as a guard, the real index of these paths is reset to it, and every
committed blob is compared with what was meant.

Run from the repository's root:  python notes/framework/scripts_archive/fit_band/commit_fit_band.py
                                  (--preview OUT.md writes the section alone)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pz_fit"))
from notes_pzfit_auto import bullets, wrap  # noqa: E402

A = "notes/framework/scripts_archive/fit_band/"
R = "notes/framework/research_records/fit_band/"
F = "notes/framework/figures/"

HEAD = ("## 146. The curve fit over a band taken from the zoom, several fits of one measurement, each band shown "
        "(design)")

INTRO = (
    "The user asked whether the curve fit can be applied to one selected resonance only, then asked for a plan: "
    "\"let's plan for taking the band from the zoom, while make sure this zoom is revertable after the fitting (and "
    "the fit may be extrapolated, or opted-out). There shall be permitted to have more than 1 fitted curve in the list "
    "for the same curve, potentially for different regions and can be shown as like normal traces, a band shall be "
    "overlaid on the trace when the corresponding fit is selected.\" The user added: \"do consider if delay can make "
    "it more sensitive to noise\". This section sets out what the fit does with a band now and how the 35670A and the "
    "SR785 set theirs (Section 146.1), a test of fitting one resonance over its band and of the delay's effect on the "
    "noise (Section 146.2, Figures 429 and 430, Table 347), the design (Section 146.3, Figure 431) and the cases for "
    "the user (Section 146.4). Nothing is built."
)

H1 = "### 146.1 The fit takes a band typed in hertz and keeps one fit per measurement, drawn over the whole span"

ITEMS1 = [
    "**The band.** The dialog's Region (Hz) takes From and to, each empty for the measurement's own end "
    "(`frontend/web/fra_fit.js`), and the gateway fits only the points inside (`gateway/src/pz_fit.cpp`). The band "
    "is kept with the fit and written into the exported scripts as `region_hz` (Section 121). Nothing ties it to the "
    "plots: Section 111.9 named a region typed or taken from the plot's cursors, but the dialog as built has the typed "
    "fields alone (Section 111.15), and the page has one cursor, not two.",
    "**One fit per measurement.** A measurement keeps one fit (`setFit` in `frontend/web/fra_history.js`), and each "
    "Fit replaces it; the two free tables hold copies to edit.",
    "**Drawn over the whole span.** With Show on the plots ticked, the dialog draws the table shown, dashed, over the "
    "whole span of the measurement picked last, extrapolated outside the band; the band itself is not drawn.",
    "**Add to the list.** It adds the table's response, at the measurement's frequencies over its whole span, as an "
    "entry named \"fit of #N\" or \"table 1\". It works again and again, so one measurement can already have several "
    "such entries, each shown as a trace; but an entry keeps its table without the band it was fitted over, and the "
    "entries of one measurement share one name.",
    "**The zoom.** The rectangle of interfaces.md, Section 9.8, sets the frequency plots' shared view; Undo steps back "
    "through the rectangles taken, and Home shows the whole span. No result, fit or change of the list drops that "
    "view: `frontend/web/fra.js` drops a plot's y view only when its unit changes. A zoom used to take a band can "
    "therefore be undone after the fit, as any zoom can now.",
    "**The instruments.** The 35670A fits the whole span or a user span whose start and stop are entered under its FIT "
    "REGION menu [H15, p. 16-17]. Outside the region its model follows the response near the region's ends, with "
    "poles and zeros placed outside the region to fit the inside, and the guide advises synthesizing over the whole "
    "span to judge the model there [H15, p. 16-18]. The SR785 shows the fit region as a band at the foot of the "
    "graph, moved with the knob and widened with Alt and the knob, and synthesizes the fit inside the region only, "
    "zero outside it [H12, p. 4-164].",
]

H2 = "### 146.2 One resonance fitted over its band: the fit finds it, and a fitted delay adds little noise"

S2A = (
    "The test uses a made-up response, not a measurement, so that the true resonances are known: two resonances, 300 "
    "Hz with $Q = 8$ and 2.4 kHz with $Q = 6$, a high-pass corner at 20 Hz, a low-pass corner at 20 kHz and a delay of "
    "1 ms, as a measurement not aligned in time carries one, sampled at 48 points per octave from 10 Hz to 20 kHz (527 "
    "points, at least 8 in each half-power band, the dialog's warning limit) with complex noise 60 dB below each "
    "point. The gateway's own fitter (`pzfit_check --reply`) fitted it with the dialog's defaults over two bands, A "
    "from 200 to 450 Hz (56 points) and B from 1.5 to 3.8 kHz (65 points) "
    "(`scripts_archive/fit_band/fit_band_trial.py`; record `research_records/fit_band/band_fits.txt`)."
)

ITEMS2A = [
    "**Each band finds its resonance.** Band A ended good with 3 poles and 1 zero: the pair at 299.99 Hz with "
    "$Q = 7.965$ (−0.44 %), the delay 1.023 ms, the fit within 0.067 dB of every point of the band. Band B ended good "
    "with 4 poles and 1 zero: 2399.86 Hz with $Q = 6.015$ (+0.25 %), the delay 1.0078 ms, within 0.034 dB. All ten "
    "fits of the record, with and without the delay in the data and with the delay fitted, off or entered, ended good, "
    "the frequency within 0.05 % and $Q$ within 0.7 %.",
    "**Outside its band a fit departs from the response.** Within the measured span, fit A is up to 4.6 dB off below "
    "its band and 39.9 dB above it, fit B 10.8 dB below its band and 2.9 dB above. Fit B's model holds a pole pair at "
    "350.5 Hz with $Q = 6.6$ that stands for the slope of resonance A, not for a resonance: drawn outside its band it "
    "shows a peak that the response does not have (Figure 429a). The table greys only the roots more than a decade "
    "outside the band (Section 111.9), and this one lies 4.3 times below the band's foot, so it is not greyed.",
]

FIG429 = ("![Figure 429](figures/framework_fit_band_example.png)\n\n"
          + wrap("*Figure 429. The made-up response of Section 146.2 (not a measurement: resonances at 300 Hz with "
                 "Q 8 and 2.4 kHz with Q 6, a delay of 1 ms, SNR 60 dB) with the gateway's own fits over two bands, "
                 "as the page would draw them: (a) fit A picked, its band shaded in its colour, each fit dashed "
                 "outside its band, where fit B's model shows a peak near 350 Hz that the response does not have; "
                 "(b) fit B picked, each fit drawn inside its band only.*"))

S2B = (
    "**Whether the delay makes the fit more sensitive to noise.** Over a band narrower than an octave a delay's phase, "
    "$-2\\pi f T$, is close to a straight line, which the roots outside the band and the resonance's own phase slope "
    "can partly make too, so that a free delay could trade against them. The same response with its delay of 1 ms was "
    "drawn again with 40 noise draws at an SNR of 60 dB and 40 at 40 dB, and each draw was fitted over both bands with "
    "the delay fitted (the dialog's default), off, and entered as the true 1 ms "
    "(`scripts_archive/fit_band/fit_band_noise.py`; record `research_records/fit_band/band_noise.txt`; Table 347, "
    "Figure 430). All 480 fits ended good."
)

ITEMS2B = [
    "**Fitted, the default.** The spread of the resonance's frequency is 0.90 to 1.02 times that with the delay "
    "entered, and the spread of $Q$ 0.34 to 1.29 times. The fitted delay itself scatters, by 0.12 µs at 60 dB and by "
    "38 µs at 40 dB in band A, and it correlates with the fitted $Q$ (−0.62 to −0.67, and −0.14 in band A at 40 dB): "
    "the trade the user suspected. But the gain, which a delay does not change, holds the resonance, so the delay's "
    "freedom goes into the roots outside the band rather than into $f_0$ and $Q$.",
    "**Off.** The fitter imitates the delay with pairs of a pole in the left half-plane and a zero mirrored in the "
    "right (all-pass pairs): 4 poles and 2 zeros up to 10 and 10, against 3 and 1 or 4 and 1. The spread of the "
    "frequency grows 1.33 to 3.50 times, that of $Q$ 1.11 to 5.05 times, and band B at 40 dB takes a bias in $Q$ of "
    "+2.9 % against +0.5 %. Off is the setting that makes a band's fit sensitive to noise when the measurement "
    "carries a delay.",
    "**Entered.** Entering the delay leaves the fewest free parameters, and it gave the least spread in band A. In "
    "band B the fitted delay did better "
    "(its spread of $Q$ 0.34 times at 60 dB), because it took up the phase of the 20 kHz corner above the band as "
    "well. A first-order corner at $f_c$ far above the band adds the phase $-\\arctan(f/f_c) \\approx -f/f_c$, that "
    "of a delay $\\tau = 1/(2\\pi f_c)$; with $f_c = 20$ kHz, $\\tau = 1/(2\\pi \\times 20\\,000\\ \\mathrm{Hz}) = "
    "7.96\\ \\mu\\mathrm{s}$, and the fitted delay was 1.0078 ms, the true 1 ms and 7.8 µs more. With the delay "
    "entered, the fitter needed a zero at 20.5 kHz for that phase instead. An entered delay in error was not tried.",
    "**A bias that stays.** In every setting $Q$ is a little off: −0.43 to −0.55 % in band A and +0.21 to +0.54 % in "
    "band B with the delay fitted or entered, more than the spread at 60 dB. The few roots outside the band describe "
    "the rest of the response only approximately; how the band's width moves that bias was not tried.",
]

TABLE347_CAPTION = wrap(
    "*Table 347. The fitted resonance over 40 noise draws per row, on the made-up response of Section 146.2 with a "
    "delay of 1 ms: the fits that ended good, the bias and spread (standard deviation) of the resonance's frequency "
    "and Q in per cent of the true values, the spreads against the delay entered, the fitted delay and the orders the "
    "fitter chose most often, poles over zeros (`research_records/fit_band/band_noise.txt`).*")

TABLE347 = "\n".join([
    "| SNR (dB) | Band | Delay | Good | $f_0$, bias ± spread (%) | $Q$, bias ± spread (%) | Spreads against "
    "entered ($f_0$, $Q$) | Fitted delay | Orders |",
    "|---|---|---|---|---|---|---|---|---|",
    "| 60 | A, 200 to 450 Hz | Entered | 40/40 | −0.0028 ± 0.0019 | −0.427 ± 0.026 | 1, 1 | (1 ms) | 3/2 |",
    "| 60 | A | Fitted | 40/40 | −0.0033 ± 0.0019 | −0.444 ± 0.026 | 1.01, 1.00 | 1.0228 ms ± 0.12 µs | 3/1 |",
    "| 60 | A | Off | 40/40 | −0.0161 ± 0.0060 | −0.504 ± 0.130 | 3.13, 5.05 | None | 5/3 |",
    "| 60 | B, 1.5 to 3.8 kHz | Entered | 40/40 | −0.0108 ± 0.0030 | +0.541 ± 0.089 | 1, 1 | (1 ms) | 4/1 |",
    "| 60 | B | Fitted | 40/40 | −0.0070 ± 0.0027 | +0.273 ± 0.030 | 0.90, 0.34 | 1.0078 ms ± 0.02 µs | 4/1 |",
    "| 60 | B | Off | 40/40 | −0.0523 ± 0.0076 | +0.725 ± 0.098 | 2.54, 1.11 | None | 10/10 |",
    "| 40 | A | Entered | 40/40 | −0.0004 ± 0.0191 | −0.544 ± 0.258 | 1, 1 | (1 ms) | 3/2 |",
    "| 40 | A | Fitted | 40/40 | −0.0011 ± 0.0195 | −0.553 ± 0.258 | 1.02, 1.00 | 1.0200 ms ± 38 µs | 3/1 |",
    "| 40 | A | Off | 40/40 | −0.0276 ± 0.0254 | −0.540 ± 0.308 | 1.33, 1.19 | None | 4/2 |",
    "| 40 | B | Entered | 40/40 | −0.0124 ± 0.0283 | +0.521 ± 0.312 | 1, 1 | (1 ms) | 4/1 |",
    "| 40 | B | Fitted | 40/40 | −0.0101 ± 0.0266 | +0.214 ± 0.401 | 0.94, 1.29 | 1.0085 ms ± 4.7 µs | 4/1 |",
    "| 40 | B | Off | 40/40 | −0.0453 ± 0.0991 | +2.857 ± 1.103 | 3.50, 3.54 | None | 10/9 |",
])

FIG430 = ("![Figure 430](figures/framework_fit_band_noise.png)\n\n"
          + wrap("*Figure 430. The spread (standard deviation over 40 noise draws) of the fitted resonance's "
                 "frequency (a) and Q (b), in per cent of the true values, for the two bands of Figure 429 at SNR 60 "
                 "and 40 dB, with the delay entered as the true 1 ms, fitted (the dialog's default) or off; "
                 "logarithmic scales (Table 347).*"))

S2C = (
    "So the delay stays fitted, the dialog's default, for a band; off is to be avoided with a measurement not aligned "
    "in time; entered helps only when the delay is known well."
)

H3 = ("### 146.3 The design: the band from the zoom, each band's fit kept in the list, and its band shown while it is "
      "picked")

S3 = (
    "The design keeps what the page has and adds four things (Figure 431): a button that takes the band from the zoom, "
    "the band and the fit's outcome kept in each fit's entry of the list, the band drawn while a fit's entry is "
    "picked, and a choice of how a fit is drawn outside its band. The user's \"the fit may be extrapolated, or "
    "opted-out\" is read here as that choice; case 3 asks."
)

ITEMS3 = [
    "**The band from the zoom.** A button From the view beside Region (Hz) puts the ends of the frequency plots' "
    "zoomed view into From and to, at four significant digits; with no zoom it empties both, the measurement's own "
    "ends. It changes no view, and the fields stay typed fields.",
    "**The zoom stays revertible.** Taking the band, fitting and adding to the list change neither the view nor its "
    "Undo steps, as nothing does now (Section 146.1): after the fit, Undo returns to the view before the rectangle and "
    "Home to the whole span, where the fit is drawn as the item on drawing outside the band says.",
    "**Several fits of one measurement in the list.** Add to the list keeps in the new entry the band the table was "
    "fitted over, the measurement it came from by its id as well as its number, and the fit's outcome and settings, "
    "and names it by its band: \"fit of #3, 200 to 450 Hz\". Each Add still makes a new entry, so one measurement can "
    "have one per band, each shown, hidden, marked Ref, saved and deleted as a measurement is, and drawn as a trace on "
    "every plot and in the Nyquist pop-up. Fit still replaces the measurement's own fit, the dialog's table in which "
    "bands and orders are tried.",
    "**The band shown.** While a fit's entry is the one picked last, outlined in the list, its band is shaded across "
    "the plot area of the magnitude, phase and group-delay plots in the entry's colour, light enough for the curves to "
    "read through it (Figure 429); so is the band of the dialog's table while Show on the plots is ticked. A fit's "
    "entry that is not picked shows no band.",
    "**Outside the band.** A fit's entry is drawn solid inside its band and, outside it, dashed or not at all, by a "
    "switch (case 3); its data keep the whole span either way, so that Save, Ref and the exports keep the model's "
    "response and a change of the switch costs nothing. Figure 429 draws both.",
    "**The dialog and a picked fit's entry.** Picking a fit's entry makes it the entry picked last, which the dialog "
    "fits today; the design has the dialog show that entry's table and band and fit the measurement it came from "
    "instead (case 4).",
    "**Checks.** `fra_fit_check.js` for the ends taken from a view and the names; `fra_page_check.js` for the band "
    "kept in an entry, the band drawn only while its entry is picked, the switch, and the view and its Undo steps "
    "unchanged by Fit and Add to the list; a render check in a headless Microsoft Edge that zooms, takes the band, "
    "fits with a stand-in reply, adds the entry, reads the band's pixels and undoes the zoom.",
]

FIG431 = ("![Figure 431](figures/framework_fit_band_flow.png)\n\n"
          + wrap("*Figure 431. The design's parts and where each comes from: the zoom's rectangle with its Undo and "
                 "Home, the fit and the list's entries as the page has them; From the view, the band kept by Add to "
                 "the list, the band drawn on the plots and the drawing outside the band new.*"))

H4 = "### 146.4 The cases for the user"

CASES = [
    "**Where each band's fit is kept.** (a) An entry of the list made by Add to the list, as now, which keeps its band "
    "and outcome and carries its band in its name; Fit keeps replacing the measurement's own fit, so that only the "
    "fits worth keeping reach the list. (b) Every Fit makes such an entry at once, so that no fit is lost, and each "
    "trial of another order or band adds a row to delete later. (c) The measurement keeps a list of fits, shown as "
    "rows under it in the list, each shown or hidden as a trace: a new kind of row and a new form of the stored "
    "history, whose one fit per measurement becomes several, with the exports following.",
    "**How the band is drawn.** (a) Shaded across the plot area in the fit's colour on the magnitude, phase and "
    "group-delay plots, as in Figure 429; (b) a bar under the plot area, as the SR785 shows its fit region [H12, p. "
    "4-164]; (c) as (a), on every plot over frequency (the SNR, the coherence, the distortion and the stimulus level "
    "too).",
    "**Outside the band.** (a) Dashed, the model extrapolated, as in Figure 429a; (b) not drawn, as in Figure 429b; "
    "(c) a switch in the dialog for every fit's entry, (a) or (b), dashed at first; (d) a switch per entry. The data "
    "keep the whole span in each case.",
    "**The dialog when a fit's entry is picked.** (a) It shows the entry's table and band and fits the measurement the "
    "entry came from; (b) it shows the entry's table, and Fit asks for a measurement to be picked; (c) as now: it "
    "takes the entry as its measurement, so that Fit would fit the fit's own response.",
    "**The zoom and a fit's band.** (a) From the view alone; (b) From the view, and Zoom to its band, a button that "
    "zooms the frequency plots to the picked fit's band as one more step that Undo takes back; (c) the region "
    "following the view while the dialog is open, without a button, so that every zoom changes the next fit's band.",
]

S4 = (
    "Recommendation: 1a, so that the list holds only the fits kept and the dialog stays the place to try bands; 2a, "
    "where the fit's response is drawn; 3c with dashed first, the 35670A's practice of judging the model over the "
    "whole span [H15, p. 16-18], the dashes marking where the band ends; 4a; 5b. The delay stays fitted by default "
    "(Section 146.2)."
)


def section():
    cases = "\n".join(wrap(f"{n}. {t}", "", "   ") for n, t in enumerate(CASES, 1))
    return "\n\n".join([
        HEAD, wrap(INTRO),
        H1, bullets(ITEMS1),
        H2, wrap(S2A), bullets(ITEMS2A), FIG429, wrap(S2B), bullets(ITEMS2B), TABLE347_CAPTION, TABLE347, FIG430,
        wrap(S2C),
        H3, wrap(S3), bullets(ITEMS3), FIG431,
        H4, cases, wrap(S4),
    ])


def edit_plan(text):
    assert "\n## 146. " not in text, "Section 146 is already in the plan"
    assert "\n## 145. " in text, "Section 145 is not in the plan yet"
    nxt = text.find("\n## 147.")
    block = "\n" + section() + "\n"
    if nxt < 0:
        return text.rstrip("\n") + "\n" + block
    return text[:nxt].rstrip("\n") + "\n" + block + text[nxt:]


README_ROWS = [
    ('`fit_band/fit_band_trial.py`',
     'A made-up response (resonances at 300 Hz, Q 8, and 2.4 kHz, Q 6, corners at 20 Hz and 20 kHz, 48 '
     "points per octave, SNR 60 dB) fitted by the gateway's own fitter (`pzfit_check --reply`) with the "
     "dialog's defaults over a band around each resonance, with the delay fitted and off, and with a delay "
     "of 1 ms in the data fitted, off and entered: each fit's outcome, orders, pair nearest the resonance "
     'with its frequency and Q, other roots and deviation inside and outside its band. Argument: the path '
     'of `pzfit_check`.',
     '`research_records/fit_band/band_fits.txt`'),
    ('`fit_band/fit_band_noise.py`',
     'The same response with 1 ms, 40 noise draws at SNR 60 and 40 dB, each fitted over both bands with '
     'the delay fitted, off and entered: per row the good fits, the bias and spread of the frequency and '
     'Q, the spreads against the delay entered, the fitted delay with its correlation with Q, and the '
     'orders. Below-normal priority. Arguments: the path of `pzfit_check` and the draws (40).',
     '`research_records/fit_band/band_noise.txt`; the draws in the ignored `local/`'),
    ('`fit_band/fig_fit_band.py`',
     'Figures 429 (the two fits as the page would draw them, the band of the fit picked shaded, dashed '
     'outside the bands or not drawn there), 430 (the spreads per delay setting, from the draws) and 431 '
     "(the design's flow, with `flow_style.py`'s layout check). Arguments: the path of `pzfit_check`, then "
     'optionally `example`, `noise`, `flow`.',
     'Figures 429 to 431, `framework_fit_band_example.png`, `framework_fit_band_noise.png`, '
     '`framework_fit_band_flow.png`'),
    ('`fit_band/commit_fit_band.py`',
     'Plan Section 146 appended after Section 145, these rows, the ignore line and the commit of the '
     'scripts, records and figures through a temporary index. `--preview OUT.md` writes the section alone.',
     'Historical'),
]
README = ("\n## The curve fit over a band taken from the zoom (`fit_band/`, plan Section 146)\n\n"
          "| Script | What it does | Output |\n|---|---|---|\n"
          + "".join(f"| {a} | {b} | {c} |\n" for a, b, c in README_ROWS))


def edit_readme(text):
    assert "`fit_band/`" not in text
    return text.rstrip("\n") + "\n" + README


IGNORE = "notes/framework/research_records/fit_band/local/"


def edit_ignore(text):
    assert IGNORE not in text.split("\n")
    return text.rstrip("\n") + "\n" + IGNORE + "\n"


SHARED = {
    "notes/framework/framework_plan.md": edit_plan,
    "notes/framework/scripts_archive/README.md": edit_readme,
    ".gitignore": edit_ignore,
}
OWN = [A + "fit_band_trial.py", A + "fit_band_noise.py", A + "fig_fit_band.py", A + "commit_fit_band.py",
       R + "band_fits.txt", R + "band_noise.txt",
       F + "framework_fit_band_example.png", F + "framework_fit_band_noise.png", F + "framework_fit_band_flow.png"]
MESSAGE = (
    "Plan Section 146 (design, nothing built): the curve fit over a band taken from the zoom, several fits of one "
    "measurement in the list, and each fit's band shown, as the user asked. The fit already takes a typed band and "
    "fits only its points, but keeps one fit per measurement, draws it over the whole span, and nothing ties the band "
    "to the plots; the zoom's view and its Undo survive a fit. On a made-up response with resonances at 300 Hz (Q 8) "
    "and 2.4 kHz (Q 6) and a delay of 1 ms, the gateway's fitter with the dialog's defaults finds each resonance over "
    "its band (frequency within 0.05 %, Q within 0.7 %), and outside its band a fit departs by up to 40 dB. On the "
    "user's question whether the delay makes the fit more sensitive to noise: over 40 noise draws at 60 and 40 dB, a "
    "fitted delay keeps the spreads of the frequency and Q at 0.90 to 1.29 times those with the delay known, while "
    "the delay off makes them grow up to 3.5 and 5 times (Table 347, Figures 429 and 430). The design: From the view, "
    "the band and outcome kept in each entry of Add to the list, the band shaded while its entry is picked, and a "
    "switch for drawing outside the band (Figure 431); five cases"
)


def git(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def content(path):
    raw = open(path, "rb").read()
    if path.endswith(".png"):
        return raw
    assert b"\0" not in raw, f"{path}: the working file reads with NUL bytes"
    return raw.replace(b"\r\n", b"\n")


def main():
    head = git("rev-parse", "HEAD").decode().strip()
    assert git("symbolic-ref", "HEAD").decode().strip() == "refs/heads/main"
    for path, edit in SHARED.items():  # the working files first, other sessions' lines kept
        raw = open(path, "rb").read()
        assert b"\0" not in raw, f"{path}: the working file reads with NUL bytes"
        text = raw.decode("utf-8")
        crlf = "\r\n" in text
        new = edit(text.replace("\r\n", "\n"))
        open(path, "wb").write((new.replace("\n", "\r\n") if crlf else new).encode("utf-8"))
    meant = {path: content(path) for path in OWN}
    for path, edit in SHARED.items():
        meant[path] = edit(git("show", f"{head}:{path}").decode("utf-8")).encode("utf-8")
    fd, index = tempfile.mkstemp(prefix="fit-band-index-")
    os.close(fd)
    os.remove(index)
    env = dict(os.environ, GIT_INDEX_FILE=index)
    try:
        git("read-tree", head, env=env)
        for path, data in meant.items():
            sha = git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()
            listed = git("ls-tree", head, "--", path).decode().split()
            mode = listed[0] if listed else "100644"
            git("update-index", "--add", "--cacheinfo", f"{mode},{sha},{path}", env=env)
        tree = git("write-tree", env=env).decode().strip()
    finally:
        if os.path.exists(index):
            os.remove(index)
    commit = git("commit-tree", tree, "-p", head, "-m", MESSAGE).decode().strip()
    git("update-ref", "refs/heads/main", commit, head)
    git("reset", "-q", "--", *meant)
    bad = [p for p in meant if git("cat-file", "blob", f"{commit}:{p}") != meant[p]]
    changed = git("diff", "--name-only", head, commit).decode().split()
    print(f"main {head[:8]} -> {commit[:8]}; {len(meant)} paths, {len(changed)} changed; committed unlike meant: "
          f"{bad or 'none'}; outside the list: {sorted(set(changed) - set(meant)) or 'none'}")
    for path in SHARED:
        print(f"{path}: the working file equals the committed version: {content(path) == meant[path]}")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--preview":
        Path(sys.argv[2]).write_text(section() + "\n", encoding="utf-8", newline="\n")
        print("preview written")
    else:
        main()
