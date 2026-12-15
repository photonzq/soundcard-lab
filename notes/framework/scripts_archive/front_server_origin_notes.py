"""Plan Section 79.6: how the WebSocket's origin check lets other devices of the LAN in (Origin against Host of the same
request; addresses, names, IPv6, an SSH tunnel; the default ports; a reverse proxy's Host; programs without Origin) and
what it does not stop (a name answered with the measuring computer's address after the page loaded, stopped by a list of
the gateway's own hosts or by the password; the requests that change something without a WebSocket, which take the same
check); the origin row of Table 177; reference NG4 extended with proxy_set_header; the archive index's row.
Each anchor must occur exactly once; the files keep their line ends.
Usage: python front_server_origin_notes.py <repository root>
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
PLAN = ROOT / "notes/framework/framework_plan.md"
INDEX = ROOT / "notes/framework/scripts_archive/README.md"

ANCHOR = "out [WS1, Section 10.2], and the password is.\n\n**Three designs** (Table 176, Figures 200 to 202)."
NEW = r"""out [WS1, Section 10.2], and the password is.

**How the check lets the other devices of the LAN in.** The check compares two fields of the same request, both
written by the browser: the `Origin`, the address of the page that opens the WebSocket, and the `Host`, the address the
WebSocket goes to. Every page of the program opens its WebSocket at its own address (`location.host` in the pages'
scripts), so the two name the same host and port whatever address the page was opened at: `192.168.1.5:8765` from a
phone on the LAN, the computer's name, an IPv6 address in brackets, or `127.0.0.1:8765` at the near end of an SSH
tunnel, which passes both fields unchanged. Only a page loaded from another address, another site's, sends an `Origin`
that differs from the `Host`. The comparison takes the `Origin` without its scheme, `http://192.168.1.5:8765` as
`192.168.1.5:8765`, against the `Host` as written, ignoring case. Both leave out the port when it is the scheme's
default, 80 for `http` and `ws`, 443 for `https` and `wss`, so a page at `https://lab.example` behind a proxy that
holds the TLS matches its WebSocket's `Host` of `lab.example`. A reverse proxy must then pass the page's `Host` on:
nginx replaces it with the proxied server's address by default (`proxy_set_header Host $proxy_host`) and passes it
with `proxy_set_header Host $host` [NG4]. The programs that connect without a browser send no `Origin` and pass; the
checks of `frontend/checks` are such programs, their WebSocket opened with aiohttp's `ws_connect`, whose `origin` is
`None` unless given.

**What the check does not stop.** A site can have its own name answered with the measuring computer's address after
its page has loaded; its page then opens the WebSocket at its own name, and `Origin` and `Host` agree. The gateway stops
that by also refusing a `Host` that is none of its own: this computer's addresses, which it already lists for the lines
it prints at start (`gateway/src/net_addresses.cpp`), its name, `localhost`, and names the user adds by an option, such
as a proxy's. A password stops it as well, since the browser holds no session cookie for the other site's name. The
same check applies to the requests that change something without a WebSocket, which a page of another site can send as
a form: `POST /stop` and `POST /shutdown` (`gateway/src/gw_core.cpp`), the file upload of
`/api/generator/stream_upload` and the generator's table (`gateway/src/generator.cpp`), and the snapshots
(`gateway/src/files.cpp`). A browser sends the page's `Origin` with such a request.

**Three designs** (Table 176, Figures 200 to 202)."""

ROW_OLD = ("| The WebSocket's origin | Checked always; checked only with a password | Checked always also closes the door for "
           "sites open in a browser on a LAN without a password, and no page of the program is refused, since each opens "
           "its WebSocket at its own address |")
ROW_NEW = ("| The WebSocket's origin, and the origin of the requests that change something | Checked always; checked only "
           "with a password; in either case with the `Host` held to the gateway's own addresses and names, or not | "
           "Checked always also closes the door for sites open in a browser on a LAN without a password, and no page of "
           "the program is refused, on any of the computer's addresses, since each opens its WebSocket at its own "
           "address; the list of hosts also stops a site whose name is answered with the computer's address, and needs "
           "an option for a name it does not know, such as a proxy's |")

REF_OLD = ("  depending on the platform) and `proxy_read_timeout` (default 60 s; if the proxied server transmits nothing within it,\n"
           "  the connection is closed). https://nginx.org/en/docs/http/ngx_http_proxy_module.html")
REF_NEW = ("  depending on the platform), `proxy_read_timeout` (default 60 s; if the proxied server transmits nothing within it,\n"
           "  the connection is closed) and `proxy_set_header` (by default the Host field is redefined as `$proxy_host`, the\n"
           "  proxied server's; `proxy_set_header Host $host` passes the client's).\n"
           "  https://nginx.org/en/docs/http/ngx_http_proxy_module.html")

INDEX_ANCHOR = "| `front_server_password_notes.py` |"
INDEX_ROW = ("| `front_server_origin_notes.py` | Plan Section 79.6: how the WebSocket's origin check lets the LAN's devices in "
             "(Origin against Host; tunnel, default ports, a proxy's Host, programs without Origin) and what it does not "
             "stop (a rebound name, stopped by the gateway's own hosts or the password; the requests that change "
             "something, which take the same check); Table 177's origin row; NG4 extended. Run once from the repository "
             "root. | Historical |\n")


def edit(path, fn):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    text = fn(raw.replace("\r\n", "\n"))
    path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))


def plan(text):
    assert "**How the check lets the other devices of the LAN in.**" not in text, "there already"
    for a in (ANCHOR, ROW_OLD, REF_OLD):
        assert text.count(a) == 1, a[:60]
    return text.replace(ANCHOR, NEW).replace(ROW_OLD, ROW_NEW).replace(REF_OLD, REF_NEW)


def index(text):
    assert text.count(INDEX_ANCHOR) == 1, "index anchor"
    j = text.index("\n", text.index(INDEX_ANCHOR)) + 1  # after the row of front_server_password_notes.py
    return text[:j] + INDEX_ROW + text[j:]


edit(PLAN, plan)
edit(INDEX, index)
print("done: Section 79.6's origin rules, Table 177's row, NG4 and the index row")
