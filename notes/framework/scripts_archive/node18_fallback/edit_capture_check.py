"""frontend/checks/capture_png_text_check.js runs under a Node without zlib.crc32 (Ubuntu 24.04's Node 18.19.1 has
none; the check failed there with "zlib.crc32 is not a function" in build.sh --run-checks at 9f50c80d): its reference
CRC becomes zlib.crc32 where Node has it, else a bitwise CRC-32/ISO-HDLC written in the check from the catalogue's
parameters, one bit at a time and so independent of capture.js's table; the bitwise CRC is itself checked against the
catalogue's check value on every Node, and the line comparing with zlib.crc32 is printed as skipped where Node lacks
it. Exact replacements found once; the file keeps its line ends.

    python edit_capture_check.py REPOSITORY_ROOT
"""
import sys
from pathlib import Path

P = Path(sys.argv[1]) / "frontend" / "checks" / "capture_png_text_check.js"

EDITS = [
    ("""//   https://nodejs.org/docs/latest-v24.x/api/zlib.html#zlibcrc32data-value) on seeded random data; and the table's
//   constant 0xedb88320 as the catalogue's polynomial 0x04c11db7 with its 32 bits reversed;""",
     """//   https://nodejs.org/docs/latest-v24.x/api/zlib.html#zlibcrc32data-value) on seeded random data; and the table's
//   constant 0xedb88320 as the catalogue's polynomial 0x04c11db7 with its 32 bits reversed. Where Node has no
//   zlib.crc32 (Ubuntu 24.04's Node 18.19.1 has none), the reference is a CRC-32/ISO-HDLC computed here one bit at a
//   time from the catalogue's parameters, independent of capture.js's table, itself checked against the check value;
//   the line that compares with zlib.crc32 then says it is skipped;"""),
    ("""//   each CRC as zlib.crc32 gives it, the iTXt layout""",
     """//   each CRC as the reference gives it, the iTXt layout"""),
    ("""const hex = n => "0x" + (n >>> 0).toString(16).padStart(8, "0");
""",
     """const hex = n => "0x" + (n >>> 0).toString(16).padStart(8, "0");

// The reference CRC: Node's zlib.crc32 where this Node has it; else CRC-32/ISO-HDLC from the catalogue's parameters
// (reflected in and out, the polynomial 0x04c11db7 reflected to 0xedb88320, initial value and final XOR 0xffffffff),
// one bit at a time, which shares nothing with capture.js's table but the polynomial.
function bitwiseCrc32(data) {
    let c = 0xffffffff;
    for (const b of data) {
        c ^= b;
        for (let k = 0; k < 8; k++) c = c & 1 ? (c >>> 1) ^ 0xedb88320 : c >>> 1;
    }
    return (c ^ 0xffffffff) >>> 0;
}
const hasZlibCrc = typeof zlib.crc32 === "function";
const refCrc32 = hasZlibCrc ? data => zlib.crc32(data) >>> 0 : bitwiseCrc32;
const refName = hasZlibCrc ? "zlib.crc32" : "the bitwise CRC-32";
"""),
    ("""same("  the same by zlib.crc32", hex(zlib.crc32(Buffer.from("123456789", "ascii"))), "0xcbf43926");""",
     """same("  the same by the bitwise CRC-32", hex(bitwiseCrc32(Buffer.from("123456789", "ascii"))), "0xcbf43926");
if (hasZlibCrc) same("  the same by zlib.crc32", hex(zlib.crc32(Buffer.from("123456789", "ascii"))), "0xcbf43926");
else console.log(`  skip   the same by zlib.crc32: this Node (${process.version}) has none; the bitwise CRC-32 ` +
                 "is the reference below");"""),
    ("""        if (C.crc32(data) !== zlib.crc32(data)) differing++;""",
     """        if (C.crc32(data) >>> 0 !== refCrc32(data)) differing++;"""),
    ("""same("120 random buffers of 0 to 65537 bytes: CRCs differing from zlib.crc32", differing, 0);""",
     """same(`120 random buffers of 0 to 65537 bytes: CRCs differing from ${refName}`, differing, 0);"""),
    ("""// A PNG of one RGBA pixel: the signature, IHDR, IDAT and IEND, its CRCs by zlib.crc32.""",
     """// A PNG of one RGBA pixel: the signature, IHDR, IDAT and IEND, its CRCs by the reference."""),
    ("""    out.writeUInt32BE(zlib.crc32(out.subarray(4, 8 + data.length)), 8 + data.length);""",
     """    out.writeUInt32BE(refCrc32(out.subarray(4, 8 + data.length)), 8 + data.length);"""),
    ("""                  crcOk: b.readUInt32BE(at + 8 + n) === zlib.crc32(b.subarray(at + 4, at + 8 + n)),""",
     """                  crcOk: b.readUInt32BE(at + 8 + n) === refCrc32(b.subarray(at + 4, at + 8 + n)),"""),
    ("""same("every CRC as zlib.crc32 gives it", chunks.map(c => c.crcOk), chunks.map(() => true));""",
     """same(`every CRC as ${refName} gives it`, chunks.map(c => c.crcOk), chunks.map(() => true));"""),
]

raw = P.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
for old, new in EDITS:
    n = s.count(old)
    if n != 1:
        sys.exit(f"found {n} times: {old[:70]!r}")
    s = s.replace(old, new)
P.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("edited", P.name)
