"""Calls capture_check.py's PNG-text test (picture_text) from its run, after the main page's tests, and describes the
test in the check's docstring (framework_plan.md, Section 170.9). Run in frontend/checks; each anchor must occur once.
"""
from pathlib import Path

p = Path("capture_check.py")
t = p.read_bytes().decode("utf-8")
old = "            await main_page(cdp, base, out)\n"
assert t.count(old) == 1
t = t.replace(old, old + "            await picture_text(cdp)\n")
old2 = ("  sends it to the upload (pictures/), Copy picture clicked as a user clicks puts a PNG on the clipboard (the write\n"
        "  started in the click, framework_plan.md, Section 171.3), Escape closes it, and Shift with the right-click leaves\n"
        "  the browser's own menu;\n")
assert t.count(old2) == 1, t.count(old2)
new2 = old2 + ("- the text in the picture's PNG (framework_plan.md, Section 170.9): right after IHDR the iTXt chunks Title,\n"
               "  Creation Time, Description and, with a state on the page, Source, and a tIME, every CRC as zlib computes it,\n"
               "  the texts as the bar gives them, read by this script and by Pillow; in the downloaded file too; and whether\n"
               "  the clipboard's PNG keeps them, reported only;\n")
t = t.replace(old2, new2)
p.write_bytes(t.encode("utf-8"))
print("ok")
