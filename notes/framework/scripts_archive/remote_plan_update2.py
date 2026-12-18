"""framework_plan.md, Section 50 (control by programs): what changes without a password (the REST front end as open as
the pages, with the origin check and JSON-only changes against other sites' pages; the SCPI socket's guard against an
HTTP request, since browsers do not block port 5025), how heavy the SCPI layer is and that it maps onto the REST
operations one for one (Table 95 gains the REST operation of each command), where its translator can run (Table 96),
and reference RC11, the Fetch standard. No number of an equation, table or figure changes. Run from the repository's
root."""
from pathlib import Path


def patch(path, pairs):
    p = Path(path); raw = p.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for o, n in pairs:
        assert s.count(o) == 1, (s.count(o), o[:90]); s = s.replace(o, n)
    p.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", path)


patch("notes/framework/framework_plan.md", [
# ---- 50.4: the REST front end without a password ----
("""passes. A program cannot fill in a sign-in page, so with Section 79.6's password it sends the password, or a token it
was given, in the request's `Authorization` header.""",
 """passes. A program cannot fill in a sign-in page, so with Section 79.6's password it sends the password, or a token it
was given, in the request's `Authorization` header.

**Without a password the REST front end is as open as the pages.** Every device on the network can then drive the
instrument through `/api/v1/` as it can through the pages today (interfaces.md, Section 8.9), and nothing more needs
setting up. What still needs a guard is a page of another site in a browser on the network, which can send requests to
the gateway's address. Two rules stop it without a password. Section 79.6's check of the `Origin` against the `Host`
refuses such a request. And every request that changes something takes a JSON body: a browser sends another site's
request without first asking the server only when its `Content-Type` is `application/x-www-form-urlencoded`,
`multipart/form-data` or `text/plain` [RC11, §2.2.2], and for `application/json` it first sends a preflight request
[RC11, §4.4 and §4.8], which the gateway does not approve. No `GET` changes anything. The pages' WebSocket has no such
guard today (Section 79.6), so these rules cost the REST front end nothing the pages already give away."""),
# ---- 50.5: the socket's guard, and how heavy the SCPI layer is ----
("""listens on the computer itself only or asks for the password before its first command, which SCPI-99 does not define
(Table 96).""",
 """listens on the computer itself only or asks for the password before its first command, which SCPI-99 does not define
(Table 96).

**The socket needs one guard even without a password.** A browser blocks requests to a fixed list of ports [RC11,
§2.9]; 111, VXI-11's port mapper, is on it, but 5025, 4880 and the gateway's 8765 are not. A page of any site can
therefore send an HTTP request to the SCPI socket, and a socket that read each line as a command would read the
request's line and headers as errors and the lines of its body as commands, so that the page could set the instrument
without ever reading an answer. The guard is to close a connection whose first line begins as an HTTP request does
(a method such as `GET` or `POST`, a space and a path, or a line ending in `HTTP/1.1`), which no SCPI client sends.

**The socket layer is light; the SCPI language is the work.** CivetWeb, the gateway's server, listens for HTTP and
WebSockets only (`mg_start2` in `gateway/third_party/civetweb/civetweb.h`; it opens raw connections only as a client,
`mg_connect_client`), and the gateway has no socket code of its own, so the raw socket is a listener of its own: a
thread that accepts connections on port 5025 and, for each, reads up to a newline and writes the answer, with Winsock
on Windows and POSIX sockets on Linux. The language over it is the larger part: SCPI's short and long forms in any
case, optional nodes, numeric suffixes, several commands on one line joined by `;` with the path rules of a leading
`:`, parameters with units and multipliers (`1 kHz`, `-20`), `MIN`, `MAX` and `DEF`, numbers formatted as SCPI
answers them, the error queue with SCPI's numbered errors, and IEEE 488.2's status registers (`*ESR?`, `*ESE`,
`*STB?`, `*SRE`) and their order of `*OPC`, `*OPC?` and `*WAI` within a connection. `scpi-parser` brings the parsing,
the common commands and the error queue [RC9]; what is left is the mapping.

**The mapping onto the REST operations is one for one.** Each command of Table 95 is one operation of Table 94 with
its arguments converted and its answer formatted, so the SCPI layer is a table of rows, each a command's pattern, the
remote layer's operation the REST resource calls, and how the answer is written; `*OPC?` is the REST request's
`wait=true`, an array is the trace a REST `GET` returns as 32-bit floats, and the error queue holds the refusals a REST
request returns. What has no REST counterpart is SCPI's own: several commands on one line answered in one line, the
status registers, and `*WAI`. The translator can run in two places (Table 96). In the gateway, the rows call the
remote layer's functions directly, with no HTTP between them, and the socket's port is one more option of the one
program. Outside it, a small program of its own, a bridge, reads SCPI from the socket and makes the REST calls, with
one REST session per SCPI connection; it needs nothing from the gateway but the REST front end and can be written in
any language, at the cost of a second program to start, a hop through HTTP for each command, and a port the gateway's
options do not set."""),
# ---- Table 95: the REST operation of each command ----
("""| Command | What it does |
|---|---|
| `SOURce:TONE<n>:FREQuency <Hz>`, `:LEVel <dBFS>`, `:STATe ON\\|OFF`, `:CHANnel <mask>` | A tone, as the Generator page sets it |
| `SENSe:SPECtrum:POINts <N>`, `:WINDow <name>`, `:AVERage:COUNt <n>` | The spectrum's FFT length, window and averaging |
| `INITiate`, `FETCh:SPECtrum?`, `READ:SPECtrum?` | Wait for a fresh spectrum (Eq. 178); the newest; both |
| `MEASure:THD?`, `MEASure:THDN?`, `MEASure:SINAD?`, `MEASure:LEVel?` | One measurement of the main page, on a fresh spectrum |
| `SENSe:FRA:STARt <Hz>`, `:STOP <Hz>`, `:POINts <n>`, `INITiate:FRA`, `FETCh:FRA?` | An FRA run and its response |
| `MMEMory:STORe:STATe <n>,"<name>"`, `MMEMory:LOAD:STATe <n>,"<name>"` | A preset saved and loaded by name, the state number $n$ that of `*SAV` and `*RCL` [RC4, §14.9.3]; a load's skipped items go to the error queue |
| `FORMat:DATA REAL,32` | Arrays as blocks of 32-bit floats [RC4] |
| `SYSTem:ERRor?`, `SYSTem:LOCK ON\\|OFF` | The error queue; the lock of Section 50.3 |""",
 """| Command | What it does | The REST operation it maps to (Table 94) |
|---|---|---|
| `*IDN?`, `*OPC?`, `*RST` | The program and its version; completion; the settings of start-up | `GET /api/v1/identity`; `wait=true` on the request before; a reset of every part to `state_defaults.inc`, which nothing does while the gateway runs today, so a resource of its own |
| `SOURce:TONE<n>:FREQuency <Hz>`, `:LEVel <dBFS>`, `:STATe ON\\|OFF`, `:CHANnel <mask>` | A tone, as the Generator page sets it | `PUT /api/v1/generator/tones/{n}` |
| `SENSe:SPECtrum:POINts <N>`, `:WINDow <name>`, `:AVERage:COUNt <n>` | The spectrum's FFT length, window and averaging | `PUT /api/v1/spectrum/settings` |
| `INITiate`, `FETCh:SPECtrum?`, `READ:SPECtrum?` | Wait for a fresh spectrum (Eq. 178); the newest; both | The settings' `action` `restart`, then `GET /api/v1/traces/spectrum?after=INDEX`; `GET /api/v1/traces/spectrum` |
| `MEASure:THD?`, `MEASure:THDN?`, `MEASure:SINAD?`, `MEASure:LEVel?` | One measurement of the main page, on a fresh spectrum | `GET /api/v1/measurements` after a fresh spectrum |
| `SENSe:FRA:STARt <Hz>`, `:STOP <Hz>`, `:POINts <n>`, `INITiate:FRA`, `FETCh:FRA?` | An FRA run and its response | `POST /api/v1/fra/runs`; `GET /api/v1/fra/runs` |
| `MMEMory:STORe:STATe <n>,"<name>"`, `MMEMory:LOAD:STATe <n>,"<name>"` | A preset saved and loaded by name, the state number $n$ that of `*SAV` and `*RCL` [RC4, §14.9.3]; a load's skipped items go to the error queue | `POST /api/v1/presets/{name}`, to save or to load |
| `FORMat:DATA REAL,32` | Arrays as blocks of 32-bit floats [RC4] | A trace's `GET` as 32-bit floats |
| `SYSTem:ERRor?`, `SYSTem:LOCK ON\\|OFF` | The error queue; the lock of Section 50.3 | The refusals of the session's requests; `POST /api/v1/sessions` with the lock |"""),
# ---- 50.7: the translator's place ----
("""2. **The SCPI front end on port 5025**, on the same layer: a TCP listener, a parser and the command tree's mapping onto
   page messages, for users of VISA, LabVIEW and MATLAB's instrument tools.""",
 """2. **The SCPI front end on port 5025**, on the same layer: a TCP listener, a parser and the command tree's mapping onto
   the REST operations, for users of VISA, LabVIEW and MATLAB's instrument tools; in the gateway or as a bridge of its
   own (Section 50.5)."""),
# ---- Table 96: two rows ----
("""| The SCPI socket under a password | On this computer only; the password asked before the first command; HiSLIP's encryption, later | The first is safe and keeps VISA's form; the second works over the network but is no part of SCPI-99; the third is the standard's own way |""",
 """| The SCPI socket under a password | On this computer only; the password asked before the first command; HiSLIP's encryption, later | The first is safe and keeps VISA's form; the second works over the network but is no part of SCPI-99; the third is the standard's own way |
| Where the SCPI translator runs | In the gateway, on the remote layer; a bridge program of its own, on the REST front end | The first is one program and one set of options, with no HTTP between the socket and the layer; the second needs nothing of the gateway but REST and can be written in any language, at a second program to start and an HTTP hop per command |
| The guards against other sites' pages | The `Origin` check and JSON-only changes for REST, the refusal of an HTTP request line on the SCPI socket, always on; the same, switched by an option | Always on costs a program nothing, since a program sends no `Origin`, posts JSON and speaks SCPI; an option exists only for a client that cannot |"""),
# ---- reference RC11 ----
("""- [RC10] PyVISA documentation, "VISA resource names" (`TCPIP::host::port::SOCKET`) and "Reading and writing values"
  (binary blocks in the IEEE convention by default). https://pyvisa.readthedocs.io/en/latest/introduction/names.html,
  https://pyvisa.readthedocs.io/en/latest/introduction/rvalues.html""",
 """- [RC10] PyVISA documentation, "VISA resource names" (`TCPIP::host::port::SOCKET`) and "Reading and writing values"
  (binary blocks in the IEEE convention by default). https://pyvisa.readthedocs.io/en/latest/introduction/names.html,
  https://pyvisa.readthedocs.io/en/latest/introduction/rvalues.html
- [RC11] WHATWG, Fetch Standard, Living Standard, last updated 17 December 2026: §2.2.2 "Headers" (a `Content-Type` is a
  CORS-safelisted request-header only as `application/x-www-form-urlencoded`, `multipart/form-data` or `text/plain`);
  §2.9 "Port blocking" (the bad ports, which include 111 and not 4880, 5025 or 8765); §4.4 "HTTP fetch", step 4.1,
  and §4.8 "CORS-preflight fetch" (a request with a header that is not safelisted is preceded by a preflight).
  https://fetch.spec.whatwg.org/ (read 18 December 2026)"""),
])
