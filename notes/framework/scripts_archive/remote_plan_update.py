"""framework_plan.md, Section 50 (control by programs), brought to the code as it stands: sixteen parts and the core's
page messages without a page (gw_handle, used by the impedance service and the preset loader); the server's pages tied
to a WebSocket, so that a session needs a page without a connection; the HTTP routes of today (Table 93); Section 79's
web server in front and 79.6's origin check and password; the spectrum's averages in Eq. 178, extended in place; waits
ended by a lost stream (Section 61); presets through REST and SCPI's MMEMory commands (Tables 94 to 96); references
RC4 and RC5 extended. No number of an equation, table or figure changes. Run from the repository's root."""
from pathlib import Path


def patch(path, pairs):
    p = Path(path); raw = p.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for o, n in pairs:
        assert s.count(o) == 1, (s.count(o), o[:90]); s = s.replace(o, n)
    p.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", path)


patch("notes/framework/framework_plan.md", [
# ---- 50.1: sixteen parts, and page messages without a page already run through the core ----
("""fifteen parts in turn (the main page, the preview, the generator, the lock-in, the meters, the filters, the input's
controls, the generator filters, the FRA, the sweeps, the impedance, the calibration, the histogram, the files and the
recorder) until one takes it. A part that needs the engine calls `gw_cmd`, which releases the lock while the engine
answers.""",
 """sixteen parts in turn (the main page, the preview, the generator, the lock-in, the meters, the filters, the input's
controls, the generator filters, the FRA, the sweeps, the impedance, the calibration, the histogram, the files, the
recorder and the presets) until one takes it. A part that needs the engine calls `gw_cmd`, which releases the lock while
the engine answers. The core already runs page messages that no page sent: `gw_handle` (`gw.h`) hands one to `handle`
as a page's would be, and two parts use it, the impedance service, which sets the tone and the lock-in through the core
as from no page (`gw_message` in `impedance.cpp`), and the preset loader, which sends each section of a preset as the
asking page's request (`send` in `preset.cpp`; Sections 86.2 and 86.17)."""),
# ---- Table 93: the ways in of today ----
("""| HTTP routes | `/api/files`, `/api/download/...`, `/api/wav/...`, `/api/h5/...`, `/api/zip/...`, `/api/trace/KEY.csv`, `/api/snapshot`, `/impedance/result.csv`, `/fra/impulse/...` | The Files page and downloads |""",
 """| HTTP routes that read | `/api/files`, `/api/download/...`, `/api/wav/...`, `/api/h5/...`, `/api/zip/...`, `/api/trace/KEY.csv`, `/api/data/files`, `/api/data/file/...`, `/api/presets`, `/api/preset/current.json`, `/api/preset/file/...`, `/api/generator/files`, `/impedance/result.csv`, `/impedance/result.zma`, `/impedance/ts.csv`, `/impedance/spot.csv`, `/fra/impulse/...` | The Files page, the gear's presets, the Generator page and downloads |
| HTTP routes that change something | `/api/snapshot`, `/api/data/upload`, `/api/generator/table`, `/api/generator/stream_upload`, `POST /stop` (every output off), `POST /shutdown` | The pages' buttons and uploads |"""),
# ---- 50.1's last paragraph: Section 79 and its password ----
("""The gateway listens on the network by default and asks no password (interfaces.md, Section 8.9), so whatever a program
can do over the network, a page on the same network can already do.""",
 """The gateway listens on the network by default and asks no password (interfaces.md, Section 8.9), so whatever a program
can do over the network, a page on the same network can already do. Section 79 weighs a web server in front of the
gateway for encryption and a password, and Section 79.6 designs a password without encryption and a check of the
WebSocket's `Origin` against its `Host`; neither is built. That check lets programs through by design, since a program
sends no `Origin`, and leaves the password to keep them out (Section 79.6); a remote front end on the gateway's own
port shares both with the pages, and one on a port of its own shares neither (Sections 50.4 and 50.5)."""),
# ---- 50.3: a session needs a page without a connection ----
("""**A session is a page.** Each REST client or SCPI connection gets a number from the same counter as the page
connections. It asks for views as a page does, so that the parts that work only for a shown view work for it; its
replies are tagged with its number (`reply.h`), so it reads its own answers and no page shows them; and it has no
WebSocket queue, since a program asks for results rather than being sent them.""",
 """**A session is a page without a connection.** Each REST client or SCPI connection gets a number from the same
counter as the page connections. It asks for views as a page does, so that the parts that work only for a shown view
work for it; its replies are tagged with its number (`reply.h`), so it reads its own answers and no page shows them; and
it has no WebSocket queue, since a program asks for results rather than being sent them. The server cannot hold such a
page today. Its `Page` is a WebSocket connection, with the connection, a writer thread and the send queue
(`gateway/src/server.cpp`), `handle` drops a `views` message from a page that is not open (`page_open`), and every
HTTP route's reply carries the one tag `kGwRouteOrigin`, so that two programs would read each other's answers. The
remote layer therefore adds a second kind of page to the server's list: a number from `g_next_page`, its views, no
connection and no writer, and, in place of the queue, the newest frame of each view it shows, kept for the session to
fetch."""),
# ---- 50.3: commands as page messages, as the loader does ----
("""**A command is a page message.** The remote layer builds the same message a page would send and hands it to `handle`.
Nothing in the parts changes for that, and a refusal reads the same to a program as to a page.""",
 """**A command is a page message.** The remote layer builds the same message a page would send and hands it to `handle`
through `gw_handle`, as the impedance service and the preset loader do. Nothing in the parts changes for that, and a
refusal reads the same to a program as to a page. The preset loader is the model for a command that sets many things:
it checks each item against the streams in force, sends it, releases the gateway's lock where it waits (for a stream
reopened, an engine command, a table prepared), and returns a report of what was set and what was skipped and why
(Sections 86.12 and 86.17); a remote command keeps such a report as its reply, and the SCPI front end turns its skipped
items into entries of the error queue."""),
# ---- 50.3: completion ends at a lost stream ----
("""Section 8, `fra_status`). The remote layer needs from each such part one question, whether a run of this session is still going; the
REST front end answers a request when it is complete if asked to wait, and the SCPI front end answers `*OPC?` then.""",
 """Section 8, `fra_status`). The remote layer needs from each such part one question, whether a run of this session is
still going; the REST front end answers a request when it is complete if asked to wait, and the SCPI front end answers
`*OPC?` then. A wait ends with an error, not a hang, when the stream it waits on is lost or reopened: the engine runs on
without the device and its results stay until Reopen brings it back (Section 61)."""),
# ---- 50.3: Eq. 178 with the spectrum's averages ----
("""**A fresh result is one measured after the command.** After a setting changes at time $t_c$, the first spectrum that
contains only signal from after the change ends no earlier than

$$t_\\mathrm{fresh} = t_c + d + \\frac{N}{f_s}, \\tag{178}$$

with $d$ the delay from the output to the input of the setup (the offset the state record carries, interfaces.md,
Section 15.2), $N$ the spectrum's FFT length and $f_s$ the rate. For $N = 65\\,536$ at $f_s = 48$ kHz the frame alone
lasts $65\\,536 / 48\\,000 = 1.365$ s, before the delay is added. Since each engine result carries `first_index` and
`end_index`, the remote layer can wait for the first result whose `first_index` lies after the engine index at which
the setting took effect, rather than for a time; this is what SCPI's `INITiate` and `FETCh?` mean, and `READ?` is the
two together.""",
 """**A fresh result is one measured after the command.** The spectrum is an average of segments (interfaces.md,
Section 11.2): a linear mean since the last restart, which with a count $K$ stops at $K$ segments and sets flag bit 3;
an exponential mean, which is the plain mean for its first $K$ segments after a restart; a peak hold; or the latest
segment alone. A linear, exponential or peak average holds segments from before a change until it is restarted, so a
fresh spectrum is one restarted after the change (the spectrum message's `action` `restart`) that has taken its $K$
segments since. After a setting changes at time $t_c$ and the average is restarted, that spectrum ends no earlier than

$$t_\\mathrm{fresh} = t_c + d + \\frac{N + (K - 1)\\,H}{f_s}, \\qquad H = N\\,(1 - o), \\tag{178}$$

with $d$ the delay from the output to the input of the setup (the offset the state record carries, interfaces.md,
Section 15.2), $N$ the spectrum's FFT length, $K$ the segments it averages ($K = 1$ for the latest segment), $H$ the
hop between segments for the overlap $o$, and $f_s$ the rate. For $N = 65\\,536$ at $f_s = 48$ kHz one segment lasts
$65\\,536 / 48\\,000 = 1.365$ s; with $K = 16$ segments at $o = 0.5$, $H = 32\\,768$ and

$$t_\\mathrm{fresh} - t_c - d = \\frac{65\\,536 + 15 \\times 32\\,768}{48\\,000}\\ \\mathrm{s} = \\frac{557\\,056}{48\\,000}\\ \\mathrm{s} = 11.6\\ \\mathrm{s}.$$

Since each engine result carries `first_index` and `end_index`, the remote layer waits for the restarted average's
$K$-th segment after the engine index at which the setting took effect, rather than for a time; this is what SCPI's
`INITiate` (restart and wait) and `FETCh?` (the newest) mean, and `READ?` is the two together."""),
# ---- Table 94: presets and the audio interface ----
("""| `/api/v1/recordings` | POST, GET, DELETE | Starts, lists and stops recordings; the files stay at `/api/files` and `/api/download/...` |""",
 """| `/api/v1/recordings` | POST, GET, DELETE | Starts, lists and stops recordings; the files stay at `/api/files` and `/api/download/...` |
| `/api/v1/presets`, `/api/v1/presets/{name}` | GET, POST, DELETE | Lists, saves, loads and deletes presets (Section 86): a load runs the preset loader as the session's request and answers with its report |
| `/api/v1/device` | GET, PUT | The audio interface the engine has open, and opening or reopening one, as the gear's Settings dialog does (Sections 62 and 78) |"""),
# ---- 50.4: the REST front end behind Section 79 ----
("""for completion, and subscriptions through the WebSocket the pages already use. Table 94 drafts the resources.""",
 """for completion, and subscriptions through the WebSocket the pages already use. Table 94 drafts the resources.
Since it shares the pages' port, a web server in front of the gateway (Section 79) gives it the pages' encryption and
password, and Section 79.6's checks apply to it as they would to the pages: a page of another site, whose request
carries that site's `Origin`, is refused at `/api/v1/` as at the WebSocket, while a program, which sends no `Origin`,
passes. A program cannot fill in a sign-in page, so with Section 79.6's password it sends the password, or a token it
was given, in the request's `Authorization` header."""),
# ---- Table 95: presets through MMEMory ----
("""| `FORMat:DATA REAL,32` | Arrays as blocks of 32-bit floats [RC4] |""",
 """| `MMEMory:STORe:STATe <n>,"<name>"`, `MMEMory:LOAD:STATe <n>,"<name>"` | A preset saved and loaded by name, the state number $n$ that of `*SAV` and `*RCL` [RC4, §14.9.3]; a load's skipped items go to the error queue |
| `FORMat:DATA REAL,32` | Arrays as blocks of 32-bit floats [RC4] |"""),
# ---- 50.5: the socket outside the HTTP server's protections ----
("""in Table 95 is also small. Over a raw socket there is no second channel: device clear, service requests and locks have
no out-of-band path, which is what HiSLIP's second connection carries (Section 50.6).""",
 """in Table 95 is also small. Over a raw socket there is no second channel: device clear, service requests and locks have
no out-of-band path, which is what HiSLIP's second connection carries (Section 50.6). The socket has a port of its own,
so neither a web server in front of the gateway nor Section 79.6's password covers it: with a password set, it either
listens on the computer itself only or asks for the password before its first command, which SCPI-99 does not define
(Table 96)."""),
# ---- 50.6: HiSLIP's encryption ----
("""charge by the IVI Foundation [RC5, p. 33]. It would sit on the same remote layer as the raw socket, so it is for later,
when a user of VISA needs service requests or locks.""",
 """charge by the IVI Foundation [RC5, p. 33]. Revision 2.0 also lets a server offer encryption, as an option or as a
must, through its Secure Connections capability [RC5, p. 33], which a raw socket does not have. It would sit on the
same remote layer as the raw socket, so it is for later, when a user of VISA needs service requests, locks or an
encrypted connection."""),
# ---- 50.7: what exists already ----
("""The parts change in one way only: each part that runs something answers whether a run of a given session is still
going. The pages gain the header's note that a program holds the instrument.""",
 """The first piece of work is the server's page without a connection (Section 50.3); the way in for the commands,
`gw_handle`, and the model of a command that sets many things, the preset loader, are there. The parts change in one
way only: each part that runs something answers whether a run of a given session is still going. The pages gain the
header's note that a program holds the instrument."""),
# ---- Table 96: who may control, and the socket under a password ----
("""| Who may control | As the pages (the network, no password, Section 8.9); the program interfaces on this computer only; a token for programs | The first adds nothing a page cannot already do; the second matches REW; the third lets programs on the network in and keeps strangers out |""",
 """| Who may control | As the pages (the network, no password today, Section 8.9; Section 79.6's password once built, sent by a program in a header); the program interfaces on this computer only; a token for programs of its own | The first adds nothing a page cannot already do; the second matches REW; the third lets programs on the network in and keeps strangers out without the pages' password |
| The SCPI socket under a password | On this computer only; the password asked before the first command; HiSLIP's encryption, later | The first is safe and keeps VISA's form; the second works over the network but is no part of SCPI-99; the third is the standard's own way |"""),
# ---- references ----
("""- [RC4] The same, Volume 2: Command Reference, §9.2 `FORMat[:DATA]`, p. 9-2 (REAL: IEEE 754 numbers of 32 or 64 bits
  in a definite length block).""",
 """- [RC4] The same, Volume 2: Command Reference, §9.2 `FORMat[:DATA]`, p. 9-2 (REAL: IEEE 754 numbers of 32 or 64 bits
  in a definite length block); §14.9.3 `MMEMory:LOAD:STATe` and `:STORe:STATe`, p. 14-4 (an instrument state stored
  or loaded by file name, its number that of `*SAV` and `*RCL`)."""),
("""  "HiSLIP Port Assignment", p. 8 (port 4880); p. 33 (the VISA device name beginning with "hislip", default "hislip0";
  vendor identifications assigned free of charge).""",
 """  "HiSLIP Port Assignment", p. 8 (port 4880); p. 33 (the VISA device name beginning with "hislip", default "hislip0";
  vendor identifications assigned free of charge; encryption optional or mandatory through the Secure Connections
  capability)."""),
])
