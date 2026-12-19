"""One-off edit of frontend/web/style.css: the floating dialogs (dialog.floating, opened with show(): the knob, FFT,
input-controls, generator, sweeps and Settings dialogs and the preset windows) above the pages' sticky parts. A dialog
opened with show() is not in the top layer, as a modal one or a popover is; positioned with no z-index, it was painted
under every positioned element with a z-index above 0, so the sticky button bar at a panel's foot (z-index 2: Set
demodulator and Demodulator off on the Lock-in page, Start on the FRA page and the like) and the measurement table's
sticky labels (z-index 1) showed over it. Argument: the repository root.
"""
import os
import sys

p = os.path.join(sys.argv[1], "frontend", "web", "style.css")
t = open(p, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in t else "\n"
old = ("/* The generator page's settings dialogs are not modal and float where the script places them. */" + nl +
       "dialog.floating {" + nl +
       "    max-width: calc(100vw - 16px);" + nl +
       "    position: fixed;" + nl)
new = ("/* The generator page's settings dialogs are not modal and float where the script places them. Opened with show(),"
       + nl + "   a dialog is not in the top layer as a modal one or a popover is: its z-index puts it above the pages' sticky"
       + nl + "   parts, the button bar at a panel's foot (z-index 2) and the measurement table's labels (z-index 1), which"
       + nl + "   would otherwise show through it. */" + nl +
       "dialog.floating {" + nl +
       "    max-width: calc(100vw - 16px);" + nl +
       "    position: fixed;" + nl +
       "    z-index: 10;" + nl)
if t.count(old) != 1:
    sys.exit("expected one dialog.floating rule")
open(p, "w", encoding="utf-8", newline="").write(t.replace(old, new))
print("style.css edited")
