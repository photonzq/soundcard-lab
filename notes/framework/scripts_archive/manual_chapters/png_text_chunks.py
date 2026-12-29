"""The text chunks (tEXt, iTXt, zTXt, tIME, eXIf) of PNG files, one line each, to see what a picture carries besides
its image before it goes into the repository: the pages' exported pictures write their bar's lines, the moment and
the input device into iTXt (frontend/web/capture.js, plan Section 170.9); a browser's screenshot carries none.
Usage: python png_text_chunks.py <file.png> [...]
"""
import struct
import sys

for name in sys.argv[1:]:
    data = open(name, "rb").read()
    i, found = 8, []
    while i + 8 <= len(data):
        n = struct.unpack(">I", data[i:i + 4])[0]
        kind = data[i + 4:i + 8].decode("latin-1")
        if kind in ("tEXt", "iTXt", "zTXt", "tIME", "eXIf"):
            body = data[i + 8:i + 8 + n]
            found.append(f"{kind}: " + (body.hex() if kind == "tIME" else
                                        body.replace(b"\x00", b" | ").decode("utf-8", "replace").replace("\n", " / ")))
        i += 12 + n
    print(f"{name}:")
    for line in found or ["no text chunks"]:
        print(f"  {line}")
