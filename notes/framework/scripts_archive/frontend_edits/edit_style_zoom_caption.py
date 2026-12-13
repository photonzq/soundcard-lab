"""style.css: the zoom buttons keep 8 px from scale controls or window buttons after them (both of which set
margin-left: auto, at a specificity of two classes), and every line ends in CRLF as the file's do in the repository.
Usage: python edit_style_zoom_caption.py <path to frontend/web/style.css>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1])
s = p.read_bytes().decode("utf-8").replace("\r\n", "\n")
old = ".zoom-tools + .scales { margin-left: 8px; }\n"
new = ".plot-head .zoom-tools + .scales, .plot-head .zoom-tools + .caption { margin-left: 8px; }\n"
assert s.count(old) == 1, s.count(old)
s = s.replace(old, new)
p.write_bytes(s.replace("\n", "\r\n").encode("utf-8"))
print("style.css edited; CRLF")
