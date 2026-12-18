"""framework_plan.md, Section 50.6: what HiSLIP costs to build (its messages, its modes, the libraries there are, TLS for
its encryption) and what it gives a large transfer against the raw socket (nothing in speed at these data rates; a
message's end, a clear and pipelined queries), with continuous streams left to the WebSocket and the recorder; Section
50.7's third step; references RC5 extended, RC12 and RC13. No number of an equation, table or figure changes. Run from
the repository's root."""
from pathlib import Path


def patch(path, pairs):
    p = Path(path); raw = p.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for o, n in pairs:
        assert s.count(o) == 1, (s.count(o), o[:90]); s = s.replace(o, n)
    p.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", path)


patch("notes/framework/framework_plan.md", [
("""same remote layer as the raw socket, so it is for later, when a user of VISA needs service requests, locks or an
encrypted connection.""",
 """same remote layer as the raw socket, so it is for later, when a user of VISA needs service requests, locks or an
encrypted connection.

**What HiSLIP costs to build.** Every HiSLIP message has a 16-byte header, the bytes `HS`, a type, a control code, a
32-bit parameter and a 64-bit payload length [RC5, §2.3, p. 8], and a connection is two TCP connections tied together
by a session number. Version 1.0 has 26 message types; version 2.0 adds two general ones and eleven for its Secure
Connections capability, TLS and SASL authentication [RC5, p. 15]. A server may offer only one of the two
modes [RC5, §3, p. 20], and overlapped mode needs nothing beyond buffering and a message counter [RC5, §3.2, p. 23],
so a server of overlapped mode alone, without encryption, is the initialisation of the two connections, `Data` and
`DataEND` both ways, the size negotiation, device clear, the status query, locks, remote and local, trigger and the
error messages: a protocol state machine over the same remote layer, several times the socket's listener but no more
than the SCPI parser. Encryption is the large part: the gateway's CivetWeb is built without TLS (`NO_SSL` in
`gateway/CMakeLists.txt`'s build of it), so HiSLIP 2.0's encryption would bring a TLS library and its certificates
into the program. No finished server can be taken: lxi-tools' `libhislip` (C, BSD-3) offers a client and a server API
for HiSLIP 1.1 but calls itself "WORK IN PROGRESS (PRE-ALPHA)" with its API "To be done" [RC12], and `lxi-rs` (Rust,
GPL-3.0, its core crates MIT and Apache 2.0) names HiSLIP 2.0 as its standard and has example services but states no
maturity [RC13].

**What HiSLIP gives a large transfer: no speed over the raw socket at these rates.** Its "high speed" is against VXI-11,
which carries each transfer as a remote procedure call; against the raw socket it carries the same bytes over the same
TCP. A transfer is cut into `Data` messages of at most the size the two sides agree, as a 64-bit number
[RC5, §6.10, p. 49], each with its 16-byte header, so that for messages of 1 MiB the headers add
$16 / 1\\,048\\,576 = 1.5 \\times 10^{-5}$ of the data; the raw socket's block adds its `#6` and six digits once. Neither
limits the program's data, whose heaviest stream, 8 channels of 32-bit floats at 192 kHz, is

$$4 \\times 8 \\times 192\\,000\\ \\mathrm{B/s} = 6.144\\ \\mathrm{MB/s},$$

4.9 % of a gigabit link's 125 MB/s, and a stereo stream at 48 kHz 0.384 MB/s, 0.3 %. What HiSLIP does add for large
transfers is control: the end of a message marked by `DataEND`, so that binary data need no length in front; a
device clear on the second connection that stops a transfer in progress; and overlapped queries, sent before the
answers to the earlier ones are read, which a raw socket also allows. A continuous stream of samples fits neither,
since SCPI asks and answers: the gateway's WebSocket already sends the traces as binary frames, a recording reaches a
program as files over REST (`/api/files`, `/api/download/...`), and a live stream of samples to a program would be a
resource of its own on the remote layer, not an SCPI query."""),
("""3. **HiSLIP and discovery**, when a user needs service requests or locks over VISA.""",
 """3. **HiSLIP and discovery**, when a user needs service requests, locks or encryption over VISA; not for speed, which
   the raw socket matches (Section 50.6)."""),
("""  vendor identifications assigned free of charge; encryption optional or mandatory through the Secure Connections
  capability).""",
 """  vendor identifications assigned free of charge; encryption optional or mandatory through the Secure Connections
  capability); §2.3, p. 8 (the 16-byte header); p. 15 (the message types by version and capability); §3,
  p. 20 (a server offers either mode or both); §3.2, p. 23 (overlapped mode's requirements); §6.10, p. 49 (the maximum
  message size, a 64-bit number agreed for the synchronous connection)."""),
("""  and §4.8 "CORS-preflight fetch" (a request with a header that is not safelisted is preceded by a preflight).
  https://fetch.spec.whatwg.org/ (read 18 December 2026)""",
 """  and §4.8 "CORS-preflight fetch" (a request with a header that is not safelisted is preceded by a preflight).
  https://fetch.spec.whatwg.org/ (read 18 December 2026)
- [RC12] lxi-tools, libhislip, README ("A client/server HiSLIP library", HiSLIP v1.1, BSD-3, "STATUS: WORK IN PROGRESS
  (PRE-ALPHA)", API "To be done"). https://github.com/lxi-tools/libhislip (read 18 December 2026)
- [RC13] Atmelfan, lxi-rs, README (Rust; GPL-3.0, core crates MIT and Apache 2.0; HiSLIP v2.0 among its standards;
  example services per protocol). https://github.com/atmelfan/lxi-rs (read 18 December 2026)"""),
])
