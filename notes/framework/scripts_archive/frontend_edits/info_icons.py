"""Information icons (interfaces.md, Section 9.3): moves the pages' descriptions into bubbles behind an information
icon, and the explanatory half of live lines too, the values staying in view. Files: files.html, fra.html and fra.js,
generator.html and generator.js, lockin.html and lockin.js, style.css. The icons' behaviour (header.js) and their
style rules (style.css, button.info and .info-pop) were edited directly. Run once on the state before the change; it
stops at the first anchor that is not found exactly once.

    python info_icons.py <repository root>
"""
import re
import sys
from pathlib import Path

WEB = Path(sys.argv[1]) / "frontend" / "web"


def read(name):
    return (WEB / name).read_text(encoding="utf-8").replace("\r\n", "\n")


def write(name, s):
    (WEB / name).write_text(s, encoding="utf-8", newline="\n")


def sub(name, a, b):
    s = read(name)
    assert s.count(a) == 1, (name, a[:70], s.count(a))
    write(name, s.replace(a, b))


def resub(name, pattern, repl):
    """One match of the pattern (DOTALL), replaced by repl(match)."""
    s = read(name)
    found = list(re.finditer(pattern, s, re.S))
    assert len(found) == 1, (name, pattern[:70], len(found))
    m = found[0]
    write(name, s[:m.start()] + repl(m) + s[m.end():])


def words(text):
    return " ".join(text.split())


def icon(pid, hidden=False):
    """The icon: the browser's own button with the Info glyph; its id is the bubble's id with "-i"."""
    return (f'<button type="button" class="info" id="{pid}-i" data-info="{pid}" aria-label="Information"'
            f'{" hidden" if hidden else ""}>&#xE946;</button>')


def pop(pid, text=""):
    """The bubble: a span (allowed inside a paragraph, a heading or a summary) that is a manual popover."""
    return f'<span id="{pid}" class="info-pop" popover="manual">{text}</span>'


# ---- Files page: the two panel descriptions go behind icons in the panel titles
resub("files.html", r'<h2>Snapshots</h2>\s*<p class="small" style="margin: 0 0 8px 0">(.*?)</p>',
      lambda m: f'<h2>Snapshots{icon("snap-about")}{pop("snap-about", words(m.group(1)))}</h2>')
resub("files.html", r'<h2>Current results as CSV</h2>\s*<p class="small" style="margin: 0 0 8px 0">(.*?)</p>',
      lambda m: f'<h2>Current results as CSV{icon("csv-about")}{pop("csv-about", words(m.group(1)))}</h2>')

# ---- FRA page: what the reference is goes behind an icon in the setup's title; a missing channel stays in view
sub("fra.html", "<h2>Measurement setup</h2>",
    f'<h2>Measurement setup{icon("fra-reference-help")}'
    f'{pop("fra-reference-help", "Normalized gain and phase are relative to the measured 1 kHz point.")}</h2>')
sub("fra.html", '<p id="fra-reference-help" class="small">Normalized gain and phase are relative to the measured 1 kHz point.</p>',
    '<p id="fra-reference-warn" class="small status-error" hidden></p>')
sub("fra.js", '''    el("reference-help").textContent = insufficient ? "Two capture channels are required." :
        external ?''', '''    // what the reference is: in the setup title's information bubble; a missing channel stays in view
    el("reference-warn").textContent = insufficient ? "Two capture channels are required." : "";
    el("reference-warn").hidden = !insufficient;
    el("reference-help-i").hidden = insufficient;
    el("reference-help").textContent = insufficient ? "" :
        external ?''')
sub("style.css", ".fra-main #fra-devices, .fra-main #fra-reference-help { margin-bottom: 8px; }",
    ".fra-main #fra-devices, .fra-main #fra-reference-warn { margin-bottom: 8px; }")

# ---- generator page: what the preview shows goes behind an icon in the time preview's title; the measurement line
# keeps its window in view and the definition of the largest tone goes behind an icon
resub("generator.html", r'\s*<p class="small preview-note">(.*?)</p>', lambda m: "")
sub("generator.html", "<h2>Output in time</h2>",
    '<h2>Output in time</h2>' + icon("pv-about") + pop(
        "pv-about", "What the engine gives the output device: the sum of the tone and the sources on each output, "
        "after the level limit."))
sub("generator.html", '<p id="pv-meas-note" class="small"></p>',
    '<p class="small"><span id="pv-meas-note"></span>' + icon("pv-meas-about", True) + pop(
        "pv-meas-about", "The largest tone is the strongest line of the spectrum above 10 Hz, in dBFS of a sine's "
        "peak.") + "</p>")
sub("generator.js", '''    showIn($("pv-meas-note"), ch.length ? `Measured over the newest ${fnum(m.seconds, 2, 2, false)} s of output; the ` +
        "largest tone is the strongest line of the spectrum above 10 Hz, in dBFS of a sine's peak." : "");''',
    '''    showIn($("pv-meas-note"), ch.length ? `Measured over the newest ${fnum(m.seconds, 2, 2, false)} s of output.` : "");
    $("pv-meas-about-i").hidden = !ch.length;  // what the largest tone is: in the information bubble''')
sub("generator.js", '''        $("pv-meas-note").textContent = staleText();''',
    '''        $("pv-meas-note").textContent = staleText();
        $("pv-meas-about-i").hidden = true;''')
sub("style.css", ".preview-note {\n    margin: 0 0 4px 0;\n}\n\n", "")

# ---- lock-in page: the rate, offset and feedback descriptions behind icons in the titles and summaries; the loop
# lines keep their values in view and their breakdown and source go behind icons
resub("lockin.html", r'<h2>Output rate</h2>(.*?)\s*<p class="small">(One rate serves.*?)</p>',
      lambda m: f'<h2>Output rate{icon("li-rate-about")}{pop("li-rate-about", words(m.group(2)))}</h2>{m.group(1)}')
resub("lockin.html", r'<summary id="li-d-sum">Output-to-input offset: not set</summary>\s*<p class="small">(.*?)</p>',
      lambda m: '<summary><span id="li-d-sum">Output-to-input offset: not set</span>' + icon("li-d-about")
      + pop("li-d-about", words(m.group(1))) + "</summary>")
resub("lockin.html", r'<summary id="li-fb-sum">Feedback: off</summary>\s*<p class="small">(.*?)</p>',
      lambda m: '<summary><span id="li-fb-sum">Feedback: off</span>' + icon("li-fb-about")
      + pop("li-fb-about", words(m.group(1))) + "</summary>")
sub("lockin.html", '<p id="li-d-loop" class="small"></p>',
    '<p class="small"><span id="li-d-loop"></span>' + icon("li-d-loop-about", True) + pop("li-d-loop-about") + "</p>")
sub("lockin.html", '<p id="li-fb-loop" class="small"></p>',
    '<p class="small"><span id="li-fb-loop"></span>' + icon("li-fb-loop-about", True) + pop("li-fb-loop-about") + "</p>")
sub("lockin.js", '''    $("li-d-loop").textContent = delta.loop_ms != null ?
        `Loop through the interface about ${delta.loop_ms.toFixed(1)} ms (output queue ${delta.queue_ms.toFixed(1)} ms, ` +
        `beyond the time stamps ${delta.outside_ms.toFixed(1)} ms, polls 4 ms): a feedback loop could follow about ` +
        `${g(delta.crossover_hz, 2)} Hz at a 45° margin.` : "";''',
    '''    // the values in view, what the loop is made of in the information bubble
    const loop = delta.loop_ms != null;
    $("li-d-loop").textContent = loop ? `Loop through the interface about ${delta.loop_ms.toFixed(1)} ms: a feedback ` +
        `loop could follow about ${g(delta.crossover_hz, 2)} Hz at a 45° margin.` : "";
    $("li-d-loop-about").textContent = loop ? `The loop is the output queue (${delta.queue_ms.toFixed(1)} ms), the ` +
        `time beyond the time stamps (${delta.outside_ms.toFixed(1)} ms) and the gateway's polls (4 ms).` : "";
    $("li-d-loop-about-i").hidden = !loop;''')
sub("lockin.js", '''    $("li-fb-loop").textContent = delta && delta.loop_ms != null ?
        `Last offset measurement: loop about ${delta.loop_ms.toFixed(1)} ms, a crossover of about ` +
        `${g(delta.crossover_hz, 2)} Hz at a 45° margin (Eq. 42 of the plan).` :
        "Measure the offset to see the loop through the interface and the crossover it allows.";''',
    '''    const loop = delta && delta.loop_ms != null;  // the values in view, where the crossover comes from in the bubble
    $("li-fb-loop").textContent = loop ?
        `Last offset measurement: loop about ${delta.loop_ms.toFixed(1)} ms, a crossover of about ` +
        `${g(delta.crossover_hz, 2)} Hz at a 45° margin.` :
        "Measure the offset to see the loop through the interface and the crossover it allows.";
    $("li-fb-loop-about").textContent = loop ? "The crossover is the highest frequency a loop with this delay can " +
        "follow at a 45° phase margin (Eq. 42 of the plan)." : "";
    $("li-fb-loop-about-i").hidden = !loop;''')
print("done")
