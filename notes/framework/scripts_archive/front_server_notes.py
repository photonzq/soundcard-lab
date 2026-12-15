"""Plan Section 79, a web server such as nginx in front of the gateway: what the gateway already does as a web server,
what a server in front would add and cost (Eqs. 293 and 294), five ways to open the pages weighed (Table 174,
Figures 195 to 199, drawn by fig_front_server.py) and the choices left to the user (Table 175); references NG1 to NG4
and CW1 at the end of the References; this script's and the figures' rows in the archive index.
Each anchor must occur exactly once, and the section must not be there yet; the files keep their line ends.
Usage: python front_server_notes.py <repository root>
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
PLAN = ROOT / "notes/framework/framework_plan.md"
INDEX = ROOT / "notes/framework/scripts_archive/README.md"

SECTION = r"""
## 79. A web server in front of the gateway adds encryption and a password, and costs the handling of slow links

Web programs are often run behind a web server of their own, nginx for instance, that faces the network and passes the
requests on to the program, a reverse proxy. This section asks whether the gateway should be run so. It sets out what
the gateway already does as a web server (Section 79.1), what a server in front would add (Section 79.2) and what it
would cost here (Section 79.3), and weighs five ways to open the pages from other computers (Section 79.4); the choices
are left to the user (Section 79.5). For an instrument opened from a trusted LAN a server in front adds nothing the
gateway needs. Where the pages must cross a network that is not trusted, an SSH tunnel or a VPN gives the encryption and
the password and keeps a slow page's backlog in the gateway's queue, where stale frames are dropped; a server in front
earns its place where several instruments must sit behind one address, or behind a public name with a certificate.

### 79.1 The gateway is already a small web server

The gateway embeds CivetWeb (`gateway/third_party/civetweb`) and serves the pages, their files and the WebSocket from
one process.

- It listens on every network interface by default and asks no password; `--local-only` keeps the pages to this
  computer, and on a network that is not trusted they are reached through an SSH tunnel (interfaces.md, Section 8.9).
- Each file of the pages carries an entity tag made from its size and modification time, and a browser that already
  holds that version gets 304 Not Modified without the file, so that a page opened again over a slow link loads no file
  that did not change; the fonts are kept for a day (`http_send_file` in `gateway/src/server.cpp`).
- CivetWeb sends the page a WebSocket ping after 10 s without a message from it and closes a connection whose pings go
  unanswered (`enable_websocket_ping_pong` and `websocket_timeout_ms` in `gateway/src/server.cpp`).
- Each page has a queue with three classes of message, frames limited to the page's display rate, an age limit of 2 s
  for time series and a cap of 131072 bytes on what the page's socket may hold unsent (`--tcp-unsent`: TCP_NOTSENT_LOWAT
  on Linux, the send buffer's size on Windows), so that a slow page's backlog stays where stale frames can be dropped
  (interfaces.md, Section 8.11).
- CivetWeb is built without TLS (`NO_SSL` in `gateway/CMakeLists.txt`), so the pages travel as plain HTTP and
  WebSocket.

The usual tasks of a server in front, serving files with caching, keeping connections alive and closing dead ones, are
therefore done already for the few pages of an instrument. What the gateway lacks is encryption and a password.

### 79.2 What a server in front would add

- HTTPS and secure WebSocket, with a certificate, and a password or another sign-in before any page opens;
- one address for several gateways, each on a path or a name of its own, and the standard ports 80 and 443 without the
  gateway itself running with the rights those ports need;
- a log of who opened what.

### 79.3 What it would cost: a slow page's backlog leaves the gateway's queue

The cost that matters is on slow links, the case Section 8.11 of interfaces.md was built for and the one where
encryption is most wanted. The delay that a backlog adds is the bytes waiting divided by the rate at which the link
carries them:

$$t_\mathrm{d} = \frac{B}{R} \tag{293}$$

with $t_\mathrm{d}$ the delay, $B$ the bytes held unsent between the gateway's queue and the page, and $R$ the rate the
link gives the page. Without the socket's cap Linux held $B = 2.5$ MB for a page reading at $R = 0.5$ Mbit/s, which is
$62\,500$ B/s (interfaces.md, Section 8.11):

$$t_\mathrm{d} = \frac{2.5 \times 10^{6}\ \mathrm{B}}{62\,500\ \mathrm{B\,s^{-1}}} = 40\ \mathrm{s},$$

the 40 s measured. With the cap the socket's share is at most
$131\,072\ \mathrm{B} / 62\,500\ \mathrm{B\,s^{-1}} = 2.1$ s, and the rest waits in the page's queue, where the age
limit and the budget drop what is stale: the spectrogram's rows then came 5.0 to 6.7 s late and level, where without
the cap and the limits they were 48 s late and falling further behind (interfaces.md, Section 8.11).

Behind a proxy the gateway's socket leads to the proxy over the loopback interface, which takes data as fast as the
proxy reads it, so the cap and the age limit see no slow page. A proxy that relays a WebSocket reads from the gateway
while it has room in its buffer, one memory page of 4 or 8 kB by default in nginx [NG4], and stops when its socket to
the page takes no more; the gateway's writer is held back only once that socket, the proxy's buffer and the loopback
connection between them are full. The socket to the page has the size the system gives it, the 2.5 MB of the
measurement above, unless the proxy is told otherwise. The delay of Eq. (293) then returns to tens of seconds, and what
waits there can no longer be dropped for its age, since the gateway has counted it as sent.

nginx can cap that socket with the `sndbuf` parameter of `listen`, which sets the SO_SNDBUF option [NG3]. The send
buffer holds the bytes in flight as well as those not yet sent, so it also bounds the rate of a link with a long round
trip:

$$R_\mathrm{max} = \frac{W}{T_\mathrm{rt}} \tag{294}$$

with $R_\mathrm{max}$ the highest rate, $W$ the send buffer's size and $T_\mathrm{rt}$ the round-trip time. For
$W = 131\,072$ B and $T_\mathrm{rt} = 0.2$ s, a link between continents,

$$R_\mathrm{max} = \frac{131\,072\ \mathrm{B}}{0.2\ \mathrm{s}} = 655\,360\ \mathrm{B/s} = 0.66\ \mathrm{MB/s},$$

less than the 0.9 MB/s that the main page alone receives (interfaces.md, Section 8.11). The gateway on Windows, which
has only the send buffer's size, has the same bound; on Linux it avoids it with TCP_NOTSENT_LOWAT, which leaves the
bytes in flight free.

Three costs follow besides.

- Nine of the pages' scripts open the WebSocket at `ws://` whatever the page's own address (`app.js`, `files.js`,
  `filters.js`, `generator.js`, `header.js`, `lockin.js`, `meters.js`, `record.js`, `sweeps.js`), and browsers refuse
  a plain WebSocket from a page loaded over HTTPS. Those pages would lose their connection under any design with HTTPS,
  the gateway's own included, until they take `wss:` on an HTTPS page as `calibration.js`, `fra.js` and `impedance.js`
  already do.
- nginx passes a WebSocket on only with the Upgrade and Connection headers set explicitly, since they are hop-by-hop,
  and closes the connection when the proxied server sends nothing for 60 s [NG2, NG4]. The gateway's pings every 10 s
  of silence count as data from the proxied server, so that timeout is not reached.
- nginx for Windows uses only the `select()` and `poll()` methods, so high performance and scalability should not be
  expected; only one of its workers does any work, and its makers call it a beta version [NG1]. It would be another
  program for the package to carry and for the launcher to start and stop (Section 38), and the addresses to print at
  start would be the proxy's, not the gateway's.

### 79.4 Five ways to open the pages from another computer

Table 174 weighs the gateway alone as built, two ways that wrap it in a protected link without changing it, TLS and a
password in the gateway itself, and a reverse proxy; Figures 195 to 199 draw them in that order.

*Table 174. Ways to open the pages from another computer.*

| Way | What protects the page | What it costs | Verdict |
|---|---|---|---|
| The gateway alone on the network (as built) | Nothing on the network: plain HTTP and WebSocket, no password; `--local-only` keeps the pages to this computer | Nothing to set up | Built; for a trusted LAN |
| The gateway on this computer only, reached through an SSH tunnel | SSH: encryption, and the user's key or password | An SSH server on the measuring computer and a tunnel opened on each remote computer; awkward from a phone | Good; documented in interfaces.md, Section 8.9 |
| The gateway reached over a VPN | The VPN: encryption, and a key for each device | A VPN set up for the measuring computer and each device that opens the pages | Good |
| HTTPS and a password in the gateway | CivetWeb's own TLS on a port marked `s`, with a PEM file that holds the private key and the certificate, and digest authentication against a password file [CW1] | CivetWeb rebuilt with a TLS library, carried in both packages; a certificate the browsers trust, or a warning on every device; the nine pages' WebSocket address | Limited |
| A reverse proxy, such as nginx, in front | The proxy's TLS and password | A slow page's backlog in the proxy (Section 79.3); another program on each system, a beta on Windows; the nine pages' WebSocket address | Limited; where several gateways share one address or a public name |

![Figure 195](figures/framework_front_lan.png)

*Figure 195. The gateway alone on the network, as built: a page on any device of the LAN reaches the gateway by plain
HTTP and WebSocket; the gateway's queue holds a slow page's backlog and drops stale frames. Nothing on the network is
encrypted, and every device can control the instrument.*

![Figure 196](figures/framework_front_ssh.png)

*Figure 196. The gateway on this computer only (`--local-only`), reached through an SSH tunnel: the remote computer
opens the page at its own loopback address, SSH carries it encrypted to the measuring computer, and the gateway is
unchanged, its queue included.*

![Figure 197](figures/framework_front_vpn.png)

*Figure 197. The gateway reached over a VPN: each device joins the VPN with a key of its own and opens the page at the
measuring computer's private address; the gateway is unchanged, its queue included.*

![Figure 198](figures/framework_front_tls.png)

*Figure 198. HTTPS and a password in the gateway itself: CivetWeb's TLS and digest authentication, the queue as
before. The TLS library has to be built into the gateway and carried in both packages, and the certificate is either
self-signed, with a warning on every device, or issued by a local authority that each device trusts. Which library and
which kind of certificate is left open.*

![Figure 199](figures/framework_front_proxy.png)

*Figure 199. A reverse proxy in front of the gateway: the proxy gives the page HTTPS and a password and can put several
gateways behind one address; the gateway listens on the loopback interface only. Its socket to the proxy drains at
once, so a slow page's backlog sits in the proxy's buffer and in its socket to the page, beyond the gateway's queue
and its age limit (Section 79.3).*

### 79.5 Choices left to the user

*Table 175. Choices for opening the pages from other computers.*

| Choice | Cases | What follows from them |
|---|---|---|
| Opening the pages across a network that is not trusted | An SSH tunnel to a gateway started with `--local-only`, as documented; a VPN; HTTPS and a password in the gateway; a reverse proxy | The first two need no change to the program and keep the queue's handling of slow links; the third needs a TLS library and a certificate; the fourth moves a slow page's backlog out of the queue |
| The pages' WebSocket address | `ws://` on the nine pages, as built; the page's own protocol on every page (`wss:` on an HTTPS page) | The second is a line in each of the nine scripts, changes nothing over HTTP, and is needed by both designs with HTTPS |
| A reverse proxy's socket to the page, if a proxy is used | The system's own size; capped with nginx's `listen ... sndbuf` | The first lets the delay of Eq. (293) grow to tens of seconds on a slow link; the second bounds it, and with it the rate of a link with a long round trip, Eq. (294) |
"""

REFS_ANCHOR = "  https://github.com/xmos/lib_xua/blob/v5.5.0/CHANGELOG.rst\n\n## 73. FFTW"
REFS = r"""  https://github.com/xmos/lib_xua/blob/v5.5.0/CHANGELOG.rst
- [NG1] nginx, "nginx for Windows" (documentation): Known issues (only the `select()` and `poll()` connection
  processing methods are used, so high performance and scalability should not be expected; although several workers
  can be started, only one of them does any work; the Windows version is considered a beta version).
  https://nginx.org/en/docs/windows.html
- [NG2] nginx, "WebSocket proxying" (documentation): the Upgrade and Connection headers, being hop-by-hop, have to be
  passed explicitly; by default the connection is closed if the proxied server transmits no data within 60 seconds,
  a timeout that `proxy_read_timeout` increases and that the proxied server's WebSocket pings reset.
  https://nginx.org/en/docs/http/websocket.html
- [NG3] nginx, module ngx_http_core_module, directive `listen`, parameters `rcvbuf` and `sndbuf` (the receive and send
  buffer sizes, the SO_RCVBUF and SO_SNDBUF options, of the listening socket).
  https://nginx.org/en/docs/http/ngx_http_core_module.html#listen
- [NG4] nginx, module ngx_http_proxy_module, directives `proxy_buffer_size` (default one memory page, 4k or 8k
  depending on the platform) and `proxy_read_timeout` (default 60 s; if the proxied server transmits nothing within it,
  the connection is closed). https://nginx.org/en/docs/http/ngx_http_proxy_module.html
- [CW1] CivetWeb, User Manual (`docs/UserManual.md`): options `listening_ports` (an SSL port is marked with the letter
  `s`, as in `80,443s`), `ssl_certificate` (a PEM file with both the private key and the certificate, required when a
  listening port is SSL), `authentication_domain` (the realm of HTTP digest authentication) and `global_auth_file` (a
  password file in digest format against which every request is authorized).
  https://github.com/civetweb/civetweb/blob/master/docs/UserManual.md

## 73. FFTW"""

INDEX_ANCHOR = "| `fig_time_channel.py` |"
INDEX_ROWS = (
    "| `fig_front_server.py` | One flow diagram for each way to open the pages from another computer in plan Section 79: "
    "the gateway alone on the network (built, limited), through an SSH tunnel (good), over a VPN (good), with HTTPS and "
    "a password in the gateway (limited) and behind a reverse proxy (limited). Run: `python fig_front_server.py`. | "
    "Figures 195 to 199, `framework_front_lan`, `framework_front_ssh`, `framework_front_vpn`, `framework_front_tls`, "
    "`framework_front_proxy` |\n"
    "| `front_server_notes.py` | Plan Section 79, a web server such as nginx in front of the gateway: what the gateway "
    "already does, what a server in front would add and cost (Eqs. 293 and 294), five ways weighed (Table 174) and the "
    "choices (Table 175); references NG1 to NG4 and CW1; these rows. Run once from the repository root. | Historical |\n"
)


def edit(path, fn):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    text = fn(raw.replace("\r\n", "\n"))
    path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))


def plan(text):
    assert "\n## 79. " not in text, "Section 79 is there already"
    assert text.count(REFS_ANCHOR) == 1, "references anchor"
    text = text.replace(REFS_ANCHOR, REFS)
    return text.rstrip("\n") + "\n" + SECTION


def index(text):
    assert text.count(INDEX_ANCHOR) == 1, "index anchor"
    assert "`fig_front_server.py`" not in text, "rows there already"
    return text.replace(INDEX_ANCHOR, INDEX_ROWS + INDEX_ANCHOR)


edit(PLAN, plan)
edit(INDEX, index)
print("done: plan Section 79, references NG1 to NG4 and CW1, and the index rows")
