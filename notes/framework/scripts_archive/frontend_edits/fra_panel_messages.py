"""The FRA page's settings panel, the user's exception to reserved message lines: the rare messages (the filtered-input
note, the reference warning above Run, the shared-output warning under the message line) take no room while there is
nothing to say (the hidden attribute) and show their whole text, wrapping, when there is; the page may move then. The
run's message line under the progress bar shows its whole text, wrapping, and "Idle" (fra.css, #fra-message:empty) when
it has nothing to say. fra.html, fra.js, style.css, fra.css and fra_page_check.js follow.
Each anchor must occur exactly once; the files keep their line ends.
Usage: python fra_panel_messages.py <repository root>
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])

HTML = [
    ('<p id="fra-filtered-note" class="small accent-text msg-line" style="visibility: hidden" title="Measured on the '
     'filtered input; gain and phase divided by the filter\'s response.">',
     '<p id="fra-filtered-note" class="small accent-text" hidden>'),
    ('<p id="fra-reference-warn" class="small status-error"></p>', '<p id="fra-reference-warn" class="small status-error" hidden></p>'),
    ('<p id="fra-shared" class="small status-warning msg-line-link" role="status" style="visibility: hidden">',
     '<p id="fra-shared" class="small status-warning msg-line-link" role="status" hidden>'),
]

JS = [
    ("    // the note keeps its room when it does not apply (visibility), so that the buttons below never move\n"
     "    put(el(\"filtered-note\").style, \"visibility\", data && (data.filtered || data.filter_corrected) ? \"\" : \"hidden\");\n",
     "    // the note takes no room when it does not apply (the user's exception to reserved lines: a rare message)\n"
     "    put(el(\"filtered-note\"), \"hidden\", !(data && (data.filtered || data.filter_corrected)));\n"),
    ("    put(warn, \"textContent\", warnText);\n    put(warn, \"title\", warnText);\n",
     "    put(warn, \"textContent\", warnText);\n    put(warn, \"title\", warnText);\n"
     "    put(warn, \"hidden\", !warnText);  // no room while Run has no reason to be disabled (a rare message)\n"),
    ("    // the line keeps its room while there is nothing to say (visibility), so that the gate panel below never moves\n"
     "    const none = externalMode() || entries.length === 0;\n"
     "    put(note.style, \"visibility\", none ? \"hidden\" : \"\");\n",
     "    // the line takes no room while there is nothing to say (the user's exception to reserved lines: a rare message)\n"
     "    const none = externalMode() || entries.length === 0;\n"
     "    put(note, \"hidden\", none);\n"),
]

STYLE = [
    ("/* the FRA page's run message one line, cut with an ellipsis, its whole text as its title (fra.js, showStatus) */\n"
     "#fra-reference-warn, #fra-message, #fra-gate-message, #sw-steps {\n",
     "#fra-gate-message, #sw-steps {\n"),
]

FRA_CSS = [
    ("""/* A reserved warning line with a link the ellipsis never cuts (fra.js, showShared): one line of room, the text cut
   with an ellipsis there, its whole text as the line's title, the link beside it. */
.msg-line-link { display: flex; align-items: baseline; gap: 6px; min-height: 16px; }
.msg-line-link > span {
    flex: 1 1 auto;
    min-width: 0;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}""",
     """/* A warning with a link beside it (fra.js, showShared): its whole text, wrapping, the link at its right; no room while
   there is nothing to say (the hidden attribute). */
.msg-line-link { display: flex; align-items: baseline; gap: 6px; }
.msg-line-link > span { flex: 1 1 auto; min-width: 0; }
/* The run's message line under the progress bar: its whole text, wrapping; "Idle" while it has nothing to say. */
#fra-message:empty::before { content: "Idle"; color: var(--text2); }"""),
]

CHECK = [
    ("check(\"external trigger mode: shared-output note hidden, its room kept (1 = hidden)\",\n"
     "      !shown(\"shared\") && !$(\"shared\").hidden ? 1 : 0, 1, 0);\n",
     "check(\"external trigger mode: shared-output note hidden, no room kept (1 = hidden)\",\n"
     "      $(\"shared\").hidden ? 1 : 0, 1, 0);\n"),
    ("check(\"no shared signals: note hidden, its room kept and its text empty (1 = hidden)\",\n"
     "      !shown(\"shared\") && !$(\"shared\").hidden && $(\"shared-text\").textContent === \"\" ? 1 : 0, 1, 0);\n",
     "check(\"no shared signals: note hidden, no room kept, its text empty (1 = hidden)\",\n"
     "      $(\"shared\").hidden && $(\"shared-text\").textContent === \"\" ? 1 : 0, 1, 0);\n"),
    ("check(\"FRA-9: switching to empty impulse tab hides filtered-note, its room kept (1 = hidden)\",\n"
     "      !shown(\"filtered-note\") && !$(\"filtered-note\").hidden ? 1 : 0, 1, 0);\n",
     "check(\"FRA-9: switching to empty impulse tab hides filtered-note, no room kept (1 = hidden)\",\n"
     "      $(\"filtered-note\").hidden ? 1 : 0, 1, 0);\n"),
    ("    checkText(\"FRA-8: the rates agree again: the warning line empty\", $(\"reference-warn\").textContent, \"\");\n",
     "    checkText(\"FRA-8: the rates agree again: the warning line empty\", $(\"reference-warn\").textContent, \"\");\n"
     "    check(\"  and hidden, no room kept (1 = hidden)\", $(\"reference-warn\").hidden ? 1 : 0, 1, 0);\n"),
]


def edit(path, reps):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    t = raw.replace("\r\n", "\n")
    for old, new in reps:
        assert t.count(old) == 1, (path.name, old[:70])
        t = t.replace(old, new)
    path.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))


edit(ROOT / "frontend/web/fra.html", HTML)
edit(ROOT / "frontend/web/fra.js", JS)
edit(ROOT / "frontend/web/style.css", STYLE)
edit(ROOT / "frontend/web/fra.css", FRA_CSS)
edit(ROOT / "frontend/checks/fra_page_check.js", CHECK)
print("done: the FRA panel's rare messages in full without reserved room, the message line's Idle")
