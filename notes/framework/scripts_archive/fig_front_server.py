"""Figures of the plan's section on a web server in front of the gateway (framework_plan.md, Section 79): one flow
diagram for each way to open the pages that the section weighs.
  framework_front_lan: the gateway alone on the network, as built (interfaces.md, Section 8.9): the page reaches the
      gateway over the LAN; the gateway's queue holds a slow page's backlog (limited: no encryption, no password).
  framework_front_ssh: the gateway on this computer only, reached through an SSH tunnel (good: encrypted and
      authenticated by SSH; the gateway unchanged).
  framework_front_vpn: the gateway reached over a VPN to the machine's network (good: encrypted and authenticated by
      the VPN; the gateway unchanged).
  framework_front_tls: HTTPS and a password in the gateway itself, through CivetWeb's own TLS and digest
      authentication (limited: a TLS library in both packages and a certificate the browsers trust).
  framework_front_proxy: a reverse proxy such as nginx in front of the gateway (limited: a slow page's backlog sits in
      the proxy, beyond the gateway's queue).
  framework_front_digest: a password without encryption through CivetWeb's digest authentication (limited: the
      browser's own prompt and no sign-out; whether browsers answer the WebSocket's challenge is untried).
  framework_front_cookie: a password without encryption through a sign-in page and a session cookie, checked by an
      authorization handler of the gateway's own with the WebSocket's Origin (good).
  framework_front_token: a token made at start and printed in the page's address, turned into the same cookie (limited:
      a new address at every start unless the token is kept).
Diagrams with flow_style.py (the layout check must pass); no numbers in the diagrams.
Run:  python fig_front_server.py [figure name ...]   (all of them without a name)
"""
from pathlib import Path

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "page": ("Page in a browser", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "gw": ("This program", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "net": ("Network or tunnel", COLORS["grey_accent"], _tint(COLORS["grey_accent"], 0.86), "-"),
    "front": ("Program in front of the gateway", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "limit": ("Where the design is limited", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Pages and messages",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Shared memory",) + flow_style.LINES["control"][1:]
flow_style.LINES["optional"] = ("Built in or set up",) + flow_style.LINES["optional"][1:]

GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=2, legend_ncol=3, top_extra=0.06)


def lan():
    d = Diagram(cols=4, rows=1, verdict="Built: no encryption and no password on the network", verdict_kind="limited",
                **GRID)
    d.block("page", 0, 0, "Page", ["a computer or", "a phone on", "the LAN"], role="page")
    d.block("lan", 1, 0, "LAN", ["plain HTTP and", "WebSocket, open", "to every device"], role="limit")
    d.block("gw", 2, 0, "Gateway", ["pages, socket;", "its queue drops", "stale frames"], role="gw")
    d.block("eng", 3, 0, "Engine", ["the sound", "card's streams"], role="gw")
    d.link("lan", "page", sa="l", sb="r", both=True)
    d.link("gw", "lan", sa="l", sb="r", both=True)
    d.link("eng", "gw", sa="l", sb="r", kind="control", both=True)
    return d


def ssh():
    d = Diagram(cols=5, rows=1, verdict="Good: encrypted and authenticated by SSH; the gateway unchanged",
                verdict_kind="good", **GRID)
    d.block("page", 0, 0, "Page", ["on a remote", "computer, at its", "own loopback"], role="page")
    d.block("tun", 1, 0, "SSH tunnel", ["encrypted, the", "user's key", "or password"], role="net")
    d.block("sshd", 2, 0, "SSH server", ["on the", "measuring", "computer"], role="net")
    d.block("gw", 3, 0, "Gateway", ["this computer", "only; its queue", "drops stale frames"], role="gw")
    d.block("eng", 4, 0, "Engine", ["the sound", "card's streams"], role="gw")
    d.link("tun", "page", sa="l", sb="r", both=True)
    d.link("sshd", "tun", sa="l", sb="r", both=True)
    d.link("gw", "sshd", sa="l", sb="r", both=True)
    d.link("eng", "gw", sa="l", sb="r", kind="control", both=True)
    return d


def vpn():
    d = Diagram(cols=5, rows=1, verdict="Good: encrypted and authenticated by the VPN; the gateway unchanged",
                verdict_kind="good", **GRID)
    d.block("page", 0, 0, "Page", ["a computer or", "a phone with", "the VPN client"], role="page")
    d.block("vpn", 1, 0, "VPN", ["encrypted, each", "device with", "its own key"], role="net")
    d.block("lan", 2, 0, "Private address", ["the measuring", "computer's on", "the VPN"], role="net")
    d.block("gw", 3, 0, "Gateway", ["pages, socket;", "its queue drops", "stale frames"], role="gw")
    d.block("eng", 4, 0, "Engine", ["the sound", "card's streams"], role="gw")
    d.link("vpn", "page", sa="l", sb="r", both=True)
    d.link("lan", "vpn", sa="l", sb="r", both=True)
    d.link("gw", "lan", sa="l", sb="r", both=True)
    d.link("eng", "gw", sa="l", sb="r", kind="control", both=True)
    return d


def tls():
    d = Diagram(cols=5, rows=2, verdict="Limited: a TLS library in both packages and a certificate browsers trust",
                verdict_kind="limited", **GRID)
    d.block("page", 0, 0, "Page", ["HTTPS and", "secure WebSocket,", "with a password"], role="page")
    d.block("net", 1, 0, "Network", ["encrypted"], role="net")
    d.block("gw", 2, 0, "Gateway", ["TLS and digest", "password; its", "queue as before"], role="gw")
    d.block("eng", 3, 0, "Engine", ["the sound", "card's streams"], role="gw")
    d.block("lib", 2, 1, "TLS library", ["built into", "the gateway", "and packaged"], role="limit")
    d.block("cert", 3, 1, "Certificate", ["self-signed, or", "from a local", "authority"], role="limit")
    d.link("net", "page", sa="l", sb="r", both=True)
    d.link("gw", "net", sa="l", sb="r", both=True)
    d.link("eng", "gw", sa="l", sb="r", kind="control", both=True)
    d.link("lib", "gw", sa="t", sb="b", kind="optional")
    d.link("cert", "lib", sa="l", sb="r", kind="optional")
    return d


def proxy():
    d = Diagram(cols=5, rows=2, verdict="Limited: a slow page's backlog sits in the proxy, beyond the gateway's queue",
                verdict_kind="limited", **GRID)
    d.block("page", 0, 0, "Page", ["HTTPS and", "secure WebSocket,", "with a password"], role="page")
    d.block("net", 1, 0, "Network", ["encrypted;", "slow or", "lossy at times"], role="net")
    d.block("px", 2, 0, "Reverse proxy", ["TLS, passwords,", "one address for", "several gateways"], role="front")
    d.block("gw", 3, 0, "Gateway", ["loopback only;", "its socket to", "the proxy drains"], role="gw")
    d.block("eng", 4, 0, "Engine", ["the sound", "card's streams"], role="gw")
    d.block("buf", 2, 1, "Proxy's buffers", ["and its socket", "to the page hold", "the backlog"], role="limit")
    d.link("net", "page", sa="l", sb="r", both=True)
    d.link("px", "net", sa="l", sb="r", both=True)
    d.link("gw", "px", sa="l", sb="r", both=True)
    d.link("eng", "gw", sa="l", sb="r", kind="control", both=True)
    d.link("px", "buf", sa="b", sb="t")
    return d


def digest():
    d = Diagram(cols=4, rows=2, verdict="Limited: the browser's own prompt, no sign-out; the WebSocket's challenge untried",
                verdict_kind="limited", **{**GRID, "legend_rows": 3})
    d.block("page", 0, 0, "Page", ["the browser's", "own sign-in", "prompt"], role="page")
    d.block("lan", 1, 0, "LAN", ["plain HTTP;", "a hash of the", "password"], role="net")
    d.block("gw", 2, 0, "Gateway", ["CivetWeb checks", "every request", "against a file"], role="gw")
    d.block("eng", 3, 0, "Engine", ["the sound", "card's streams"], role="gw")
    d.block("ws", 0, 1, "WebSocket", ["the page's, also", "challenged; the", "answer untried"], role="limit")
    d.block("file", 2, 1, "Password file", ["written by", "the gateway's", "option"], role="gw")
    d.link("lan", "page", sa="l", sb="r", both=True)
    d.link("gw", "lan", sa="l", sb="r", both=True)
    d.link("eng", "gw", sa="l", sb="r", kind="control", both=True)
    d.link("page", "ws", sa="b", sb="t", both=True)
    d.link("file", "gw", sa="t", sb="b", kind="optional")
    return d


def cookie():
    d = Diagram(cols=4, rows=2, verdict="Good: a sign-in page and a cookie the WebSocket carries; checked with its Origin",
                verdict_kind="good", **GRID)
    d.block("page", 0, 0, "Page", ["signed in once,", "a sign-out", "button"], role="page")
    d.block("lan", 1, 0, "LAN", ["plain HTTP;", "the password", "once, a cookie"], role="net")
    d.block("gw", 2, 0, "Gateway", ["its handler", "checks cookie", "and Origin"], role="gw")
    d.block("eng", 3, 0, "Engine", ["the sound", "card's streams"], role="gw")
    d.block("login", 0, 1, "Sign-in page", ["a password", "field, served", "by the gateway"], role="page")
    d.block("pw", 2, 1, "Password", ["chosen by the", "user, kept as", "a salted hash"], role="gw")
    d.link("lan", "page", sa="l", sb="r", both=True)
    d.link("gw", "lan", sa="l", sb="r", both=True)
    d.link("eng", "gw", sa="l", sb="r", kind="control", both=True)
    d.link("login", "page", sa="t", sb="b")
    d.link("pw", "gw", sa="t", sb="b", kind="optional")
    return d


def token():
    d = Diagram(cols=4, rows=2, verdict="Limited: a new address at every start unless the token is kept",
                verdict_kind="limited", **{**GRID, "legend_rows": 3})
    d.block("page", 0, 0, "Page", ["opened once at", "the address with", "the token"], role="page")
    d.block("lan", 1, 0, "LAN", ["plain HTTP;", "the token once,", "then a cookie"], role="net")
    d.block("gw", 2, 0, "Gateway", ["its handler", "checks cookie", "and Origin"], role="gw")
    d.block("eng", 3, 0, "Engine", ["the sound", "card's streams"], role="gw")
    d.block("start", 2, 1, "Start", ["prints the", "addresses with", "a new token"], role="limit")
    d.link("lan", "page", sa="l", sb="r", both=True)
    d.link("gw", "lan", sa="l", sb="r", both=True)
    d.link("eng", "gw", sa="l", sb="r", kind="control", both=True)
    d.link("start", "gw", sa="t", sb="b", kind="optional")
    return d


DIAGRAMS = {"framework_front_lan": lan, "framework_front_ssh": ssh, "framework_front_vpn": vpn,
            "framework_front_tls": tls, "framework_front_proxy": proxy, "framework_front_digest": digest,
            "framework_front_cookie": cookie, "framework_front_token": token}

if __name__ == "__main__":
    import sys
    names = sys.argv[1:] or list(DIAGRAMS)
    total = 0
    for name, build in ((n, DIAGRAMS[n]) for n in names):
        problems = build().save(FIG / name)
        total += len(problems)
        print("saved", name, "problems:", len(problems))
        for p in problems:
            print("  ", p)
    raise SystemExit(1 if total else 0)
