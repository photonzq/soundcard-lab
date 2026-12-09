"""The Calibration page's explanations moved behind information icons (interfaces.md, Section 9.3)."""
import sys

p = sys.argv[1]
t = open(p, encoding="utf-8").read()


def icon(name, text):
    return (f'<button type="button" class="info" id="{name}-i" data-info="{name}" aria-label="Information">&#xE946;'
            f'</button><span id="{name}" class="info-pop" popover="manual">{text}</span>')


EDITS = [
    ('            <h2>Outputs: volts per full scale</h2>\n'
     '            <p class="small">Play the tone, read its rms voltage on the DMM at the connector, and set the factor (K = √2 V / a).</p>\n',
     '            <h2>Outputs' + icon("cal-out-about",
        "Play the tone at the calibration frequency, read its rms voltage with the DMM at the output's connector, type "
        "it and press Set K. The factor is K = √2 V / a, a being the tone's peak in FS (plan, Eq. 77). Choose a level "
        "in the DMM's best range.") + '</h2>\n'),
    ('            <h2>Inputs: volts per full scale and sound pressure</h2>\n'
     '            <p class="small">Read the tone on an input with the DMM across the same input, then set the factor (K = V / x<sub>rms</sub>). For sound pressure, read a calibrator on a microphone channel, or give the microphone\'s sensitivity.</p>\n',
     '            <h2>Inputs' + icon("cal-in-about",
        "Volts: feed the input a tone (from an output already calibrated, for one), press Read, measure the same tone "
        "with the DMM across the input, type it and press Set K: K = V / x_rms. Sound pressure: with the microphone in "
        "the calibrator press Read, then Set beside the calibrator's level, giving L_FS = L_cal minus the reading in "
        "dBFS; or give the microphone's sensitivity, which needs the input's K. Full-scale sine is the level in dB SPL "
        "that a full-scale sine stands for (plan, Eq. 79).") + '</h2>\n'),
    ('            <h2>Response curves</h2>\n'
     '            <p class="small">A curve is the device\'s response, which the equaliser removes: the latest single-channel FRA result through a loopback cable, a CSV file, or a microphone\'s correction file (REW\'s format).</p>\n',
     '            <h2>Response curves' + icon("cal-curve-about",
        "A curve is the device's response, which the equaliser removes, normalised to 0 dB at the calibration "
        "frequency. From FRA takes the latest single-channel FRA result, measured through a loopback cable; a file is "
        "a CSV of frequency, dB and optionally phase, or a microphone's correction file in REW's format, whose "
        "sensitivity line sets the full-scale level. Outside the curve's range the correction tapers to 0 dB over a "
        "third of an octave or holds the edge value; a boost limit caps the gain the equaliser may add.") + '</h2>\n'),
    ('<div class="plot-head"><h2>Target and equaliser</h2>',
     '<div class="plot-head"><h2>Target and equaliser' + icon("cal-plot-about",
        "Per input with a curve: dashed, the target (the inverted curve with its range rule and limit); solid, the "
        "equaliser's response. Its error is counted over the curve's range only.") + '</h2>'),
    ('            <h2>Calibration file</h2>\n'
     '            <p class="small">A calibration holds for one state of the interface: one setting of its gains, knobs and modes.</p>\n',
     '            <h2>Calibration file' + icon("cal-file-about",
        "A calibration holds for one state of the interface: one setting of its gains, knobs and modes. Save writes it "
        "to the data folder's calibration folder; Load puts a saved one in force. Its factors and offsets hold at the "
        "calibration frequency, where the curves are normalised to 0 dB. Each part exports and imports as CSV.")
     + '</h2>\n'),
    ('            <p class="small">Export: <a href="/calibration/outputs.csv">outputs</a>, <a href="/calibration/inputs.csv">inputs</a>,\n'
     '                <a href="/calibration/spl.csv">sound pressure</a>.</p>\n',
     '            <p class="small">Export CSV: <a href="/calibration/outputs.csv">outputs</a>, <a href="/calibration/inputs.csv">inputs</a>,\n'
     '                <a href="/calibration/spl.csv">sound pressure</a></p>\n'),
    ('            <h2>Windows volume</h2>\n',
     '            <h2>Windows volume' + icon("cal-vol-about",
        "Windows' volume and mute of each stream. A calibration records them when made; when they differ, readings in "
        "physical units are off by the difference, and the pages warn.") + '</h2>\n'),
    ('            <h2>Compensation</h2>\n'
     '            <p class="small">The engine compensates each input\'s curve with an IIR equaliser of peaking and shelving biquads, normalised to 0 dB at the calibration frequency.</p>\n',
     '            <h2>Compensation' + icon("cal-comp-about",
        "The engine runs each input's equaliser, peaking and shelving biquads chosen by least squares, in the input "
        "filter's stage after the high-pass and low-pass, so the scope, spectra and meters see the compensated input; "
        "the gateway corrects the lock-in and the FRA on the raw input. Biquads are added until the largest error over "
        "the curve's range is within the tolerance, up to 16 sections with the input filter's.") + '</h2>\n'),
]
for old, new in EDITS:
    n = t.count(old)
    if n != 1:
        raise SystemExit(f"anchor found {n} times: {old[:70]!r}")
    t = t.replace(old, new)
open(p, "w", encoding="utf-8", newline="\n").write(t)
print("done")
