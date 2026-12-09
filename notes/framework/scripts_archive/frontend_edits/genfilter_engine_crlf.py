"""Convert the named files from LF to CRLF line endings (files already CRLF are left as they are)."""
import sys

for path in sys.argv[1:]:
    with open(path, "rb") as fh:
        data = fh.read()
    if b"\r\n" in data:
        print(f"{path}: already CRLF")
        continue
    with open(path, "wb") as fh:
        fh.write(data.replace(b"\n", b"\r\n"))
    print(f"{path}: converted")
