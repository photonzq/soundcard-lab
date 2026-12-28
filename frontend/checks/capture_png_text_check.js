// Checks the text that web/capture.js writes into a plot's picture (framework_plan.md, Section 170.9), in Node:
//
// - the CRC against two references: the check value 0xcbf43926 of CRC-32/ISO-HDLC, the CRC of the ASCII "123456789"
//   (G. Cook, "Catalogue of parametrised CRC algorithms with 17 bits or more",
//   https://reveng.sourceforge.io/crc-catalogue/17plus.htm#crc.cat.crc-32-iso-hdlc), and Node's zlib.crc32 (Node.js
//   documentation, zlib, "zlib.crc32(data[, value])", added in v22.2.0,
//   https://nodejs.org/docs/latest-v24.x/api/zlib.html#zlibcrc32data-value) on seeded random data; and the table's
//   constant 0xedb88320 as the catalogue's polynomial 0x04c11db7 with its 32 bits reversed. Where Node has no
//   zlib.crc32 (Ubuntu 24.04's Node 18.19.1 has none), the reference is a CRC-32/ISO-HDLC computed here one bit at a
//   time from the catalogue's parameters, independent of capture.js's table, itself checked against the check value;
//   the line that compares with zlib.crc32 then says it is skipped;
// - the chunks written into a PNG built here: their order (IHDR, the text, tIME, then the PNG's own chunks unchanged),
//   each CRC as the reference gives it, the iTXt layout (keyword, five zero bytes, UTF-8 text; W3C PNG third edition,
//   Section 11.3.3.4), the text as given with the control characters other than the line feed as spaces, an empty
//   text left out, and tIME's seven bytes in UTC (Section 11.3.5.1, Table 26);
// - a PNG with a tIME of its own gets no second one (Section 5.6, Table 7), and bytes that are not a PNG are returned
//   as they are;
// - the Creation Time in RFC 3339's date-time with the local offset, in five time zones, read back by Date.parse.
//
// Each check prints its value and the reference.
//
//     node frontend/checks/capture_png_text_check.js
"use strict";
const path = require("path");
const zlib = require("zlib");

// capture.js runs in a page; at load it only listens on the document, which this stands in for
globalThis.document = {addEventListener() {}};
require(path.join(__dirname, "..", "web", "capture.js"));
const C = globalThis.ScmCapture;

const failed = [];
function same(name, value, reference) {
    const ok = JSON.stringify(value) === JSON.stringify(reference);
    if (!ok) failed.push(name);
    console.log(`  ${ok ? "ok  " : "FAIL"} ${name}: value ${JSON.stringify(value)}, ` +
                `reference ${JSON.stringify(reference)}`);
}
const hex = n => "0x" + (n >>> 0).toString(16).padStart(8, "0");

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

// A seeded generator (a 32-bit linear congruential one, Numerical Recipes' constants 1664525 and 1013904223).
let seed = 20261228;
const byte = () => (seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) >>> 24;

console.log("the CRC");
same("CRC of the ASCII \"123456789\" (the catalogue's check value)", hex(C.crc32(Buffer.from("123456789", "ascii"))),
     "0xcbf43926");
same("  the same by the bitwise CRC-32", hex(bitwiseCrc32(Buffer.from("123456789", "ascii"))), "0xcbf43926");
if (hasZlibCrc) same("  the same by zlib.crc32", hex(zlib.crc32(Buffer.from("123456789", "ascii"))), "0xcbf43926");
else console.log(`  skip   the same by zlib.crc32: this Node (${process.version}) has none; the bitwise CRC-32 ` +
                 "is the reference below");
let reversed = 0;
for (let k = 0; k < 32; k++) if (0x04c11db7 & (1 << k)) reversed |= 1 << (31 - k);
same("the catalogue's polynomial 0x04c11db7, its bits reversed (the table's constant)", hex(reversed), "0xedb88320");
let differing = 0;
for (const n of [0, 1, 2, 3, 4, 7, 8, 13, 255, 256, 1000, 65537]) {
    for (let rep = 0; rep < 10; rep++) {
        const data = Uint8Array.from({length: n}, byte);
        if (C.crc32(data) >>> 0 !== refCrc32(data)) differing++;
    }
}
same(`120 random buffers of 0 to 65537 bytes: CRCs differing from ${refName}`, differing, 0);

// A PNG of one RGBA pixel: the signature, IHDR, IDAT and IEND, its CRCs by the reference.
const SIGNATURE = Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]);
function chunk(type, data) {
    const out = Buffer.alloc(12 + data.length);
    out.writeUInt32BE(data.length, 0);
    out.write(type, 4, "ascii");
    Buffer.from(data).copy(out, 8);
    out.writeUInt32BE(refCrc32(out.subarray(4, 8 + data.length)), 8 + data.length);
    return out;
}
const ihdr = Buffer.alloc(13);
ihdr.writeUInt32BE(1, 0);
ihdr.writeUInt32BE(1, 4);
ihdr.set([8, 6, 0, 0, 0], 8);  // bit depth 8, colour type 6 (RGBA), compression, filter, interlace
const own = [chunk("IHDR", ihdr), chunk("IDAT", zlib.deflateSync(Buffer.from([0, 10, 20, 30, 255]))),
             chunk("IEND", Buffer.alloc(0))];
const png = new Uint8Array(Buffer.concat([SIGNATURE, ...own]));

function chunksOf(bytes) {
    const b = Buffer.from(bytes), out = [];
    for (let at = 8; at + 12 <= b.length;) {
        const n = b.readUInt32BE(at), type = b.toString("ascii", at + 4, at + 8);
        out.push({type, data: b.subarray(at + 8, at + 8 + n), crc: b.readUInt32BE(at + 8 + n),
                  crcOk: b.readUInt32BE(at + 8 + n) === refCrc32(b.subarray(at + 4, at + 8 + n)),
                  bytes: b.subarray(at, at + 12 + n)});
        at += 12 + n;
    }
    return out;
}
function itxtOf(data) {
    const k = data.indexOf(0);
    return {keyword: data.toString("latin1", 0, k), zeros: [...data.subarray(k, k + 5)],
            text: data.subarray(k + 5).toString("utf8")};
}

console.log("the chunks written into a PNG");
const when = new Date(Date.UTC(2026, 11, 28, 5, 52, 13));
const fields = [["Title", "Scope and spectrum · Spectrum"], ["Creation Time", "2026-12-28T00:52:13-05:00"],
                ["Description", "1 µV   50 Ω\nSettings: a\u0007b\u0000c\u0085d"], ["Source", ""]];
const out = C.withText(png, fields, when);
const chunks = chunksOf(out);
same("the signature kept", [...out.subarray(0, 8)], [...SIGNATURE]);
same("the chunks' order", chunks.map(c => c.type), ["IHDR", "iTXt", "iTXt", "iTXt", "tIME", "IDAT", "IEND"]);
same(`every CRC as ${refName} gives it`, chunks.map(c => c.crcOk), chunks.map(() => true));
same("the PNG's own chunks unchanged, byte for byte",
     ["IHDR", "IDAT", "IEND"].map(t => Buffer.compare(chunks.find(c => c.type === t).bytes,
                                                       own.find(o => o.toString("ascii", 4, 8) === t))),
     [0, 0, 0]);
const texts = chunks.filter(c => c.type === "iTXt").map(c => itxtOf(c.data));
same("the keywords, the empty Source left out", texts.map(t => t.keyword), ["Title", "Creation Time", "Description"]);
same("five zero bytes after each keyword (separator, flag, method, empty language tag and translated keyword)",
     texts.map(t => t.zeros), texts.map(() => [0, 0, 0, 0, 0]));
same("the title in UTF-8", texts[0].text, "Scope and spectrum · Spectrum");
same("the description: its line feed kept, the control characters U+0007, U+0000 and U+0085 as spaces",
     texts[2].text, "1 µV   50 Ω\nSettings: a b c d");
same("no zero byte in any text", texts.some(t => t.text.includes("\u0000")), false);
same("tIME: 2026 (0x07ea), December 28, 05:52:13 UTC", [...chunks[4].data], [0x07, 0xea, 12, 28, 5, 52, 13]);

console.log("a PNG with a tIME of its own, and bytes that are not a PNG");
const timed = new Uint8Array(Buffer.concat([SIGNATURE, own[0], chunk("tIME", Buffer.from([7, 0xe9, 1, 2, 3, 4, 5])),
                                            own[1], own[2]]));
same("one tIME, the PNG's own", chunksOf(C.withText(timed, fields, when)).filter(c => c.type === "tIME")
     .map(c => [...c.data]), [[7, 0xe9, 1, 2, 3, 4, 5]]);
const notPng = new Uint8Array([1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24,
                               25, 26, 27, 28, 29, 30, 31, 32, 33, 34]);
same("bytes that are not a PNG returned as they are", C.withText(notPng, fields, when) === notPng, true);

console.log("the Creation Time (RFC 3339, Section 5.6)");
const RFC3339 = /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d$/;
for (const [zone, offset] of [["America/New_York", "-05:00"], ["UTC", "+00:00"], ["Asia/Kolkata", "+05:30"],
                              ["America/St_Johns", "-03:30"], ["Asia/Kathmandu", "+05:45"]]) {
    process.env.TZ = zone;
    const t = new Date(Date.UTC(2026, 11, 28, 5, 52, 13, 700)), s = C.rfc3339(t);
    same(`${zone}: ${s}, the form and the offset`, [RFC3339.test(s), s.slice(-6)], [true, offset]);
    same(`  read back by Date.parse (the seconds' fraction dropped)`, Date.parse(s), Date.UTC(2026, 11, 28, 5, 52, 13));
}

console.log(failed.length ? `${failed.length} checks failed: ${failed.join("; ")}` : "all checks passed");
process.exitCode = failed.length ? 1 : 0;
