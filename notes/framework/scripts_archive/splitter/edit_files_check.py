"""files_page_check.js: the FIL-7 check of files.css for the fixed layout (LAY-9). Run from the repository's root."""
from pathlib import Path
P = Path("frontend/checks/files_page_check.js")
raw = P.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"; s = raw.replace("\r\n", "\n")
old = """check("FIL-7: files.css gives the Size cells a least width and the action cells one line at the right (1 = yes)",
      /#rec-files td\\.num, #snap-files td\\.num \\{ width: 11ch; \\}/.test(css) &&
      /#rec-files td\\.act, #snap-files td\\.act \\{ text-align: right; white-space: nowrap; \\}/.test(css) ? 1 : 0, 1, 0);"""
new = """check("FIL-7, LAY-9: files.css gives a fixed layout, Size 11 characters (6.5em), the actions one line at the right, " +
      "a long name cut with an ellipsis (1 = yes)",
      /#rec-files, #snap-files \\{ table-layout: fixed; \\}/.test(css) &&
      /#rec-files col\\.f-size, #snap-files col\\.f-size \\{ width: 6\\.5em; \\}/.test(css) &&
      /#rec-files td\\.act, #snap-files td\\.act \\{ text-align: right; white-space: nowrap; \\}/.test(css) &&
      /#rec-files td:first-child, #snap-files td:first-child \\{ white-space: nowrap; overflow: hidden; text-overflow: ellipsis; \\}/
          .test(css) ? 1 : 0, 1, 0);"""
assert s.count(old) == 1
s = s.replace(old, new)
P.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", P)
