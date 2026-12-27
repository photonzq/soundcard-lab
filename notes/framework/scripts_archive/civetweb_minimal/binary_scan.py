"""Looks into built programs for what CivetWeb's NO_FILES and NO_FILESYSTEMS should have taken out (framework_plan.md,
Section 168), and for what must stay, and prints each program's size.

MD5 is found by constants that only MD5 has: the first three of its 64 additive constants T[1..3] = 0xd76aa478,
0xe8c7b756, 0x242070db (RFC 1321, Section 3.4, the table T[i] = floor(2^32 * abs(sin(i))); md5.inl's T1, T2, T3), as
the little-endian 32-bit words a compiled program holds them in (an immediate operand or a table). MD5's initial
values 0x67452301, 0xefcdab89, ... are not used, since SHA-1 starts from the same words (FIPS 180-4, Section 5.3.1).
SHA-1, which the WebSocket handshake needs (RFC 6455, Section 4.2.2), is found by its round constants
K = 0x5a827999, 0x6ed9eba1 (FIPS 180-4, Section 4.2.1). Strings: ".htpasswd" (the per-folder password file that
CivetWeb's open_auth_file looks for), "Range requests in gzipped files" (CivetWeb's handle_static_file_request) and
"Sec-WebSocket-Accept" (the handshake, which stays).
Arguments: the programs' paths.
"""
import os
import struct
import sys

WORDS = {
    "MD5 T[1] 0xd76aa478": 0xD76AA478,
    "MD5 T[2] 0xe8c7b756": 0xE8C7B756,
    "MD5 T[3] 0x242070db": 0x242070DB,
    "SHA-1 K 0x5a827999": 0x5A827999,
    "SHA-1 K 0x6ed9eba1": 0x6ED9EBA1,
}
STRINGS = [b".htpasswd", b"Range requests in gzipped files", b"Sec-WebSocket-Accept"]

for path in sys.argv[1:]:
    data = open(path, "rb").read()
    print(f"{path}: {os.path.getsize(path)} bytes")
    for name, word in WORDS.items():
        print(f"  {name}: {data.count(struct.pack('<I', word))}")
    for s in STRINGS:
        print(f"  \"{s.decode()}\": {data.count(s)}")
