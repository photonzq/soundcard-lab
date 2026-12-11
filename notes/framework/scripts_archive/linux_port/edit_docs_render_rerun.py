"""framework_plan.md Section 37.5: the render checks and the files check run again on Linux after their fixes, one at a
time; the font the pages get on Linux; the count after the fixes. Argument: the repository root."""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
s = p.read_text(encoding="utf-8")


def rep(old, new):
    global s
    assert s.count(old) == 1, old[:70]
    s = s.replace(old, new)


rep("  at once; the checks now start Chrome with it on Linux (`programs.BROWSER_FLAGS`), and the render checks are to be\n"
    "  run again.\n",
    "  at once; the checks now start Chrome with it on Linux (`programs.BROWSER_FLAGS`). Run again one at a time, seven of\n"
    "  the nine pass in full. `page_render_check.py` fails only where it looks for the tone at the input.\n"
    "  `generator_render_check.py` finds 4 of the diagram's 24 blocks with text wider than the block: Linux has no Segoe\n"
    "  UI, and Chrome draws the pages in Noto Sans, the font `fc-match \"Segoe UI\"` names, which is wider. A browser on\n"
    "  Windows that opens the pages from the Linux machine still draws them in Segoe UI. A fallback font of Segoe UI's\n"
    "  widths for the pages is open.\n")
rep("  before on this machine, the gateway made them, and Delete rightly leaves them. They are still removed when empty,\n"
    "  but only the run's own files count now.\n",
    "  before on this machine, the gateway made them, and Delete rightly leaves them. They are still removed when empty,\n"
    "  but only the run's own files count now, and the check passes.\n\n"
    "With these fixes 23 of the 35 Python checks pass on the Linux machine; of the other 12, eleven need the tone at the\n"
    "input and one is the font.\n")
p.write_text(s, encoding="utf-8", newline="\n")
print("ok")
