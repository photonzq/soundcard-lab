## 50. Control by programs, as an instrument is controlled (planned)

A bench instrument is driven by programs as often as by hand: a production test steps through settings and reads
results, a long characterisation runs overnight, and a laboratory's Python, MATLAB or LabVIEW code expects either SCPI
commands over a network socket or, in the newer audio analysers, an HTTP interface such as the QA40x's or REW's. This
section reads the gateway's code for what such control would build on, weighs the ways to offer it, and recommends one;
nothing of it is built.

### 50.1 The gateway is already the instrument's firmware

Everything a page can do passes through one function. The gateway keeps one lock for all its work (`gateway/src/gw.h`);
a page's message, a JSON object whose `type` names it, is handed to `handle` in `gw_core.cpp`, which offers it to the
fifteen parts in turn (the main page, the preview, the generator, the lock-in, the meters, the filters, the input's
controls, the generator filters, the FRA, the sweeps, the impedance, the calibration, the histogram, the files and the
recorder) until one takes it. A part that needs the engine calls `gw_cmd`, which releases the lock while the engine
answers. The parts' results reach the pages as the state message, sent once a second and at once after a change, and as
binary messages with the traces. Each reply a part stores is tagged with the page connection that asked (`reply.h`),
and an HTTP route already has a tag of its own, `kGwRouteOrigin`, so that a request without a page has a place for its
answer.

Three findings decide the design. First, the measurements live in the gateway, not in the engine: the FRA's analysis,
the filters' design, the calibration, the recorder's management and every page's settings are the parts' code, so a
program that drives the engine's command ring directly would bypass all of them. Second, some of the gateway's work runs
only while a page asks for it: the readout and the histogram are built only while a page shows them, the meters'
window only while a page shows the meters, and the output preview only while a page shows it (`gw_core.cpp`,
`meters.cpp`, `preview.cpp`), so a program must be able to ask for views as a page does. Third, every engine result
carries the span of input it was computed from, `first_index` and `end_index` (`main_page.cpp`), so "a result measured
after my last setting" can be stated exactly. Table 92 lists the ways in that exist today.

*Table 92. The ways into the program that exist today.*

| Way in | What it carries | Who uses it |
|---|---|---|
| The WebSocket `/ws` | Page messages in; the state message, replies and binary traces out (interfaces.md, Section 8) | The pages, and the live checks, which drive the gateway as a page does |
| HTTP routes | `/api/files`, `/api/download/...`, `/api/wav/...`, `/api/h5/...`, `/api/zip/...`, `/api/trace/KEY.csv`, `/api/snapshot`, `/impedance/result.csv`, `/fra/impulse/...` | The Files page and downloads |
| The engine's command ring and results, in shared memory | Command codes and raw results | The gateway, and the check library `scm_client` |

The gateway listens on the network by default and asks no password (interfaces.md, Section 8.9), so whatever a program
can do over the network, a page on the same network can already do.

### 50.2 One remote layer, under a REST and an SCPI front end

The recommended design (Figure 130) adds one layer to the gateway, the remote layer, and puts two front ends on it: a
REST interface on the HTTP server the gateway already runs, and an SCPI interface on a TCP socket. A program's session
is a page to the gateway, so its commands go through the same handlers, with the same refusals and replies, and the
pages show what the program set. Four other designs were weighed. Publishing the pages' own WebSocket protocol as the
interface (Figure 131) needs no code, since the live checks already work this way, but it ties programs to messages
made for the pages, which change with them, and gives a program results only as they are pushed, not when it asks.
Driving the engine's command ring (Figure 132) is rejected, because the measurements live in the gateway. HiSLIP with
network discovery (Figure 133) is for later, on the same layer, for users of VISA who need its service requests and
locks. VXI-11 (Figure 134) is rejected: its remote procedure calls go through a port mapper, a system service the
program does not own (Section 50.6).

![Figure 130](figures/framework_remote_layer.png)

*Figure 130. The chosen design: a REST client and an SCPI client reach the gateway through its HTTP routes and a TCP
listener; the remote layer makes each session a page, waits for completion and for fresh results, and hands the
commands to the same handlers as the pages'; the pages see the same state, and that a program rules.*

![Figure 131](figures/framework_remote_pages.png)

*Figure 131. The pages' WebSocket protocol published as it is. Limited: it works today, as the live checks show, but it
is tied to the pages, and a program reads completion from the state it is sent.*

![Figure 132](figures/framework_remote_engine.png)

*Figure 132. A program on the engine's command ring. Rejected: the analysis, the settings and the pages' view of them
are in the gateway.*

![Figure 133](figures/framework_remote_hislip.png)

*Figure 133. HiSLIP and network discovery on the same remote layer. For later: for users of VISA who need device
clear, service requests and locks.*

![Figure 134](figures/framework_remote_vxi11.png)

*Figure 134. VXI-11. Rejected: remote procedure calls through a system port mapper.*

### 50.3 The remote layer turns commands into page messages and waits for their results

**A session is a page.** Each REST client or SCPI connection gets a number from the same counter as the page
connections. It asks for views as a page does, so that the parts that work only for a shown view work for it; its
replies are tagged with its number (`reply.h`), so it reads its own answers and no page shows them; and it has no
WebSocket queue, since a program asks for results rather than being sent them.

**A command is a page message.** The remote layer builds the same message a page would send and hands it to `handle`.
Nothing in the parts changes for that, and a refusal reads the same to a program as to a page.

**Completion is what instruments call operation complete.** A command is complete when every engine command it caused
has been answered, and, for the parts that run something (an FRA run, a sweep, an impedance sweep, a recording, a
calibration step), when that run has reached an end state (`complete`, `cancelled` or `failed` for the FRA, interfaces.md
Section 8, `fra_status`). The remote layer needs from each such part one question, whether a run of this session is still going; the
REST front end answers a request when it is complete if asked to wait, and the SCPI front end answers `*OPC?` then.

**A fresh result is one measured after the command.** After a setting changes at time $t_c$, the first spectrum that
contains only signal from after the change ends no earlier than

$$t_\mathrm{fresh} = t_c + d + \frac{N}{f_s}, \tag{172}$$

with $d$ the delay from the output to the input of the setup (the offset the state record carries, interfaces.md,
Section 15.2), $N$ the spectrum's FFT length and $f_s$ the rate. For $N = 65\,536$ at $f_s = 48$ kHz the frame alone
lasts $65\,536 / 48\,000 = 1.365$ s, before the delay is added. Since each engine result carries `first_index` and
`end_index`, the remote layer can wait for the first result whose `first_index` lies after the engine index at which
the setting took effect, rather than for a time; this is what SCPI's `INITiate` and `FETCh?` mean, and `READ?` is the
two together.

**Data goes as numbers and as arrays of 32-bit floats.** A single value is a JSON number or an SCPI number. An array (a
trace, a spectrum, a response) goes as raw little-endian 32-bit floats, over REST as `application/octet-stream` or, in
JSON, as base64 text, as REW sends 32-bit floats and the QA40x sends doubles [RC1], [RC2]; over SCPI as a definite-length
block of IEEE 754 numbers of 32 bits, SCPI's `FORMat:DATA REAL,32` [RC4]. Such a block begins with `#`, one digit $n$,
then $n$ digits that give the byte count, then the bytes (the IEEE 488.2 convention that PyVISA reads by default [RC10];
the IEEE 488.2 text itself was not read here). A spectrum of $N/2 + 1$ points of 4 bytes, for $N = 65\,536$, is

$$B = 4\left(\frac{N}{2} + 1\right) = 4 \times 32\,769 = 131\,076\ \mathrm{bytes}, \tag{173}$$

six digits, so its block begins `#6131076` and adds 8 bytes to the data.

**A program can take the instrument.** An instrument under remote control shows it and can lock its front panel. Here
every page's header would show that a program holds the instrument, and from where, and a session may take an
exclusive lock that makes the pages read-only until it ends (HiSLIP's exclusive lock maps onto the same lock,
Section 50.6). Whether a lock is offered, and whether pages may break it, are choices (Section 50.8).

### 50.4 The REST front end follows REW's design more than the QA40x's

Two audio analysers offer an HTTP interface. The QA40x application serves its REST interface at port 9402 on the
computer it runs on; its commands carry their values in the path, such as `PUT /Settings/AudioGen/Gen1/On/1000/-10`,
a `POST /Acquisition` starts a capture and, in the timing log the page shows,
answers when the capture is done, and data come back as base64 text of doubles; its documentation names no OpenAPI
description and no SCPI interface [RC1]. REW serves its interface at port 4735, "accessible over http at localhost",
and it "cannot be accessed outside the machine REW is running on"; it describes itself to Swagger UI, with the
description at `/doc.json` and `/doc.yaml`, takes JSON bodies on resources such as `/measurements/:id/frequency-response`,
has a blocking mode in which "the API will not respond until the requested action is completed", offers subscriptions
and a result address for asynchronous results, and sends arrays as base64 of 32-bit floats; automated sweep
measurements need its Pro licence [RC2].

The REST front end here takes REW's shape: resources with JSON bodies under `/api/v1/` on the gateway's own port (the
`/api/files` routes stay as they are), a description in OpenAPI at `/api/v1/openapi.json`, a choice per request to wait
for completion, and subscriptions through the WebSocket the pages already use. Table 93 drafts the resources.

*Table 93. A draft of the REST front end's resources.*

| Resource | Methods | What it does |
|---|---|---|
| `/api/v1/identity` | GET | The program, its version, the engine and its devices |
| `/api/v1/sessions` | POST, DELETE | Opens a session (its number, the views it asks for) and closes it; takes or releases the lock |
| `/api/v1/state` | GET | The state message, as the pages get it |
| `/api/v1/generator/tones/{n}`, `/api/v1/generator/sources/{n}` | GET, PUT | A tone's or a source's settings, as the Generator page sets them |
| `/api/v1/spectrum/settings`, `/api/v1/scope/settings` | GET, PUT | The FFT length, window and averaging; the scope's span and trigger |
| `/api/v1/traces/{view}` | GET | The newest trace of a view, or with `after=INDEX` the first whose `first_index` is later; JSON or 32-bit floats |
| `/api/v1/measurements` | GET | The measurements of the main page (levels, THD, THD+N, SINAD, intermodulation) on the newest spectrum |
| `/api/v1/fra/runs` | POST, GET | Starts an FRA run with its settings (`wait=true` answers when it ends); its status and result |
| `/api/v1/recordings` | POST, GET, DELETE | Starts, lists and stops recordings; the files stay at `/api/files` and `/api/download/...` |

### 50.5 The SCPI front end speaks on a raw socket

The SCPI front end listens on TCP port 5025, the port the LXI Consortium lists for "scpi-raw" [RC6]; a VISA library
opens it as `TCPIP::host::5025::SOCKET` [RC10], and any language can open it as a plain socket. Each command ends with a
newline. An SCPI instrument must implement the thirteen common commands of IEEE 488.2 that SCPI-99 lists as mandated:
`*CLS`, `*ESE`, `*ESE?`, `*ESR?`, `*IDN?`, `*OPC`, `*OPC?`, `*RST`, `*SRE`, `*SRE?`, `*STB?`, `*TST?` and `*WAI`
[RC3]. Here `*IDN?` names the program and its version, `*RST` returns the settings to their defaults, `*OPC?` waits for
the remote layer's completion, and `SYSTem:ERRor?` reads a queue of the refusals. The commands themselves would follow
SCPI's tree; Table 94 drafts its first branches.

*Table 94. A draft of the SCPI command tree's first branches.*

| Command | What it does |
|---|---|
| `SOURce:TONE<n>:FREQuency <Hz>`, `:LEVel <dBFS>`, `:STATe ON\|OFF`, `:CHANnel <mask>` | A tone, as the Generator page sets it |
| `SENSe:SPECtrum:POINts <N>`, `:WINDow <name>`, `:AVERage:COUNt <n>` | The spectrum's FFT length, window and averaging |
| `INITiate`, `FETCh:SPECtrum?`, `READ:SPECtrum?` | Wait for a fresh spectrum (Eq. 172); the newest; both |
| `MEASure:THD?`, `MEASure:THDN?`, `MEASure:SINAD?`, `MEASure:LEVel?` | One measurement of the main page, on a fresh spectrum |
| `SENSe:FRA:STARt <Hz>`, `:STOP <Hz>`, `:POINts <n>`, `INITiate:FRA`, `FETCh:FRA?` | An FRA run and its response |
| `FORMat:DATA REAL,32` | Arrays as blocks of 32-bit floats [RC4] |
| `SYSTem:ERRor?`, `SYSTem:LOCK ON\|OFF` | The error queue; the lock of Section 50.3 |

A parser can be taken or written. The C library `scpi-parser` parses SCPI on the instrument's side, is published under
the BSD 2-Clause licence, aims at SCPI-99 "as much as possible", handles short and long forms, compound commands,
numeric suffixes and arbitrary blocks, and calls its own examples "not production ready" [RC9]; a parser of the subset
in Table 94 is also small. Over a raw socket there is no second channel: device clear, service requests and locks have
no out-of-band path, which is what HiSLIP's second connection carries (Section 50.6).

### 50.6 HiSLIP and discovery can follow; VXI-11 and LXI certification are not pursued

HiSLIP (IVI-6.1, revision 2.0 of 23 April 2020) uses port 4880 by default [RC5, §2.2, p. 8]. A HiSLIP connection is
two TCP connections, a synchronous one for commands and an asynchronous one for device clear and service requests,
with overlapped and synchronized modes and shared and exclusive locks [RC8]; VISA names a HiSLIP device with a name that
begins with "hislip", by default `hislip0`, and the two-character vendor identification it carries is assigned free of
charge by the IVI Foundation [RC5, p. 33]. It would sit on the same remote layer as the raw socket, so it is for later,
when a user of VISA needs service requests or locks. Discovery by multicast DNS (port 5353, which the LXI Consortium
lists for service discovery [RC6]) would let VISA find the program on the network; the service names to announce were
not confirmed in this reading.

VXI-11 "builds upon Sun-RPC and port-mapper" and uses port 111 [RC6], where the port mapper is a system service of the
computer rather than the program's, so it is not pursued. LXI itself is a certification: conformance starts with
membership of the LXI Consortium, whose yearly dues are 2500, 5000 or 7500 US dollars by membership class (500 for a
university), and testing at a PlugFest or a test house; "all LXI devices include an IVI driver", and the letters "LXI" may not be used on an
instrument that has not passed [RC7]. The Consortium's pages do not say whether a program on a PC can be an LXI device.
The program can speak the protocols VISA uses, a raw socket and later HiSLIP, without the name.

### 50.7 The recommended order

1. **The remote layer and the REST front end.** It serves every language with an HTTP client, needs no new server,
   since the gateway already runs one, and makes the remote layer's sessions, completion and fresh results concrete.
2. **The SCPI front end on port 5025**, on the same layer: a TCP listener, a parser and the command tree's mapping onto
   page messages, for users of VISA, LabVIEW and MATLAB's instrument tools.
3. **HiSLIP and discovery**, when a user needs service requests or locks over VISA.

The parts change in one way only: each part that runs something answers whether a run of a given session is still
going. The pages gain the header's note that a program holds the instrument.

### 50.8 Choices to make when it is built

*Table 95. The open choices of remote control.*

| Choice | Cases | What follows from them |
|---|---|---|
| Who may control | As the pages (the network, no password, Section 8.9); the program interfaces on this computer only; a token for programs | The first adds nothing a page cannot already do; the second matches REW; the third lets programs on the network in and keeps strangers out |
| The lock | None; a session may lock the pages; the pages may break a lock | Without one, a page and a program can change the same setting; with one, a test run is safe from a hand at the pages |
| Arrays over REST | 32-bit floats as `application/octet-stream`; base64 in JSON, as REW; both, chosen per request | Raw is the smallest and fastest; base64 fits clients that read JSON only |
| The REST shape | Resources with JSON bodies, as REW; values in the path, as the QA40x | JSON bodies version and describe well in OpenAPI; path values are quick to type in a browser |
| The SCPI parser | `scpi-parser`, vendored; one written for the subset needed | The library covers SCPI's syntax; an own parser covers exactly the command tree, with no outside code |
| Ports | 5025 and 4880, the conventions; others set by option | The conventions are what VISA tools expect |
| Versions | `/api/v1/` frozen once published, changes as `/api/v2/`; SCPI commands only added | Programs written once keep working |

