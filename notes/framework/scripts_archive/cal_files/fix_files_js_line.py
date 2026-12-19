"""One-off edit after edit_files_page.py: the Calibrations table's header line in frontend/web/files.js, over 120
characters, split in two; the page unchanged. Argument: the repository root.
"""
import os
import sys

p = os.path.join(sys.argv[1], "frontend", "web", "files.js")
t = open(p, encoding="utf-8", newline="").read()
old = ('            "class=\\"f-act\\"></colgroup><tr><th>Calibration</th><th>Note</th><th class=\\"num\\">Size</th><th></th></tr>" +')
new = ('            "class=\\"f-act\\"></colgroup><tr><th>Calibration</th><th>Note</th><th class=\\"num\\">Size</th>" +\n'
       '            "<th></th></tr>" +')
if t.count(old) != 1:
    sys.exit("expected one header line")
t = t.replace(old, new if "\r\n" not in t else new.replace("\n", "\r\n"))
open(p, "w", encoding="utf-8", newline="").write(t)
print("split")
