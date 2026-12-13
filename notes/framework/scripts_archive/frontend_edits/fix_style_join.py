"""style.css: remove the literal backslash-n line that a mis-escaped append left before the zoom styles, and give every
line the file's own line ending."""
import pathlib
import sys

p = pathlib.Path(sys.argv[1])
raw = p.read_bytes()
crlf_lines = raw.count(b"\r\n")
lf_lines = raw.count(b"\n")
print(f"before: {crlf_lines} CRLF of {lf_lines} line ends")
s = raw.decode("utf-8").replace("\r\n", "\n")
bad = "#fra-polar-panel { min-height: 420px; }\n\\n\n/* The zoom of a plot"
assert s.count(bad) == 1, "the literal backslash-n line was not found once"
s = s.replace(bad, "#fra-polar-panel { min-height: 420px; }\n\n/* The zoom of a plot")
use_crlf = crlf_lines > lf_lines / 2  # the file's own line ending, by majority
out = s.replace("\n", "\r\n") if use_crlf else s
p.write_bytes(out.encode("utf-8"))
print("after:", "CRLF" if use_crlf else "LF", "throughout")
