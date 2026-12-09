"""Replace the FRA-through-the-filter check in dsp_checks.cpp (from its comment to `int main`), keeping CRLF endings."""
import sys

target, block_path = sys.argv[1], sys.argv[2]
with open(target, "rb") as fh:
    raw = fh.read()
crlf = b"\r\n" in raw
text = raw.decode("utf-8").replace("\r\n", "\n")
block = open(block_path, encoding="utf-8").read().replace("\r\n", "\n")
start_anchor = "// The FRA's swept and periodic runs through the filter of its slot"
end_anchor = "int main() {\n"
a, b = text.find(start_anchor), text.find(end_anchor)
if a < 0 or b < 0 or text.count(start_anchor) != 1 or b < a:
    sys.exit("anchors not found once")
text = text[:a] + block + text[b:]
out = text.replace("\n", "\r\n") if crlf else text
with open(target, "wb") as fh:
    fh.write(out.encode("utf-8"))
print("replaced; CRLF" if crlf else "replaced; LF")
