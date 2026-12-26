"""Appends the folder of plan Section 159's figure PDFs, notes/framework/research_records/android_port/local/, to the
repository's .gitignore (the block of the figures' PDFs kept locally), in the file's own line endings, unless the line
is there already. Run from the repository root. No arguments.
"""
from pathlib import Path

p = Path(".gitignore")
data = p.read_bytes()
nl = b"\r\n" if b"\r\n" in data else b"\n"
line = b"notes/framework/research_records/android_port/local/"
if line in data:
    print("already there")
else:
    if not data.endswith(nl):
        data += nl
    p.write_bytes(data + line + nl)
    print("appended; line ending", "CRLF" if nl == b"\r\n" else "LF")
