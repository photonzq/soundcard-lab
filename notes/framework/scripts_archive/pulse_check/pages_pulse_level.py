# The two source dialogs' markup for plan Section 126.7 (generator.html, index.html): an information icon after the
# level field with a note on the level, the band-limited edges' headroom, and digital against analog clipping; a Pulse
# width row after Duty or symmetry, a number in output samples or microseconds that, while set, gives the square its
# duty; and on the main page the duty's range 0 to 100 as on the Generator page (the ends refused by the page's script).
# Run from the repository root.
import pathlib


def note(prefix):
    items = [
        ("head", "The level"),
        ("text", "A peak in dB re full scale: a sine at 0 dBFS reaches full scale. For the noises it is their rms re a "
                 "full-scale sine, for a multitone the peak of its tones' sum, for a square or pulse half its peak to "
                 "peak."),
        ("head", "The headroom of a square, pulse or sawtooth"),
        ("item", "\u2022 Their edges are band-limited, and each overshoots by 8.9 % of its step: a square peaks 1.4 dB "
                 "above its level, a pulse two samples wide, where both overshoots meet, 2.34 times its level above its "
                 "baseline, 7.4 dB."),
        ("item", "\u2022 Between the samples the waveform can rise above its largest sample."),
        ("head", "Digital and analog clipping"),
        ("item", "\u2022 Digital: every sample above the output's level limit, 0 dBFS unless the engine was started with a "
                 "lower one, is held at the limit. That always happens, and the Generator page's sum block turns red "
                 "when it does."),
        ("item", "\u2022 Analog: the converter rebuilds the waveform between the samples, its peaks included, so the signal "
                 "can pass full scale where no sample does. Whether the output then clips depends on the headroom of the "
                 "converter and the stages after it, which the program does not know: it may not clip at all."),
        ("item", "\u2022 A level that keeps the waveform's peak under 0 dBFS avoids both."),
    ]
    cls = {"head": "info-head", "text": "info-text", "item": "info-item"}
    body = "".join(f'<span class="{cls[k]}">{t}</span>' for k, t in items)
    return (f'<button type="button" class="info" id="{prefix}-level-help-i" data-info="{prefix}-level-help" '
            f'aria-label="Information">&#xE946;</button><span id="{prefix}-level-help" class="info-pop info-wide" '
            f'popover="manual">{body}</span>')


def pulse_row(prefix, indent):
    return (f'{indent}<label for="{prefix}-pwidth" data-kind="wave" title="A square of this width, in samples of the '
            f'output or in microseconds, its duty following the frequency; empty for none">Pulse width</label>\n'
            f'{indent}<span class="knob-field"><input id="{prefix}-pwidth" data-kind="wave" type="number" min="0" '
            f'step="any" placeholder="none"><select id="{prefix}-punit" data-kind="wave" aria-label="Unit of the pulse '
            f'width"><option value="samples" selected>samples</option><option value="us">\u00b5s</option></select></span>\n')


EDITS = {
    "frontend/web/generator.html": [
        ('title="Step the level digit by digit">\u00b1</button></span>\n        <label id="d-volts-lab"',
         'title="Step the level digit by digit">\u00b1</button>' + note("d") + '</span>\n        <label id="d-volts-lab"'),
        ('        <input id="d-duty" data-kind="wave" type="number" min="0" max="100" step="any" value="50">\n',
         '        <input id="d-duty" data-kind="wave" type="number" min="0" max="100" step="any" value="50">\n'
         + pulse_row("d", "        ")),
    ],
    "frontend/web/index.html": [
        ('                <input id="src-level" data-negative-level data-kind="wave white pink sweep periodic multitone mls" '
         'type="number" max="0"\n                       step="0.5" value="-20">\n',
         '                <span class="knob-field"><input id="src-level" data-negative-level data-kind="wave white pink sweep '
         'periodic multitone mls" type="number" max="0"\n                       step="0.5" value="-20">' + note("src")
         + '</span>\n'),
        ('                <input id="src-duty" data-kind="wave" type="number" min="1" max="99" step="any" value="50">\n',
         '                <input id="src-duty" data-kind="wave" type="number" min="0" max="100" step="any" value="50">\n'
         + pulse_row("src", "                ")),
    ],
}
for name, pairs in EDITS.items():
    p = pathlib.Path(name)
    s = p.read_text(encoding="utf-8")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{name}: expected one match, found {n}: {old[:70]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8", newline="")
    print(name, "written")
# Afterwards the main page's wrapped level field, 161 characters on its first line, was split by hand into three lines
# (the id, the data-kind and its attributes, the value), the markup unchanged.
