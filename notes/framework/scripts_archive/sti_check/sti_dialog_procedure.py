# The STI Levels dialog's information note (frontend/web/fra.html, fra-sti-d-help) rewritten, as the user asked, to
# lead with how an STI measurement is done and how the noise and speech levels are taken: four numbered steps, then
# how the levels are taken, the other sources and the calibration, in the headed layout of the Settings dialog's notes
# (style.css: info-head, info-item; info-wide for a long note). The facts are those of plan Sections 106.2, 106.3 and
# 106.10. Run from the repository root.
import pathlib
import re

ITEMS = [
    ("head", "A measurement in four steps"),
    ("item", "1. Impulse response: measure it on this page with the impulse method, the microphone at the listener "
             "and the sweep from 89 Hz or lower to 11.3 kHz or higher."),
    ("item", "2. Noise: the microphone in place, the sound system silent, the room's usual noise present (ventilation, "
             "traffic, people): pick Noise Measured, press Measure noise."),
    ("item", "3. Speech: play the test noise from the talker's loudspeaker (Generator page: Periodic noise, Spectrum "
             "Speech, IEC 60268-16, 89 Hz or lower to 11.3 kHz or higher), its level set so that a sound level meter "
             "1 m in front reads 60 dB(A), normal vocal effort, or 66 dB(A), raised. Pick Speech Measured, press "
             "Measure speech."),
    ("item", "4. Read the STI in the panel; it follows every change of the levels."),
    ("head", "How the levels are taken"),
    ("item", "\u2022 Both are octave levels, 125 Hz to 8 kHz, of the response input, shown in dBFS, averaged over "
             "Measuring time after 0.25 s for the filters to settle; give a fluctuating noise longer. Not during an "
             "FRA run."),
    ("item", "\u2022 The speech, measured with the noise in it, has the noise taken away, power from power; an octave "
             "less than 0.1 dB above the noise is refused. Measured on one input, the two need no calibration for "
             "the noise's effect, which depends only on their difference."),
    ("head", "Other sources"),
    ("item", "\u2022 Speech spectrum at a level: IEC 60268-16's male speech spectrum (Table A.4) at the dB(A) typed, "
             "as the level at the listener. 60 and 66 dB(A) hold 1 m from the talker: for a listener farther away "
             "or speech through a sound system, measure it."),
    ("item", "\u2022 Typed per octave: seven levels in dB SPL, from an octave-band sound level meter or a specification."),
    ("item", "\u2022 From a recording: a WAV file or a recording of the data folder, channel 1, 2, \u2026 or mix, read as "
             "if through the response input: a noise of another time, such as occupied hours."),
    ("head", "Calibration"),
    ("item", "\u2022 Masking and the hearing threshold need dB SPL: typed levels and the spectrum are; measured ones need "
             "the Calibration page's sound pressure calibration of the response input."),
    ("item", "\u2022 Without it, two measured levels still give the noise's effect, and the panel says masking and the "
             "threshold were left out; a measured level beside a typed one or the spectrum is refused."),
]


def note_html():
    cls = {"head": "info-head", "item": "info-item"}
    return "".join(f'<span class="{cls[k]}">{t}</span>' for k, t in ITEMS)


def edit(s):
    # the note as it was, or as this script wrote it before (info-wide added), so that the script can run again
    pat = re.compile(r'<span id="fra-sti-d-help" class="info-pop(?: info-wide)?" popover="manual">.*?</span></h2>', re.S)
    if len(pat.findall(s)) != 1:
        raise SystemExit("the note is not there once")
    new = f'<span id="fra-sti-d-help" class="info-pop info-wide" popover="manual">{note_html()}</span></h2>'
    return pat.sub(lambda m: new, s)


if __name__ == "__main__":
    p = pathlib.Path("frontend/web/fra.html")
    p.write_text(edit(p.read_text(encoding="utf-8")), encoding="utf-8", newline="")
    print("fra.html written")
