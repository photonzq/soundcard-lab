"""Plan Section 79.6, a password without encryption: the WebSocket's origin that any password needs checked, three
designs (CivetWeb's digest authentication; a sign-in page and a session cookie; a token made at start), Table 176,
Figures 200 to 202 (fig_front_server.py) and the choices (Table 177); a pointer in Section 79's opening; reference WS1
(RFC 6455) after CW1; the archive index's rows. Each anchor must occur exactly once and the subsection must not be there
yet; the files keep their line ends.
Usage: python front_server_password_notes.py <repository root>
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
PLAN = ROOT / "notes/framework/framework_plan.md"
INDEX = ROOT / "notes/framework/scripts_archive/README.md"

OPEN_OLD = """would cost here (Section 79.3), and weighs five ways to open the pages from other computers (Section 79.4); the choices
are left to the user (Section 79.5)."""
OPEN_NEW = """would cost here (Section 79.3), and weighs five ways to open the pages from other computers (Section 79.4); the choices
are left to the user (Section 79.5). Section 79.6 takes a password alone, without encryption, and the check of a
WebSocket's origin that any password needs."""

SUBSECTION = r"""
### 79.6 A password without encryption

The user wants a simple password and no encryption: the pages stay plain HTTP on the LAN, and a device must know the
password before a page opens or the instrument answers. Without encryption, whoever can read the network's traffic can
read what crosses it, the password or the token when it is sent and the session's cookie with every request; the
password keeps out those who cannot.

**Any password needs the WebSocket's origin checked.** A browser does not keep a page's WebSocket to the page's own
origin: script on any site the user has open can open a WebSocket to the gateway. The browser must send that site's
`Origin` with the request [WS1, Section 4.1] and leaves the check to the server; a server that is not meant to take
input from every web page should check that the origin is one it expects and refuse the others with 403 Forbidden [WS1,
Section 10.2]. The gateway accepts every WebSocket today (`ws_connect` in `gateway/src/server.cpp` returns 0), so a site
open in a browser on a computer that can reach the gateway can drive the instrument, on the measuring computer itself
through `127.0.0.1` as well. A credential that the browser attaches by itself, a cookie or a sign-in it holds, would go
with such a request too. So with every design below the gateway answers 403 Forbidden to a WebSocket request whose
`Origin` names another host and port than the request's `Host`. A request without `Origin` comes from a program, not
from a page in a browser; the checks of `frontend/checks` are such programs. The origin is not meant to keep programs
out [WS1, Section 10.2], and the password is.

**Three designs** (Table 176, Figures 200 to 202).

- *CivetWeb's digest authentication.* The options `authentication_domain` and `global_auth_file` name a realm and a
  file of passwords in digest format [CW1], which CivetWeb's `mg_modify_passwords_file` writes
  (`gateway/third_party/civetweb/civetweb.h`). CivetWeb checks every request against it before any handler runs, the
  WebSocket's request included (step 6 of `handle_request` in `gateway/third_party/civetweb/civetweb.c`). The browser
  shows its own sign-in prompt and keeps the password until it is closed, with no sign-out. The digest sends a hash of
  the password and a number of the server's, not the password itself. On a 401 to the WebSocket's request a client
  "might perform authentication" [WS1, Section 4.1]; whether Edge, Chrome and Firefox answer it from the sign-in they
  hold for the page, without a prompt, is each browser's affair and has not been tried, and a browser that does not
  would leave every page without its connection. The checks would need the password, or a gateway started for them
  without one.
- *A sign-in page and a session cookie.* To a browser without a valid cookie the gateway serves a page with a password
  field; for the right password it sets a cookie that holds a random session number (`HttpOnly`, `SameSite=Strict`). An
  authorization handler of the gateway's own (`mg_set_auth_handler`, `civetweb.h`) checks the cookie on every request,
  the WebSocket's included, since a browser sends the page's cookies with that request and a server may authenticate it
  by them [WS1, Sections 4.1 and 10.5]. The password is the user's, given by an option or kept in a file as a salted
  hash, and a sign-out button ends the session. The code is the gateway's own: the handler, the sign-in page, the
  sessions and the option.
- *A token made at start.* The gateway makes a random token at each start and prints the page's addresses with it, as
  `http://ADDRESS:8765/?token=TOKEN`; the first visit with the token gets the cookie of the design before. There is
  nothing to choose or remember, but a bookmark works only until the next start unless the token is kept in a file.

With the second and the third design the computer itself can be left without a password, requests from `127.0.0.1` and
`::1` passing, so that the launcher's browser and the checks work as they do now; a program on the measuring computer
can then reach the gateway as a page on it can.

*Table 176. A password without encryption.*

| Design | What the user does | What the gateway needs | Left open | Verdict |
|---|---|---|---|---|
| CivetWeb's digest authentication | Signs in at the browser's own prompt; no sign-out until the browser closes | Two CivetWeb options and a password file; the origin check | Whether the browsers answer the WebSocket's challenge from the page's sign-in | Limited until tried in the browsers |
| A sign-in page and a session cookie | Signs in once on the gateway's page; signs out with a button | An authorization handler, a sign-in page, sessions and an option; the origin check | Where the password is set | Good |
| A token made at start | Opens the address printed at start once | The same handler and cookie, and a token in the printed addresses | Whether the token is kept for the next start | Limited: a new address at every start unless kept |

![Figure 200](figures/framework_front_digest.png)

*Figure 200. A password through CivetWeb's digest authentication: the browser's own prompt, a hash of the password on
the network, and every request checked against a password file, the page's WebSocket request included. Whether the
browsers answer that request's challenge from the page's sign-in is left open until tried.*

![Figure 201](figures/framework_front_cookie.png)

*Figure 201. A password through a sign-in page and a session cookie: the gateway serves the sign-in page, keeps the
user's password as a salted hash, and its authorization handler checks the cookie and the WebSocket's origin on every
request. Where the password is set is left to the user (Table 177).*

![Figure 202](figures/framework_front_token.png)

*Figure 202. A token made at each start and printed in the page's addresses: the first visit turns it into the session
cookie of Figure 201, checked by the same handler. Whether the token is kept for the next start is left to the user.*

*Table 177. Choices for a password without encryption.*

| Choice | Cases | What follows from them |
|---|---|---|
| The design | CivetWeb's digest authentication; a sign-in page and a session cookie; a token made at start | The first is the least code and hangs on the browsers' answer to the WebSocket's challenge; the second is code of the gateway's own and works in any browser that sends cookies; the third adds the printed token to the second |
| The computer itself | Asked for the password as any device; not asked (`127.0.0.1`, `::1`) | The first protects from other users of the measuring computer; the second leaves the launcher's browser and the checks as they are |
| Where the password is set | An option at each start; a file the gateway keeps, set by an option once; a page of the program | An option shows in the computer's list of processes; a file outlives the run; a page needs a password to change the password |
| The WebSocket's origin | Checked always; checked only with a password | Checked always also closes the door for sites open in a browser on a LAN without a password, and no page of the program is refused, since each opens its WebSocket at its own address |
"""

REFS_ANCHOR = "  https://github.com/civetweb/civetweb/blob/master/docs/UserManual.md\n\n## 73. FFTW"
REFS = r"""  https://github.com/civetweb/civetweb/blob/master/docs/UserManual.md
- [WS1] I. Fette and A. Melnikov, The WebSocket Protocol, RFC 6455 (IETF, December 2011): Section 4.1 (item 8: a
  request from a browser client must include the Origin header field; item 12: the request may include other header
  fields such as cookies and authentication-related ones like Authorization; on a status other than 101 the client
  handles the response per HTTP, and might perform authentication on a 401); Section 10.2 (servers not intended to
  process input from any web page should verify that the Origin is one they expect, and answer an unacceptable one with
  403 Forbidden; the intent is not to prevent non-browsers from connecting); Section 10.5 (a WebSocket server can use any
  client authentication mechanism of a generic HTTP server, such as cookies, HTTP authentication or TLS authentication).
  https://www.rfc-editor.org/rfc/rfc6455

## 73. FFTW"""

ROW_OLD = ("a password in the gateway (limited) and behind a reverse proxy (limited). Run: `python fig_front_server.py`. | "
           "Figures 195 to 199, `framework_front_lan`, `framework_front_ssh`, `framework_front_vpn`, `framework_front_tls`, "
           "`framework_front_proxy` |")
ROW_NEW = ("a password in the gateway (limited) and behind a reverse proxy (limited); and, for a password without "
           "encryption (Section 79.6), CivetWeb's digest authentication (limited), a sign-in page with a session cookie "
           "(good) and a token made at start (limited). Run: `python fig_front_server.py [figure name ...]`. | "
           "Figures 195 to 202, `framework_front_lan`, `framework_front_ssh`, `framework_front_vpn`, `framework_front_tls`, "
           "`framework_front_proxy`, `framework_front_digest`, `framework_front_cookie`, `framework_front_token` |")
INDEX_ANCHOR = "| `front_server_notes.py` |"
INDEX_ROW = ("| `front_server_password_notes.py` | Plan Section 79.6, a password without encryption: the WebSocket's origin "
             "check that any password needs, three designs (Table 176, Figures 200 to 202) and the choices (Table 177); "
             "reference WS1. Run once from the repository root. | Historical |\n")


def edit(path, fn):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    text = fn(raw.replace("\r\n", "\n"))
    path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))


def plan(text):
    assert "### 79.6 " not in text, "79.6 is there already"
    assert text.rstrip("\n").endswith("bounds it, and with it the rate of a link with a long round trip, Eq. (294) |"), \
        "Section 79 is no longer the plan's end"
    for a in (OPEN_OLD, REFS_ANCHOR):
        assert text.count(a) == 1, a[:50]
    text = text.replace(OPEN_OLD, OPEN_NEW).replace(REFS_ANCHOR, REFS)
    return text.rstrip("\n") + "\n" + SUBSECTION


def index(text):
    assert text.count(ROW_OLD) == 1, "figure row"
    assert text.count(INDEX_ANCHOR) == 1, "index anchor"
    text = text.replace(ROW_OLD, ROW_NEW)
    j = text.index("\n", text.index(INDEX_ANCHOR)) + 1  # after the row of front_server_notes.py
    return text[:j] + INDEX_ROW + text[j:]


edit(PLAN, plan)
edit(INDEX, index)
print("done: plan Section 79.6, the pointer in 79's opening, reference WS1 and the index rows")
