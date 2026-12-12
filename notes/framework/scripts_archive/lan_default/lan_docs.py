"""The documents for the gateway on every network interface by default: interfaces.md (Section 8, new Section 8.9,
the recording panel, Section 27.5), framework_plan.md (Section 37.4 and its table, Section 38's launcher), BUILDING.md,
engine/README.md, gateway/README.md, frontend/README.md and the two package READMEs. Run from the repository's root."""
from pathlib import Path


def patch(path, pairs):
    p = Path(path); raw = p.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for o, n in pairs:
        assert s.count(o) == 1, (path, o[:80]); s = s.replace(o, n)
    p.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", path)


SECTION_89 = """### 8.9 Where the page is opened

The page is meant to be opened from other computers and phones as well as from the computer that runs the program, so
the gateway offers it on the network unless told not to.

- **Every network interface by default.** The gateway listens on `0.0.0.0`, on Windows and Linux alike, so another
  computer or a phone opens the page at this computer's network address with no option given. `--local-only`, the same
  as `--host 127.0.0.1`, keeps the page to this computer, and `--host ADDRESS` listens on one address. The setting is a
  command-line option only, kept for no later run, as the user decided. The launcher (`soundcardlab --local-only`),
  `start.sh --local-only` and `start.ps1 -LocalOnly` pass it on.
- **No password.** Every device on the networks this computer is on can open the pages and control the instrument,
  what it plays included. On a network that is not trusted, start with `--local-only` and reach the page from another
  computer through an SSH tunnel (`ssh -L 8765:127.0.0.1:8765 <user>@<machine>`, then `http://127.0.0.1:8765/` there).
- **The addresses printed at start.** Once it listens, the gateway prints `open http://127.0.0.1:PORT/ on this
  computer`, then `on the network:` followed by one address for each of this computer's IPv4 addresses, and a line that
  names the missing password and `--local-only`. The addresses are those of the interfaces that are up, without the
  loopback (127.0.0.0/8) and the link-local addresses (169.254.0.0/16) a computer gives itself when no network assigns
  one; Windows lists them with `GetAdaptersAddresses`, Linux with `getifaddrs` (`gateway/src/net_addresses.cpp`). With
  `--local-only` the gateway prints `open http://127.0.0.1:PORT/ (this computer only)`, and with one address the page's
  address on it. `gateway/checks/net_addresses_check.cpp` checks these lines and that the list holds no loopback,
  link-local or repeated address.
- **IPv4 only.** CivetWeb listens on IPv4 for `0.0.0.0`; a page over IPv6 needs `--host` with an IPv6 address.
- **Firewalls.** On Windows, the first start of a gateway program at a new path makes Windows's firewall ask whether to
  let it through; the page on this computer works either way. On Linux a firewall such as ufw or firewalld may need
  the port opened. The checks start the gateway and the package's launcher with `--local-only`, so a run of the checks
  asks nothing (`frontend/checks/gateway_cmd.py`, `packaging/package_check_windows.py`, `package_check_linux.py`).

"""

patch("notes/framework/interfaces.md", [
("""over one WebSocket. It listens on 127.0.0.1 unless told otherwise:
`gateway.exe [--host 127.0.0.1] [--port 8765] [--fps 30] [--persist-rate 10] [--web DIR]`, with `recorder.exe`""",
 """over one WebSocket. It listens on every network interface unless told otherwise (Section 8.9):
`gateway.exe [--local-only | --host 0.0.0.0] [--port 8765] [--fps 30] [--persist-rate 10] [--web DIR]`, with `recorder.exe`"""),
("""## 9. Colours and fonts of the page
""", SECTION_89 + """## 9. Colours and fonts of the page
"""),
("""The panel keeps its own WebSocket and reads only `state`, so any page can hold it. The gateway listens on 127.0.0.1
only (Section 8); the page's settings""",
 """The panel keeps its own WebSocket and reads only `state`, so any page can hold it. Any device that opens the page can
use it, since the gateway listens on the network unless started with `--local-only` (Section 8.9); the page's settings"""),
("""- `--host <address>` sets the address the gateway listens on, 127.0.0.1 by default. With `0.0.0.0` it listens on every
  network interface, and every device on that network can open the pages and control the instrument: the gateway asks
  for no password.""",
 """- The gateway listens on every network interface by default, as on Windows, and `--local-only` keeps it to the machine
  itself (Section 8.9): every device on the network can open the pages and control the instrument, since the gateway
  asks for no password."""),
])

patch("notes/framework/framework_plan.md", [
("""The pages are opened from another device. The user chose a listening address as an option, `--host`: the default stays
the machine itself (127.0.0.1), and `--host 0.0.0.0` listens on every network interface. The gateway asks for no
password, so with that option every device on the network can open the pages and control the instrument; it belongs on
a trusted network only.""",
 """The pages are opened from another device. The gateway listens on every network interface by default, as the user
decided, and `--local-only`, a command-line option kept for no later run, keeps it to the machine itself; at start it
prints the addresses where the page is opened (interfaces.md, Section 8.9). The gateway asks for no password, so every
device on the network can open the pages and control the instrument; on a network that is not trusted it is started with
`--local-only` and reached through an SSH tunnel."""),
("""| Opening the pages | `--host`, listening on the machine itself by default and on the network when asked. Decided | No password: with `--host 0.0.0.0` every device on the network can control the instrument |""",
 """| Opening the pages | Every network interface by default, `--local-only` (a command-line option) for the machine itself; the addresses printed at start. Decided | No password: unless started with `--local-only`, every device on the network can control the instrument |
| | `--host`, listening on the machine itself by default and on the network when asked. As built first | Safe by default; another computer needs the option or a tunnel |"""),
("""default browser. Its options are those of `start.ps1`: `--port`, `--host`, `--shared`, `--no-browser`, and""",
 """default browser. Its options are those of `start.ps1`: `--port`, `--local-only`, `--host`, `--shared`, `--no-browser`, and"""),
])

patch("BUILDING.md", [
("""(`./start.sh --help` lists its options: `--shared`, `--port`, `--host`, `--no-browser`, `--preset`, `--engine-arg`).
Each program can also be started by hand (`engine/README.md`, "Running the engine on Linux" and "The gateway on
Linux"). The page is `http://127.0.0.1:8765/`.

The gateway listens on 127.0.0.1 unless `--host` says otherwise. With `--host 0.0.0.0` every device on the network can
open the pages and control the instrument: the gateway asks for no password. Use it on a trusted network only, or reach
a gateway on 127.0.0.1 from another computer through an SSH tunnel (`ssh -L 8765:127.0.0.1:8765 <user>@<machine>`,
then open `http://127.0.0.1:8765/` there). The pages then take""",
 """(`./start.sh --help` lists its options: `--shared`, `--port`, `--local-only`, `--host`, `--no-browser`, `--preset`,
`--engine-arg`). Each program can also be started by hand (`engine/README.md`, "Running the engine on Linux" and "The
gateway on Linux"). The page is `http://127.0.0.1:8765/` on the computer itself.

The gateway listens on every network interface and prints at start the addresses where the page is opened, so another
computer or a phone opens it at `http://<this computer's address>:8765/`. It asks for no password: every device on those
networks can open the pages and control the instrument. On a network you do not trust, start with `--local-only`
(`start.ps1 -LocalOnly`), which keeps the gateway on 127.0.0.1, and reach it from another computer through an SSH
tunnel (`ssh -L 8765:127.0.0.1:8765 <user>@<machine>`, then open `http://127.0.0.1:8765/` there). On Windows the
firewall asks once whether to let a newly built gateway through; on Linux a firewall such as ufw may need the port
opened. The pages take"""),
])

patch("engine/README.md", [
("""opened from another computer (over an SSH tunnel or with `--host`), the pages take that computer's fonts, Cambria Math""",
 """opened from another computer (at the machine's network address or over an SSH tunnel), the pages take that computer's fonts, Cambria Math"""),
("""`--port`, `--host`, `--no-browser`, `--preset` (another preset build) and `--engine-arg ARG` (repeated) work as for the
package's launcher; `./start.sh --help` lists them.""",
 """`--port`, `--local-only`, `--host`, `--no-browser`, `--preset` (another preset build) and `--engine-arg ARG` (repeated)
work as for the package's launcher; `./start.sh --help` lists them."""),
("""It listens on the machine itself (127.0.0.1, port 8765). To open the pages from another computer on the network, add
`--host 0.0.0.0`; the gateway asks for no password, so then every device on that network can control the instrument,
and the option belongs on a trusted network only. Without that option, an SSH tunnel reaches it from another computer
(`ssh -L 8765:127.0.0.1:8765 <user>@<machine>`, then open `http://127.0.0.1:8765/` there).""",
 """It listens on every network interface (port 8765) and prints at start the addresses where the page is opened, so
another computer opens it at `http://<the machine's address>:8765/`. The gateway asks for no password, so every device
on that network can control the instrument. `--local-only` keeps it to the machine itself (127.0.0.1); an SSH tunnel
then reaches it from another computer (`ssh -L 8765:127.0.0.1:8765 <user>@<machine>`, then open
`http://127.0.0.1:8765/` there). A firewall such as ufw or firewalld may need the port opened."""),
])

patch("gateway/README.md", [
("""gateway [--host 127.0.0.1] [--port 8765] [--fps 30] [--persist-rate 10] [--web DIR]
```

- `--host`: the address the gateway listens on, 127.0.0.1 by default (this computer only). With `0.0.0.0` every device
  on the network can open the pages and control the instrument: the gateway asks for no password, so use it on a
  trusted network only, or reach a gateway on 127.0.0.1 through an SSH tunnel
  (`ssh -L 8765:127.0.0.1:8765 <user>@<machine>`, then open `http://127.0.0.1:8765/`).""",
 """gateway [--local-only | --host 0.0.0.0] [--port 8765] [--fps 30] [--persist-rate 10] [--web DIR]
```

- `--host`: the address the gateway listens on, `0.0.0.0` by default: every network interface, so other computers and
  phones open the page at this computer's network address, which the gateway prints at start
  (`notes/framework/interfaces.md`, Section 8.9). The gateway asks for no password, so every device on those networks
  can open the pages and control the instrument.
- `--local-only`: the same as `--host 127.0.0.1`, the page on this computer only. Reach such a gateway from another
  computer through an SSH tunnel (`ssh -L 8765:127.0.0.1:8765 <user>@<machine>`, then open `http://127.0.0.1:8765/`).
  On Windows, the first start of a gateway at a new path makes the firewall ask whether to let it through."""),
])

patch("frontend/README.md", [
("""lists them: devices, buffer, level limit, ramp time), `-Port` the gateway's port, and `-NoBrowser` leaves the browser
alone.""",
 """lists them: devices, buffer, level limit, ramp time), `-Port` the gateway's port, `-LocalOnly` keeps the page to this
computer (the gateway otherwise listens on every network interface and prints the page's addresses), and `-NoBrowser`
leaves the browser alone."""),
("""The gateway listens on 127.0.0.1 by default; `--host` sets another address (`0.0.0.0`: every network interface, with
no password), `--port` the port""",
 """The gateway listens on every network interface by default, with no password, and prints the page's addresses at start
(`notes/framework/interfaces.md`, Section 8.9); `--local-only` keeps it to this computer and `--host` sets one address,
`--port` the port"""),
("""With the engine and the gateway running on another computer, reached over a cable or Wi-Fi: start them there, the
gateway with `--host` set to that computer's address on the network you trust, then point the profiler at it.""",
 """With the engine and the gateway running on another computer, reached over a cable or Wi-Fi: start them there (the
gateway listens on every network interface by default; `--host` sets the address on the network you trust), then point
the profiler at it."""),
("""needs psutil). The gateway asks for no password: on a network you do not trust, leave it on 127.0.0.1 and reach it
through an SSH tunnel""",
 """needs psutil). The gateway asks for no password: on a network you do not trust, start it with `--local-only` and reach
it through an SSH tunnel"""),
("""~/soundcard-gateway-build/linux-release/gateway --host ADDRESS --port 8765 &""",
 """~/soundcard-gateway-build/linux-release/gateway --port 8765 &"""),
])

patch("packaging/README-windows.txt", [
("""  both write their messages, and opens the page (http://127.0.0.1:8765/) in the default browser.""",
 """  both write their messages, and opens the page (http://127.0.0.1:8765/) in the default browser. Other computers and
  phones on the network can open it too (see below)."""),
("""  soundcardlab.exe --host 0.0.0.0         the page open to other devices on the network (see below)""",
 """  soundcardlab.exe --local-only           the page on this computer only (see below)"""),
("""  soundcardlab.exe --host 0.0.0.0 lets other computers and phones on the network open the page at
  http://<this computer's address>:8765/; Windows then asks once whether to let the gateway through its firewall.
  The gateway asks for no password, so everyone on that network can then control the instrument and what it plays:
  use it on a trusted network only. Where this computer runs an SSH server, a tunnel is safer and needs no --host:
  on the other computer run""",
 """  Other computers and phones on the network open the page at http://<this computer's address>:8765/; the gateway
  prints these addresses when it starts, and Windows asks once whether to let the gateway through its firewall.
  The gateway asks for no password, so everyone on that network can control the instrument and what it plays. On a
  network you do not trust, start with --local-only, which keeps the page to this computer. Where this computer runs
  an SSH server, a tunnel then reaches it from another computer: on the other computer run"""),
])

patch("packaging/README-linux.txt", [
("""  the page (http://127.0.0.1:8765/) in the default browser through xdg-open.""",
 """  the page (http://127.0.0.1:8765/) in the default browser through xdg-open. Other computers and phones on the
  network can open it too (see below)."""),
("""  ./soundcardlab --host 0.0.0.0         the page open to other devices on the network (see below)""",
 """  ./soundcardlab --local-only           the page on this computer only (see below)"""),
("""  With --host 0.0.0.0 other computers and phones on the network open the page at
  http://<this computer's address>:8765/ (a firewall may need port 8765 opened). The gateway asks for no password, so
  everyone on that network can then control the instrument and what it plays: use it on a trusted network only. An
  SSH tunnel is safer and needs no --host: on the other computer run""",
 """  Other computers and phones on the network open the page at http://<this computer's address>:8765/; the gateway
  prints these addresses when it starts (a firewall such as ufw may need port 8765 opened). The gateway asks for no
  password, so everyone on that network can control the instrument and what it plays. On a network you do not trust,
  start with --local-only, which keeps the page to this computer, and reach it through an SSH tunnel: on the other
  computer run"""),
])
