import pathlib
p = pathlib.Path(r"frontend\checks\pages_header_check.py")
raw = p.read_bytes()
crlf = b"\r\n" in raw
t = raw.decode("utf-8").replace("\r\n", "\n")
edits = [
    ('"""The shared header on the five pages (notes/framework/interfaces.md, Section 8.3): loads /, /generator, /lockin, /fra\nand /files in',
     '"""The shared header on the six pages (notes/framework/interfaces.md, Section 8.3): loads /, /generator, /lockin, /fra,\n/meters and /files in'),
    ('("/fra", "FRA"), ("/files", "Files")]', '("/fra", "FRA"), ("/meters", "Meters"),\n         ("/files", "Files")]'),
]
for old, new in edits:
    assert t.count(old) == 1, old
    t = t.replace(old, new)
if crlf:
    t = t.replace("\n", "\r\n")
p.write_bytes(t.encode("utf-8"))
print("ok", crlf)
