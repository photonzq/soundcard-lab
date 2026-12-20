"""interfaces.md: Section 9.10 (the floating dialogs' title bar, Close in it, dragging, the first focus, the check in a
headless Edge) inserted before Section 10, and the two passages that placed Close elsewhere brought up to date: the
naming rule's sentence on the close glyph (Section 8) and the filter editor's buttons at its bottom (Section 25.5).
Each anchor must occur once; the file keeps its line endings.

Usage: python notes_dialog_bar.py <repository root>"""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "notes" / "framework" / "interfaces.md"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")


def once(old, new):
    global s
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"anchor found {n} times: {old[:70]!r}")
    s = s.replace(old, new)


once("block likewise; the Close glyph closes only a plot panel, and a settings button reads \"Settings…\", except a meter",
     "block likewise; the Close glyph closes only a plot panel or, in its title bar, a floating dialog (Section 9.10), and a\n"
     "settings button reads \"Settings…\", except a meter")

once("whole scrolls when it is taller than the window, with Apply, Revert, Off and Close kept at its bottom over the blocks\n"
     "scrolling under them (the dialog's bottom padding moved into their row).",
     "whole scrolls when it is taller than the window, with Apply, Revert and Off kept at its bottom over the blocks\n"
     "scrolling under them (the dialog's bottom padding moved into their row), and Close, the glyph in its title bar, kept\n"
     "at its top (Section 9.10).")

SECTION = """### 9.10 Floating dialogs have a title bar to move them by, with Close in it

The user asked for the dialogs to be movable, with a title bar that holds the close button where a dialog has one. The
pages' floating dialogs (`dialog.floating`: not modal, opened with `show()`, placed by their opener beside the button
that opened them) all begin with their title, an `h2`, and end with a row of buttons whose Close shuts them. So
`header.js`, which every page loads, gives them all the bar in one place (`titleBar`), and no page's markup changed.

1. **The bar.** The title spans the dialog's top, over the browser's padding of 1em, as a window's title bar does: at
   least 32 px high, in the page background (`--page`, `#F3F3F3`) with a divider in the plot frame's colour (`--frame`)
   under it, and the move pointer over it. It keeps the title's information icon where there is one, and it stays at
   the top while a dialog taller than the window scrolls (`position: sticky`). The styles are `h2.dlg-bar` and
   `button.dlg-close` in `style.css`.
2. **Close in the bar.** The dialog's own Close button, the button of its button row whose id ends in "close", moves to
   the bar's right end with its id and its listeners unchanged, so every page's code that shuts the dialog still does.
   It shows the close glyph of the Windows icon font (ChromeClose, U+E8BB; Section 9's icon font where Segoe is
   missing) without a frame, 40 px wide over the bar's height; under the pointer it turns red, in the pages' error
   colour (`SystemFillColorCritical` [U1]) with a white glyph, as a Windows window's close button does, and a little
   darker when pressed. Its name for screen readers and its tooltip are "Close". A row left without buttons goes: the
   knob, the FFT length and window, Settings, Preset loaded, Curve fit, both Automatic refinement dialogs and Plots. A
   row with other buttons keeps them at the dialog's foot: Start (Source, Tone generator), Refresh (Gain and
   microphone), Load (Load preset), Apply, Revert and Off (the filter editor), Apply and Off (the modulation editor),
   and Measure noise, Measure speech, Analyse recording and Cancel (STI levels). Escape shuts every dialog as before.
3. **Dragging.** A press of the left button on the bar, outside its buttons and the information icon, moves the dialog
   with the pointer until the button is released (the bar captures the pointer), and the dialog stays 8 px inside the
   window, the margin the openers keep. An information bubble of the dialog shuts at the press, since it would stay
   where it was. A press on the icon or on Close does what it did. The dialog keeps its new place while it is open; each
   opener places it again beside its button when it opens, as before (the user did not ask for places to be kept). A
   resize of the window, or a dialog grown by settings that appear, brings an open dialog back inside the window.
4. **The first focus.** Opening a dialog with `show()` focuses its element with `autofocus` or, without one, its first
   control in the document's order (the dialog focusing steps of HTML). With Close moved to the top, that control
   became the close glyph in six dialogs (Settings, Load preset, Preset loaded, both Automatic refinement dialogs and
   Plots), where a press of Enter or Space would have shut the dialog just opened. So the glyph is disabled while
   `show()` runs, and the focus goes where it went before the glyph moved, which the check below compares with the
   committed files for every dialog; Preset loaded, whose only control is Close, gives the focus to the glyph, as it
   gave it to Close at its foot. Opening Settings focuses its first information icon, which shows its bubble; it did
   so before.
5. **Dialogs built later.** The dialogs a script builds (the filter and modulation editors, Curve fit, both Automatic
   refinement dialogs, Settings and the preset windows) get their bar at their first `show()`, through a wrapper of
   `HTMLDialogElement.prototype.show` in `header.js`; the dialogs a page's markup holds get it when `header.js` loads.

Checks. `scripts_archive/dialog_bar/dialog_bar_shots.py` opens each dialog in a headless Microsoft Edge, the pages
served as files without a gateway: on the main page the knob, the FFT length and window, Gain and microphone,
Settings, Load preset and Preset loaded; on the Generator page Source, Tone generator, the filter editor and the
modulation editor; on the Lock-in page the knob; on the FRA page STI levels, Curve fit and Automatic refinement; on the
Sweeps page Plots and Automatic refinement (the Generator page's knob and FFT dialogs are the main page's markup and
were not opened there). Then it opens Settings, the filter editor and Curve fit again in a window 600 px high, where
they scroll. For each it checks that the title takes one line, that Close is in the bar, that the first focus is the
one before the glyph moved, that a drag of the bar with the browser's own mouse events moves the dialog by the
pointer's path (or up to 8 px from an edge), that a drag far past the top left corner stops 8 px inside, that a press
on the bar's information icon leaves the dialog in place, that the bar stays at the top of a scrolled dialog, and that
a click on the glyph shuts the dialog. It also places the Tone generator dialog against the right edge of a window
1600 px wide and narrows the window to 1280 px: the dialog comes back to 8 px inside. All 128 checks pass, and the
screenshots of every dialog, with the glyph under the pointer and scrolled, were looked at. The pages' node checks
(`frontend/checks/*.js`, 29 of them) pass. Two earlier runs failed on whole pages (no title bar on any of a page's
dialogs, an opener that threw) while another session's screenshot script used the same fixed ports, those of
`knob_shots.py`; a third could not start its file server for that reason. The script now takes ports of its own.

"""
once("## 10. Results computed by the engine: the results mapping\n",
     SECTION + "## 10. Results computed by the engine: the results mapping\n")

out = s.replace("\n", "\r\n") if crlf else s
p.write_bytes(out.encode("utf-8"))
print(f"interfaces.md written ({'CRLF' if crlf else 'LF'})")
