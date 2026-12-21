"""One-off: is .git/index intact as Python reads it? Header, entry count, extensions and the SHA-1 trailer."""
import hashlib
import os
import struct
import sys
import time

path = sys.argv[1]
st = os.stat(path)
data = open(path, "rb").read()
print(f"{path}: {len(data)} B on read, {st.st_size} B by stat, modified {time.strftime('%H:%M:%S', time.localtime(st.st_mtime))}")
sig, ver, n = data[:4], *struct.unpack(">II", data[4:12])
print(f"signature {sig!r}, version {ver}, {n} entries")
ok = hashlib.sha1(data[:-20]).digest() == data[-20:]
print(f"SHA-1 trailer matches the content: {ok}")
# walk the entries (versions 2 and 3; version 4 compresses paths and is not walked here)
if ver in (2, 3):
    pos = 12
    for _ in range(n):
        flags = struct.unpack(">H", data[pos + 60:pos + 62])[0]
        extended = ver == 3 and flags & 0x4000
        start = pos + 62 + (2 if extended else 0)
        end = data.index(b"\x00", start)
        entry_len = end - pos + 1
        pos += (entry_len + 7) // 8 * 8
    exts = []
    while pos < len(data) - 20:
        name, size = data[pos:pos + 4], struct.unpack(">I", data[pos + 4:pos + 8])[0]
        exts.append((name, size))
        pos += 8 + size
    print(f"extensions: {exts}; parse ends at {pos}, trailer at {len(data) - 20}")
