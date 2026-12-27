"""One-off edit of notes/framework/ui_audit.md: the user's report that the gear's Settings dialog opens with an
information bubble shown, as a section at the note's end: the cause (a dialog's opening focus on an information icon,
whose focus listener shows its bubble), the seven dialogs found by a reading of the markup and the scripts, the two
fixes put to the user, with the two set aside and why, and the status: open for the user's choice, or, given the fix's
commit, fixed by the user's choice A.

    python edit_audit_info_focus.py NOTE [HASH]

NOTE is the note's path (the working file, or a copy of HEAD's text for the commit). Without the section, it is
appended; with it, it is written again in place (from its heading to the next "## " heading or the end). HASH, the
commit of the fix, gives the fixed status.
"""
import sys

HEAD = "## An information bubble opens with seven dialogs (the user's report, the Settings dialog on every page)"

BODY = """
The user reported that a click on the gear in the header, which opens the Settings dialog on every page, always shows
an information bubble, where a bubble should show only when its icon is pointed at or clicked. The bubble is that of
the information icon beside the dialog's first heading, Audio interface. Opening a dialog with `show()` focuses its
element with `autofocus` or, without one, its first element that Tab reaches: the dialog focusing steps
([HTML Living Standard, Section 4.11.4](https://html.spec.whatwg.org/multipage/interactive-elements.html#dialog-focusing-steps))
take the dialog's focus delegate, which is its autofocus delegate where there is one, and otherwise its first
descendant that is sequentially focusable
([Section 6.6.4, the focus delegate, step 6.2](https://html.spec.whatwg.org/multipage/interaction.html#focus-delegate)).
An element with `tabindex="-1"` and `autofocus` is an autofocus delegate
([Section 6.6.4, the autofocus delegate](https://html.spec.whatwg.org/multipage/interaction.html#autofocus-delegate));
one with `tabindex="-1"` alone is not sequentially focusable and is passed over. `header.js` shows an icon's bubble
while the icon has the focus (its `focus` listener; interfaces.md, Section 9.3), and its wrapper of `show()` keeps the
title bar's close glyph out of the opening focus (interfaces.md, Section 9.10, item 4) but not an information icon. A
dialog whose first such element is an information icon therefore opens with that icon's bubble shown; Section 9.10
recorded it for Settings.

A reading of the pages' markup and of the scripts that build dialogs, without a run in a browser (the program is in
use), finds seven such dialogs: Settings (every page, `settings.js`), the knob (main page, Generator and Lock-in pages),
FFT length and window (main page and Generator page), Automatic refinement (FRA and Sweeps pages, `refine_ui.js`), and
on the FRA page Decay views (`fra_decay.js`), the Nyquist popup (`nyquist_popup.js`) and Curve fit (`fra_fit.js`).
In the knob and FFT dialogs the opener then moves the focus to the chosen digit or row (`knob.js`, `fftdialog.js`), so
that the bubble shows until it goes 300 ms after its icon loses the focus; in the other five it stays. Decay views and
the Nyquist popup give their title `tabindex="-1"` without `autofocus`, which does not take the opening focus. Seven
other dialogs give it to their title, or to a list, with `autofocus`, for this reason: STI levels, Source, Tone
generator, Gain and microphone, the Meters page's peaks, the modulation editor (its title) and the filter editor (its
Kind list). Plots begins with a tick box, and Automatic level with a tick box that has `autofocus`.

Two fixes were put to the user:

- **A. The title takes the opening focus in each of the seven**, as in the seven others: `tabindex="-1"` and
  `autofocus` on the title, in `settings.js`, `index.html`, `generator.html`, `lockin.html`, `refine_ui.js`,
  `fra_decay.js`, `nyquist_popup.js` and `fra_fit.js`; `refine_ui.js` and `fra_fit.js` name the `h2` itself as the
  title, which then gains a span. Nothing that acts or shows a bubble holds the focus when a dialog opens; a first Tab
  goes on to the icon, whose bubble then shows, as on any Tab onto an icon. Each new dialog that starts with an icon
  needs the same attributes.
- **B. `header.js` keeps every dialog's opening off its information icons**: its wrapper of `show()` marks the
  opening, an icon focused while it runs shows no bubble, and where the opening focus has landed on an icon, the
  dialog's title (the element its `aria-labelledby` names, given `tabindex="-1"`) takes the focus. Every dialog,
  present and future, then opens as the seven with a title focus do, from one place and with no change to the pages;
  a dialog that names its own `autofocus` keeps it.

Two others were set aside. Keeping the icons out of the opening as the close glyph is kept out, disabled while `show()`
runs, would move the focus to the first other control: in the knob dialog that is Step down, so that a press of Enter
right after the knob opens would step its value down. Showing a bubble on focus only for a keyboard focus
(`:focus-visible`) would not hold: the suggested heuristics of
[Selectors Level 4, Section 9.4](https://www.w3.org/TR/selectors-4/#the-focus-visible-pseudo) count an element that
takes the focus by itself in a freshly opened dialog as keyboard focus, and they are suggestions, which each browser
follows in its own way.
"""

OPEN = """
**Status: open**, for the user's choice between A and B.
"""

FIXED = """
**Fixed** in `{h}`, the user's choice A: each of the seven gives its title `tabindex="-1"` and `autofocus`, so
that the opening focus is on the title and no bubble shows; in `refine_ui.js` and `fra_fit.js` the `h2` gains a span
that carries the title's id, and the knob and FFT dialogs then focus the chosen digit or row, as before. interfaces.md
Sections 9.3 and 9.10 say so. `info_icons_check.js` reads every dialog of the pages' markup for an opening focus on an
information icon, and every script that builds a floating dialog with icons for an element with `autofocus`: on the
code before the fix it fails for the knob (main page, Generator and Lock-in pages), FFT length and window (main page and
Generator page) and the five scripts, and with the fix all its 412 checks pass, as do the other 31 page check programs.
The fix was checked by these readings, not in a browser. The opening focus that
`scripts_archive/dialog_bar/dialog_bar_shots.py` recorded on 20 December 2026, an icon in Settings, Curve fit and both
Automatic refinement dialogs, is that of the code before the fix.
"""


def main():
    path = sys.argv[1]
    h = sys.argv[2][:8] if len(sys.argv) > 2 else None
    raw = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    section = HEAD + "\n" + BODY + (FIXED.format(h=h) if h else OPEN)
    at = t.find(HEAD)
    if at < 0:
        t = t.rstrip("\n") + "\n\n" + section
    else:
        end = t.find("\n## ", at + len(HEAD))
        rest = t[end + 1:] if end >= 0 else ""
        t = t[:at] + section + ("\n" + rest if rest else "")
    open(path, "w", encoding="utf-8", newline="").write(t.replace("\n", nl))
    print("written", path, "fixed" if h else "open")


if __name__ == "__main__":
    main()
