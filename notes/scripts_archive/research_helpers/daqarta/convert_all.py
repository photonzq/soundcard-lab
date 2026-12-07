"""Convert every saved .htm/.html page in the downloads folder to a text
file in the text folder (same base name + .txt), using html2txt.convert
(main content cell for Daqarta pages, full text otherwise).

Usage: python -I convert_all.py <downloads_dir> <text_dir>
Standard library only; imports html2txt.py from this script's folder by
explicit path so nothing is loaded from the downloads folder.
"""
import importlib.util
import os
import sys

here = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location(
    "html2txt", os.path.join(here, "html2txt.py"))
html2txt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(html2txt)

src, dst = sys.argv[1], sys.argv[2]
os.makedirs(dst, exist_ok=True)
n = 0
for name in sorted(os.listdir(src)):
    if not name.lower().endswith((".htm", ".html")):
        continue
    text = html2txt.convert(os.path.join(src, name))
    base = os.path.splitext(name)[0]
    with open(os.path.join(dst, base + ".txt"), "w", encoding="utf-8") as f:
        f.write(text + "\n")
    n += 1
print(f"converted {n} files")
