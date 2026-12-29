"""The FRA page's markup for the external mode (framework_plan.md, Sections 176.8 to 176.10; built as Section 176.11).

One-off edit of frontend/web/fra.html, run from the repository's root: the stepped sine's fields that act on a
stimulus of the program's own carry data-fra-played (hidden while no output is ticked); a line of its own says that no
output is ticked; the free run's Delay (ms) field (data-fra-free); and the External trigger's Hits averaged and Window
time constant (s) fields. Each replacement must match exactly once; the file keeps its own line endings.
"""
from pathlib import Path

p = Path("frontend/web/fra.html")
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
t = raw.replace("\r\n", "\n")

NO_OUTPUT_HELP = (
    "With no output ticked the Stepped sine plays nothing: it measures a device excited by something else, such as a "
    "shaker driven by another generator or the device's own operation. Both inputs are cut into segments of the "
    "Minimum dwell, rounded up to a power of two of samples (at most 262144), under a Hann window with half a segment "
    "of overlap, and averaged until Cancel. Every FFT bin from Start to Stop gets the gain and phase of H1 and H2, the "
    "coherence and the SNR of the average. A break in the input drops the segment being filled, and a segment in which "
    "an input reaches 0.999 FS is left out; the result line counts both. The run needs a Reference input, the signal "
    "that excites the device. The Impulse response's External trigger plays nothing either: give it more than one hit "
    "to average hits the same way. Tick an output to measure with a stimulus again.")
DELAY_HELP = (
    "How long the response lags the reference, for example the sound's travel from a loudspeaker to a microphone, "
    "about 2.9 ms per metre. The run delays the reference by as much before pairing the two inputs' segments, so that "
    "each response segment meets the reference that excited it; a lag left in place lowers the coherence by about "
    "(1 - lag / segment)^2. From 0 to below one segment.")
HITS_HELP = (
    "How many hits are averaged. 1 records one hit and shows its impulse response. From 2 the run averages H1, H2 and "
    "the coherence over the hits at every FFT bin and needs a Reference input, the force; the trigger is looked for "
    "on it. A record holding a second hit, or an input at 0.999 FS, is left out and counted, and the trigger is armed "
    "again after each record. Cancel keeps the hits averaged so far.")
TAU_HELP = (
    "Used when more than one hit is averaged. The response of each hit is weighted by e^(-t / tau) from the trigger "
    "on, tau being this time constant: a lightly damped structure then dies away within the Decay tail instead of "
    "being cut off at its end, which would spread each resonance over the neighbouring bins, and the noise late in "
    "the record counts less. Every mode then looks more damped: its decay rate is raised by 1 / tau and its damping "
    "ratio by 1 / (2 pi f0 tau). The curve fit's Q, window out column takes that out again. A fifth of the Decay "
    "tail leaves 0.7 % of the response at the record's end. 0: no window.")


def info(name, text):
    return (f'<button type="button" class="info" id="fra-{name}-help-i" data-info="fra-{name}-help" '
            f'aria-label="Information">&#xE946;</button><span id="fra-{name}-help" class="info-pop" '
            f'popover="manual">{text}</span>')


edits = [
    # the line that says no output is ticked, after the outputs' boxes
    ('<span id="fra-output" class="fra-outputs" data-fra-generated></span>\n',
     '<span id="fra-output" class="fra-outputs" data-fra-generated></span>\n'
     '                        <p id="fra-no-output" class="small accent-text span-2 fra-no-output" data-fra-free hidden>'
     'No output ticked: the run plays nothing and averages the two inputs.' + info("no-output", NO_OUTPUT_HELP) +
     '</p>\n'),
    ('<label for="fra-normalize" data-fra-single data-fra-step>Normalize at 1 kHz</label>',
     '<label for="fra-normalize" data-fra-single data-fra-step data-fra-played>Normalize at 1 kHz</label>'),
    ('<input id="fra-normalize" type="checkbox" data-fra-single data-fra-step checked>',
     '<input id="fra-normalize" type="checkbox" data-fra-single data-fra-step data-fra-played checked>'),
    ('<label for="fra-points" data-fra-step>Log-spaced points</label>',
     '<label for="fra-points" data-fra-step data-fra-played>Log-spaced points</label>'),
    ('<input id="fra-points" type="number" min="2" value="20" data-fra-step required>',
     '<input id="fra-points" type="number" min="2" value="20" data-fra-step data-fra-played required>'),
    ('<label for="fra-level" data-fra-generated>Stimulus peak (dBFS)</label>',
     '<label for="fra-level" data-fra-generated data-fra-played>Stimulus peak (dBFS)</label>'),
    ('<span class="auto-level-row" data-fra-generated><input id="fra-level" data-negative-level type="number" max="0" '
     'step="0.5" value="-24" data-fra-generated required>',
     '<span class="auto-level-row" data-fra-generated data-fra-played><input id="fra-level" data-negative-level '
     'type="number" max="0" step="0.5" value="-24" data-fra-generated data-fra-played required>'),
    ('<label for="fra-settle" data-fra-step>Settle (ms)</label>',
     '<label for="fra-settle" data-fra-step data-fra-played>Settle (ms)</label>'),
    ('<input id="fra-settle" type="number" min="5" step="any" value="70" data-fra-step required>',
     '<input id="fra-settle" type="number" min="5" step="any" value="70" data-fra-step data-fra-played required>'),
    # the free run's delay, after the Minimum dwell
    ('<input id="fra-dwell" type="number" min="0" step="any" value="240" data-fra-step required>\n',
     '<input id="fra-dwell" type="number" min="0" step="any" value="240" data-fra-step required>\n'
     '                        <label for="fra-delay" data-fra-free hidden>Delay (ms)' + info("delay", DELAY_HELP) +
     '</label>\n'
     '                        <input id="fra-delay" type="number" min="0" step="any" value="0" data-fra-free required '
     'disabled hidden>\n'),
    ('<label for="fra-refine" data-fra-step>Automatic refinement</label>',
     '<label for="fra-refine" data-fra-step data-fra-played>Automatic refinement</label>'),
    ('<span class="refine-row" data-fra-step><input id="fra-refine" type="checkbox" data-fra-step>',
     '<span class="refine-row" data-fra-step data-fra-played><input id="fra-refine" type="checkbox" data-fra-step '
     'data-fra-played>'),
    ('<label for="fra-align" data-fra-single data-fra-step>Align time (s)',
     '<label for="fra-align" data-fra-single data-fra-step data-fra-played>Align time (s)'),
    ('<input id="fra-align" type="number" min="0.1" step="any" value="1" form="fra-align-form" data-fra-single '
     'data-fra-step required>',
     '<input id="fra-align" type="number" min="0.1" step="any" value="1" form="fra-align-form" data-fra-single '
     'data-fra-step data-fra-played required>'),
    # the External trigger's hits and the response window, after the Decay tail
    ('<input id="fra-tail" type="number" min="0" step="any" value="1" data-fra-impulse data-fra-aperiodic required '
     'disabled hidden>\n',
     '<input id="fra-tail" type="number" min="0" step="any" value="1" data-fra-impulse data-fra-aperiodic required '
     'disabled hidden>\n'
     '                        <label for="fra-hits" data-fra-impulse data-fra-external hidden>Hits averaged' +
     info("hits", HITS_HELP) + '</label>\n'
     '                        <input id="fra-hits" type="number" min="1" max="65535" step="1" value="1" '
     'data-fra-impulse data-fra-external required disabled hidden>\n'
     '                        <label for="fra-tau-w" data-fra-impulse data-fra-external hidden>Window time constant '
     '(s)' + info("tau-w", TAU_HELP) + '</label>\n'
     '                        <input id="fra-tau-w" type="number" min="0" step="any" value="0" data-fra-impulse '
     'data-fra-external required disabled hidden>\n'),
    ('<button id="fra-align-run" type="button" data-fra-single data-fra-step disabled',
     '<button id="fra-align-run" type="button" data-fra-single data-fra-step data-fra-played disabled'),
    ('<p id="fra-align-line" class="small fra-align-line" data-fra-single data-fra-step>',
     '<p id="fra-align-line" class="small fra-align-line" data-fra-single data-fra-step data-fra-played>'),
]
for old, new in edits:
    n = t.count(old)
    assert n == 1, (n, old[:90])
    t = t.replace(old, new)
if crlf:
    t = t.replace("\n", "\r\n")
p.write_bytes(t.encode("utf-8"))
print("fra.html edited:", len(edits), "replacements")
