"""Plan Section 112: the announcement as built. The heading says it is built; Section 112.6 records the user's
choices; Section 112.7, appended at the plan's end (Section 112 is the last section), records what was built, what the
tests on the Windows computer and the Linux test computer found, the checks and what is open. No numbered items are
added. Run from the repository's
root."""
import sys
from pathlib import Path

PLAN = Path("notes/framework/framework_plan.md")

HEAD_OLD = "as LXI instruments announce theirs (planned)\n"
HEAD_NEW = "as LXI instruments announce theirs (the announcement built, Section 112.7)\n"

CHOICES_OLD = """5. *UPnP.* It can be left out, or added later through a socket of the program's own on port 1900, to be tried first,
   or through Windows's device host.
"""
CHOICES_NEW = CHOICES_OLD + """
The user decided the first four for the first build: the program announces itself by default, and `--no-mdns`
switches it off; the name is "soundcardlab on HOST", `--mdns-name` gives another, and the console prints the name
announced; the host name is the computer's own; and the service is `_http._tcp` alone. UPnP stays open. Section 112.7
records the build.
"""

AS_BUILT = """
### 112.7 The announcement as built: the system's responder on Windows and Linux, on by default

**What was built.** The gateway registers `_http._tcp` on its port, with the TXT entries `txtvers=1` and `path=/`,
with the system's own responder once its server listens, and withdraws it before the server stops
(`gateway/src/announce.h`; interfaces.md, Section 8.9). On Windows it calls `DnsServiceRegister` from `dnsapi.dll`,
loaded from the system folder when the gateway starts (`announce_win.cpp`); on Linux it uses Avahi's client library,
`libavahi-client.so.3`, loaded the same way, with Avahi's headers needed to build only (`announce_linux.cpp`). A
gateway built without the headers, or on a computer without Avahi or with a Windows that lacks the function, runs
unannounced and says why. The name is "soundcardlab on HOST", HOST the computer's own host name, cut to 63 bytes;
`--mdns-name` gives another of at most 63 bytes, without control characters, dots or backslashes, and refuses any
other with exit code 2 and the reason. `--no-mdns` switches the announcement off, and a gateway on this computer only
is not announced. With `--host` and one address, the service is announced on that address's interface. The console
prints every outcome on a line that begins with `mDNS:`: the name and the page's address at once, then the name
announced, a new name when the one asked for was taken, or why nothing was announced. The launcher, `start.ps1` and
`start.sh` pass both options on. The build switch `SCM_MDNS`, on by default, builds the gateway without the
announcement on every system when it is OFF (`cmake -DSCM_MDNS=OFF`), and on Linux a build without Avahi's headers
does the same; such a gateway says at its start that it was built so.

**What the tests found on Windows.** Five things came out that Microsoft's pages do not say (Section 112.3).

1. The DNS Client answers a query that asks for a unicast answer (RFC 6762, Section 5.4) and a standard query sent
   from port 5353, but a one-shot query from another port without that bit went unanswered, from this computer and
   from the Linux test computer alike, although RFC 6762, Section 6.7 has a responder answer it as well. The live
   check therefore asks for unicast answers (`scripts_archive/mdns/diag_mdns.py`).
2. A name that is taken becomes `NAME(1)`, a number in parentheses without a space, where Avahi gives `NAME #2` and
   LXI's example is `Vendor Instrument (2)` (Section 112.1). The gateway reports the name it got.
3. A renamed instance is withdrawn only by a deregistration that names it, with its port and its TXT entries. The
   first build withdrew under the name asked for, and `NAME(1)` went on answering after its gateway had ended, until it
   was withdrawn by hand (`scripts_archive/mdns/withdraw.py`; a try without the port and the TXT entries was refused
   with error 87). The gateway now keeps the instance the DNS Client returns and withdraws that one (commit c3d605c9).
4. A registration ends with its process: a gateway ended with `Stop-Process -Force` was no longer answered 3 s
   later. A crashed gateway therefore leaves no name behind.
5. The DNS Client's answer to a query for the service's SRV record carried the computer's IPv4 address for
   `HOST.local`, so the name the SRV record points to resolves through the same responder.

From the Linux test computer, the same queries found the Windows gateway's instance: the case of another computer on
the network.

**The checks.** `gateway/checks/announce_check.cpp` checks the names, their cut and their refusals, when the gateway
announces itself, the TXT entries, the instance's label in a full name and the console lines: 43 of 43 on Windows and
on Linux. `frontend/checks/mdns_live_check.py` starts gateways without an engine and finds them by mDNS queries: the
console's lines, the instance with its SRV port and TXT entries, its absence after the gateway's shutdown,
`--no-mdns`, `--local-only`, a refused name, the default name, two gateways that ask for one name, which get two, and
both names gone afterwards: 15 of 15 on Windows. It refuses to run while an engine runs, since its gateways would
attach to it and stop it at their end. The Windows build with MSVC at warning level 4 has no warnings; on Linux, built
without Avahi's headers, gcc's `-Wall -Wextra` gives none, `announce_check` passes 43 of 43, and the gateway says
`mDNS: not announced: this gateway was built without Avahi's headers (libavahi-client-dev), so it cannot announce
itself`.

**What the tests found on Linux.** On the Linux test computer, with `libavahi-client-dev` installed, the gateway
builds with gcc's `-Wall -Wextra` without warnings, `announce_check` passes 43 of 43 and `mdns_live_check.py` 15 of
15; Avahi gave the second of two gateways that asked for one name `NAME #2`. The Windows computer found a gateway on
the Linux computer by the same queries, and 3 s after that gateway was ended with `kill -9` it was no longer
answered: Avahi drops a client's services when the client's connection to the daemon ends. Built with
`-DSCM_MDNS=OFF`, the gateway builds without warnings on Linux and says `mDNS: not announced: this gateway was built
with mDNS switched off (SCM_MDNS=OFF)`; on Windows `announce_win.cpp` compiles with the switch off.

**What is open.** The last run of the live check on Windows came before the switch was added, which moved one
helper of `announce_win.cpp` and changed nothing in the registration; an engine started outside this build was then
running on the Windows computer and kept the check from running again, since it refuses to run beside an engine. Whether
Windows answers a name ending in `.local` other than the computer's own, which `DnsServiceRegister` takes as the
host name, was not tried, since the gateway uses the computer's own name. UPnP and `_lxi._tcp` stay open
(Section 112.6).
"""


def main():
    text = PLAN.read_text(encoding="utf-8")
    if "### 112.7 " in text:
        sys.exit("Section 112.7 exists already")
    for anchor in (HEAD_OLD, CHOICES_OLD):
        n = text.count(anchor)
        if n != 1:
            sys.exit(f"anchor found {n} times: {anchor[:60]!r}")
    i = text.index("\n## 112. ")
    if text.find("\n## ", i + 5) != -1:
        sys.exit("Section 112 is no longer the last section")
    text = text.replace(HEAD_OLD, HEAD_NEW).replace(CHOICES_OLD, CHOICES_NEW)
    text = text.rstrip("\n") + "\n" + AS_BUILT
    PLAN.write_text(text, encoding="utf-8", newline="\n")
    print("Section 112.7 written")


if __name__ == "__main__":
    main()
