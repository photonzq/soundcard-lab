"""One-off edit of ui_audit.md: a section on the user's report that the Lock-in page's Set demodulator and Demodulator
off showed over the floating windows, its cause, the fix (c390f38a) and the check. Appended at the end; refuses to run
twice. Argument: the path of ui_audit.md.
"""
import sys

SECTION = """
## Floating dialogs under the sticky button bars (the user's report, every page with such a bar)

The user reported that the Lock-in page's Set demodulator and Demodulator off showed over the floating windows. The
floating windows are the non-modal dialogs (`dialog.floating` in `style.css`): the gear's Settings dialog and the preset
windows on every page, and the knob, FFT, input-controls, generator and sweeps dialogs. A dialog opened with `show()`,
as these are (settings dialogs are not modal, so that the page stays in use), is not in the browser's top layer as
a modal dialog or a popover is; it was positioned (`position: fixed`) with no z-index, so every positioned element with a z-index
above 0 was painted over it. Two such elements lie in the pages: the sticky button bar at a panel's foot (REN-13; the
rule `.buttons:has(> :is(#fra-start, #sw-start, #f-apply, #imp-measure, #li-set, #rec-start, #tone-toggle, #src-start,
#imp-spot-start))`, z-index 2), and the main page's measurement table's sticky labels (z-index 1). The fault therefore
was not the Lock-in page's alone: the FRA's Start, the Sweeps' Run, the Filters' Apply, the Impedance page's Measure and
the Files page's Record showed over the dialogs the same way.

**Fixed** in c390f38a: `dialog.floating` takes `z-index: 10`, above both, and below the splitter's guide (1000), which
shows only while a splitter is dragged. The information bubbles are popovers, in the top layer, and were not affected.
`scripts_archive/dialog_stacking/dialog_stacking_check.py` opens the Settings dialog over each bar's first button in a
headless Microsoft Edge and asks which element is on top at the button's centre: with the style sheet of the commit
before, the button on the Lock-in, FRA, Sweeps, Filters, Impedance and Files pages; with the fix, the dialog on all
six. On the main page Tone was not shown without a running engine, so that page gave no reading either way; the same
rule covers it. A screenshot of the Lock-in page before and after showed the two buttons over the dialog and then under
it.
"""


def main():
    path = sys.argv[1]
    t = open(path, encoding="utf-8", newline="").read()
    if "\n## Floating dialogs under the sticky button bars" in t:
        sys.exit("the section is there already")
    nl = "\r\n" if "\r\n" in t else "\n"
    t = t.rstrip("\r\n") + nl + SECTION.replace("\n", nl)
    open(path, "w", encoding="utf-8", newline="").write(t)
    print("ui_audit.md: section appended")


if __name__ == "__main__":
    main()
