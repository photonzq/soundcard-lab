"""IPv6 listening, opt-in, in the documents: interfaces.md Section 8.9 (the addresses printed at start, and the wrong
"IPv4 only" bullet replaced by how IPv6 is asked for), plan Section 38.9, the gateway's README (options, CivetWeb), the
package READMEs, BUILDING.md, engine/README.md and frontend/README.md, and this archive's rows.

Each document has a function that takes its text and returns the edited text, so that a shared document can be edited
from its committed version as well as from the working copy (another session's unfinished edits stay out of the
commit). Run from the repository's root:

    python notes_ipv6.py            edits the working copies
    python notes_ipv6.py --blob P   prints the edited text of HEAD's version of P (for staging)
"""
import subprocess
import sys
from pathlib import Path


def replace_once(s, old, new, what):
    if s.count(old) != 1:
        raise SystemExit(f"{what}: expected one match, found {s.count(old)}: {old[:80]!r}")
    return s.replace(old, new)


def edit_interfaces(s):
    s = replace_once(s, """  address on it. `gateway/checks/net_addresses_check.cpp` checks these lines and that the list holds no loopback,
  link-local or repeated address.
- **IPv4 only.** CivetWeb listens on IPv4 for `0.0.0.0`; a page over IPv6 needs `--host` with an IPv6 address.
""", """  address on it. `gateway/checks/net_addresses_check.cpp` checks these lines and that the list holds no loopback,
  link-local or repeated address. With IPv6 on every interface (`--ipv6` or `--host ::`) the list goes on with this
  computer's global (2000::/3) and unique-local (fc00::/7) IPv6 addresses, in brackets: `http://[2001:db8::5]:8765/`.
  It leaves out the loopback `::1`, the link-local `fe80::` addresses, the temporary addresses that change daily
  (RFC 4941) and those that are deprecated or not yet usable. Linux reads them from `/proc/net/if_inet6`, whose flags
  mark the temporary, deprecated and tentative ones (`getifaddrs` gives no flags), and keeps those on interfaces
  `getifaddrs` lists as up; Windows lists them with `GetAdaptersAddresses`, leaving out tunnels (Teredo, 6to4), the
  addresses not in the preferred state and those it marks with a random suffix, its temporary ones. With
  `--local-only --ipv6` the gateway prints `open http://127.0.0.1:PORT/ or http://[::1]:PORT/ (this computer only)`,
  and with an IPv6 address in `--host` that address in brackets.
- **IPv6 only when asked.** Without an option the gateway listens on IPv4 alone, as it always did; IPv6 is opt-in, as
  the user decided. `--ipv6` adds it to the choice above: on every interface one socket takes IPv6 and IPv4 alike
  (CivetWeb's `+PORT`, with `IPV6_V6ONLY` off), and with `--local-only` the gateway listens on `::1` beside
  `127.0.0.1`, a socket for each. `--host` also takes an IPv6 address, with or without brackets: `::` (or `[::]`) is
  every interface on both families, as `--ipv6` is, and any other IPv6 address, `::1` or one of this computer's, is
  listened on over IPv6 alone. `--ipv6` with the address of one interface (an IPv4 address other than 127.0.0.1) is
  refused, since there is no IPv6 counterpart to add; so is a host with a comma or a space, which CivetWeb would read
  as a list. One header, `gateway/src/listen_address.h`, turns the two options into CivetWeb's listening addresses and
  into the page's address on this computer (`http://[::1]:PORT/` for `--host ::1`, `http://127.0.0.1:PORT/` for every
  interface), for the gateway and the launcher alike; CivetWeb is built with `USE_IPV6` for it
  (`gateway/CMakeLists.txt`). The launcher (`soundcardlab --ipv6`), `start.sh --ipv6` and `start.ps1 -IPv6` pass the
  option on. When the gateway cannot listen it ends with CivetWeb's own reason, such as an address this computer does
  not have, and with IPv6 asked for it adds that IPv6 needs the address on this computer and IPv6 switched on. A
  link-local address (`fe80::`) can be listened on with `--host`, but Chromium-based browsers, Edge and Chrome among
  them, take no zone index in a page's address, so the page is not opened there.
""", "interfaces.md 8.9")
    return s


def edit_plan(s):
    anchor = """engine printed `stopped` and the gateway logged `gateway stopped`, and nothing was ended outright
(`research_records/launcher_shutdown/package_check_linux.txt` and `package_check_windows.txt`).

## 39. Radio reception below about 100 kHz, an idea for later"""
    return replace_once(s, anchor, anchor.replace("\n\n## 39.", "\n\n" + SECTION_38_9 + "\n## 39."), "plan 38.9")


SECTION_38_9 = """### 38.9 The gateway listens on IPv6 when asked

The gateway could not listen on IPv6 at all, which a reading of the code showed. CivetWeb keeps every piece of its IPv6
code (reading an IPv6 listening address, `IPV6_V6ONLY`, binding an IPv6 socket, printing an IPv6 client) behind
`USE_IPV6`, and the gateway's build did not set it. The shipped gateways bore this out: the Linux package
0.1.0+c191abb, the Windows package and the shared `msvc-release` build held none of CivetWeb's IPv6 bind messages. Every
IPv6 `--host` failed: the gateway wrote `listening_ports` as `HOST:PORT`, so `::` became `:::8765`, `::1` became
`::1:8765` and `[::1]` became `[::1]:8765`, which CivetWeb without `USE_IPV6` refuses as invalid; the gateway then
ended with exit code 1. Interfaces Section 8.9 said that a page over IPv6 needed `--host` with an IPv6 address; that
was wrong and is corrected there. The pages needed nothing: they open their WebSocket at `ws://${location.host}/ws`,
and `location.host` carries the brackets of an IPv6 address.

The user asked for IPv6 support, opt-in, and chose all of the following:

- Both ways of asking: `--ipv6`, which adds IPv6 to the choice of interfaces, and an IPv6 address in `--host`.
- `--host ::` (and `--ipv6` on every interface) listens on IPv6 and IPv4 on one socket, so that asking for IPv6 loses
  nothing.
- The start lines list this computer's global and unique-local IPv6 addresses, without the loopback, link-local,
  temporary and deprecated ones.

What was built (interfaces Section 8.9 gives the rules in full):

- **CivetWeb with `USE_IPV6`** (`gateway/CMakeLists.txt`). The default listening address is written as before,
  `0.0.0.0:PORT` or `127.0.0.1:PORT`, and CivetWeb reads an IPv4 address first, so a gateway started without the option
  listens as it did.
- **One header for both programs**, `gateway/src/listen_address.h`. It turns `--host` and `--ipv6` into CivetWeb's
  listening addresses: `+PORT` for every interface on both families, `127.0.0.1:PORT,[::1]:PORT` for `--local-only
  --ipv6`, and `[ADDRESS]:PORT` for an IPv6 address. It refuses `--ipv6` with one IPv4 address, and a host with a
  comma or a space. It also gives the page's address on this computer, with an IPv6 address in brackets. The gateway
  and the launcher both include it, so the launcher refuses the same combinations before it starts a program, asks
  for the page where the gateway listens, and opens `http://[::1]:PORT/` for `--host ::1`.
- **CivetWeb's reason when the gateway cannot listen.** Its messages had gone nowhere (no `error_log_file`), so a
  failure said only "the server could not listen on …". The gateway now takes CivetWeb's first message during the
  start through its `log_message` callback. With IPv6 asked for, it adds that IPv6 needs the address on this computer
  and IPv6 switched on. On Windows CivetWeb printed a Winsock error's number with `strerror(errno)`, whose text belongs
  to another error (10049, WSAEADDRNOTAVAIL, came out as "No such file or directory"); the gateway replaces that text
  with Windows's own text for the number.
- **The IPv6 addresses printed at start** (`lan_ipv6_addresses` in `gateway/src/net_addresses.cpp`), for a gateway
  on every interface with IPv6. On Linux they are read from `/proc/net/if_inet6`, because `getifaddrs` gives no address
  flags; on Windows they come from `GetAdaptersAddresses`, as the IPv4 ones do.
- **The launcher's `--ipv6`, `start.sh --ipv6` and `start.ps1 -IPv6`** pass the option to the gateway; `start.sh`
  puts an IPv6 address in brackets in the page's address.
- **Checks.** `net_addresses_check` grew from 14 checks to 61. It now checks CivetWeb's listening address for each
  form of `--host` and `--ipv6`, the refusals, the page's address, which IPv6 addresses are listed (from text and from
  lines of `/proc/net/if_inet6` with their flags), the start lines with IPv6, and that this computer's own IPv6 list
  holds only global and unique-local addresses, none twice. Each package check has a new case: the launcher with
  `--local-only --ipv6`, the page asked for at `http://[::1]:PORT/` as well as at `127.0.0.1`, the gateway's line
  naming both addresses, then Shut down.

The Windows build of this change had 0 compiler warnings and passed every check that needs no sound card
(`net_addresses_check` 0 of 61 failed). On this Windows computer the list held 3 IPv6 addresses: a manual one, a
DHCPv6 one and the public address from router advertisement. Its fourth global address, the temporary one, was left
out; Windows marked it with a random suffix and the public one with a link-layer suffix. A live check started the
gateway without an engine on a port of its own and asked for the page at `127.0.0.1` and at `[::1]`
(`scripts_archive/ipv6_optin/ipv6_live.py`). The results:

- Without an option, with `--local-only` and with the default (every interface), the page answered at `127.0.0.1`
  and not at `[::1]`.
- With `--local-only --ipv6`, `--ipv6` and `--host ::`, it answered at both addresses.
- With `--host ::1` and `--host [::1]`, it answered at `[::1]` alone.
- Each run was stopped by `POST /shutdown` with exit code 0.
- `--host 2001:db8::5`, an address this computer does not have, ended the gateway with exit code 1 and CivetWeb's
  reason.
- `--host 192.168.1.20 --ipv6` was refused with exit code 2 before the server started.

All of these checks passed (`research_records/ipv6_optin/ipv6_live_windows.txt`, addresses masked).

The Windows package built from this change passed its check in full, 69 checks; it is named 0.1.0+f2e5416-dirty
because the working tree then also held another session's unfinished work, which this change does not touch. In the
new sixth case the launcher started with `--local-only --ipv6`. The page answered 200 at `http://[::1]:8899/` as well as
at `127.0.0.1`, and the gateway printed `open http://127.0.0.1:8899/ or http://[::1]:8899/ (this computer only)`.
`POST /shutdown` answered 200, and the launcher ended 4.5 s after its start with both programs stopped as on Ctrl+C
(`research_records/ipv6_optin/package_check_windows.txt`). A first run of the check stopped in its own helper,
`processes_named`: Windows PowerShell wrote the process paths to the pipe in the console's code page, in which the `ü`
of the unpacked folder's name is byte 0x81, and the helper read them as UTF-8. Earlier runs, started from a PowerShell
console, had passed. The helper now sets PowerShell's output to UTF-8 itself, so the check no longer depends on the
console that starts it.

The Linux side is built from the same code but was not built or run for this change, at the user's choice (Windows
only for now): the Linux package on the Linux test computer stays 0.1.0+c191abb, without IPv6. Not yet seen on Linux:
the dual-stack socket, the list read from `/proc/net/if_inet6` on a real interface, and the Linux package check's new
case. Not seen anywhere: a page opened over IPv6 from another computer (on this Windows computer the firewall blocks
the `msvc-release` gateway's inbound connections on public networks).
"""


def edit_gateway_readme(s):
    s = replace_once(s, """gateway [--local-only | --host 0.0.0.0] [--port 8765] [--fps 30] [--persist-rate 10] [--series-age 2]
        [--tcp-unsent 131072] [--web DIR] [--fftw-wisdom FILE|off]
""", """gateway [--local-only | --host 0.0.0.0] [--ipv6] [--port 8765] [--fps 30] [--persist-rate 10] [--series-age 2]
        [--tcp-unsent 131072] [--web DIR] [--fftw-wisdom FILE|off]
""", "gateway README usage")
    s = replace_once(s, """  (`notes/framework/interfaces.md`, Section 8.9). The gateway asks for no password, so every device on those networks
  can open the pages and control the instrument.
""", """  (`notes/framework/interfaces.md`, Section 8.9). The gateway asks for no password, so every device on those networks
  can open the pages and control the instrument. `--host` also takes an IPv6 address, with or without brackets: `::`
  is every interface on IPv6 and IPv4, and any other IPv6 address is listened on over IPv6 alone.
""", "gateway README --host")
    s = replace_once(s, """  On Windows, the first start of a gateway at a new path makes the firewall ask whether to let it through.
""", """  On Windows, the first start of a gateway at a new path makes the firewall ask whether to let it through.
- `--ipv6`: IPv6 as well as IPv4. Without it, or an IPv6 address in `--host`, the gateway listens on IPv4 alone. On
  every interface one socket takes both families; with `--local-only` the gateway listens on `::1` beside
  `127.0.0.1`. With one IPv4 address other than 127.0.0.1 it is refused: give that interface's IPv6 address with
  `--host` instead. On every interface the gateway then also prints this computer's global and unique-local IPv6
  addresses.
""", "gateway README --ipv6")
    s = replace_once(s, """`--tcp-unsent` to it. A newer CivetWeb needs the change made again.
""", """`--tcp-unsent` to it. A newer CivetWeb needs the change made again. CivetWeb is built with `USE_IPV6`, which builds in
its IPv6 listening; the gateway uses it only when asked (`--ipv6`, or an IPv6 address in `--host`;
`src/listen_address.h` writes CivetWeb's `listening_ports` from the two options).
""", "gateway README CivetWeb")
    return s


def edit_readme_package(s, program, width):
    line = f"{'  ' + program + ' --ipv6':<{width}}IPv6 as well as IPv4 (see below)\n"
    old_local = next(l for l in s.splitlines(keepends=True) if l.startswith(f"  {program} --local-only"))
    s = replace_once(s, old_local, old_local + line, f"{program} option list")
    s = replace_once(s, """  and open http://127.0.0.1:8765/ there.
""", """  and open http://127.0.0.1:8765/ there.

  The gateway listens on IPv4 alone unless asked. With --ipv6 it listens on IPv6 as well and prints this computer's
  IPv6 addresses beside the IPv4 ones (open one as http://[address]:8765/); --local-only --ipv6 adds
  http://[::1]:8765/. --host also takes an IPv6 address: --host :: is every interface on both, and any other IPv6
  address is listened on alone.
""", f"{program} IPv6 paragraph")
    return s


def edit_building(s):
    s = replace_once(s, """(`./start.sh --help` lists its options: `--shared`, `--port`, `--local-only`, `--host`, `--no-browser`, `--preset`,
`--engine-arg`). Each program can also be started by hand (`engine/README.md`, "Running the engine on Linux" and "The
gateway on Linux"). The page is `http://127.0.0.1:8765/` on the computer itself.
""", """(`./start.sh --help` lists its options: `--shared`, `--port`, `--local-only`, `--host`, `--ipv6`, `--no-browser`,
`--preset`, `--engine-arg`). Each program can also be started by hand (`engine/README.md`, "Running the engine on Linux"
and "The gateway on Linux"). The page is `http://127.0.0.1:8765/` on the computer itself.
""", "BUILDING start.sh options")
    s = replace_once(s, """firewall asks once whether to let a newly built gateway through; on Linux a firewall such as ufw may need the port
opened. The pages take the fonts of the computer whose browser shows them: on
""", """firewall asks once whether to let a newly built gateway through; on Linux a firewall such as ufw may need the port
opened. The gateway listens on IPv4 alone unless `--ipv6` (`start.ps1 -IPv6`) or an IPv6 address in `--host` asks for
IPv6 as well (`notes/framework/interfaces.md`, Section 8.9). The pages take the fonts of the computer whose browser
shows them: on
""", "BUILDING IPv6 sentence")
    return s


def edit_engine_readme(s):
    return replace_once(s, """`--port`, `--local-only`, `--host`, `--no-browser`, `--preset` (another preset build) and `--engine-arg ARG` (repeated)
work as for the package's launcher; `./start.sh --help` lists them.
""", """`--port`, `--local-only`, `--host`, `--ipv6`, `--no-browser`, `--preset` (another preset build) and `--engine-arg ARG`
(repeated) work as for the package's launcher; `./start.sh --help` lists them.
""", "engine README start.sh options")


def edit_frontend_readme(s):
    s = replace_once(s, """lists them: devices, buffer, level limit, ramp time), `-Port` the gateway's port, `-LocalOnly` keeps the page to this
computer (the gateway otherwise listens on every network interface and prints the page's addresses), and `-NoBrowser`
leaves the browser alone. An engine already running is used as it is.
""", """lists them: devices, buffer, level limit, ramp time), `-Port` the gateway's port, `-LocalOnly` keeps the page to this
computer (the gateway otherwise listens on every network interface and prints the page's addresses), `-IPv6` adds IPv6
to IPv4, and `-NoBrowser` leaves the browser alone. An engine already running is used as it is.
""", "frontend README start.ps1")
    s = replace_once(s, """(`notes/framework/interfaces.md`, Section 8.9); `--local-only` keeps it to this computer and `--host` sets one address,
`--port` the port and `--web` the folder of the pages (by default this folder's `web`). `recorder.exe`
""", """(`notes/framework/interfaces.md`, Section 8.9); `--local-only` keeps it to this computer, `--host` sets one address,
`--ipv6` adds IPv6 to IPv4, `--port` sets the port and `--web` the folder of the pages (by default this folder's
`web`). `recorder.exe`
""", "frontend README gateway options")
    return s


ROWS = """| `ipv6_optin/notes_ipv6.py` | IPv6 listening, opt-in, in the documents: interfaces Section 8.9 (the IPv6 addresses printed at start; the wrong "IPv4 only" bullet replaced by how IPv6 is asked for), plan Section 38.9, the gateway's README, the package READMEs, BUILDING.md, engine/README.md, frontend/README.md, these rows. A function per document, so a shared one is edited from its committed version too (`--blob PATH`). | Historical |
| `ipv6_optin/ipv6_live.py` | Live check of the gateway's IPv6 listening, with no engine, on a port of its own: the page asked for at 127.0.0.1 and [::1] without the option, with `--local-only`, `--local-only --ipv6`, `--ipv6`, `--host ::`, `--host ::1` and `[::1]`, each stopped by `POST /shutdown`; an IPv6 address the computer does not have (CivetWeb's reason, exit code 1); `--ipv6` with one IPv4 address (refused, exit code 2). Argument: the gateway program. | Check |
"""


def edit_archive_readme(s):
    anchor = next(l for l in s.splitlines(keepends=True) if l.startswith("| `launcher_shutdown/notes_shutdown_linux.py` |"))
    return replace_once(s, anchor, anchor + ROWS, "archive rows")


EDITS = {
    "notes/framework/interfaces.md": edit_interfaces,
    "notes/framework/framework_plan.md": edit_plan,
    "notes/framework/scripts_archive/README.md": edit_archive_readme,
    "gateway/README.md": edit_gateway_readme,
    "packaging/README-linux.txt": lambda s: edit_readme_package(s, "./soundcardlab", 40),
    "packaging/README-windows.txt": lambda s: edit_readme_package(s, "soundcardlab.exe", 42),
    "BUILDING.md": edit_building,
    "engine/README.md": edit_engine_readme,
    "frontend/README.md": edit_frontend_readme,
}


def edited(path, text):
    crlf = "\r\n" in text
    s = text.replace("\r\n", "\n")
    s = EDITS[path](s)
    return s.replace("\n", "\r\n") if crlf else s


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--blob":
        path = sys.argv[2]
        head = subprocess.run(["git", "show", f"HEAD:{path}"], capture_output=True, check=True).stdout.decode("utf-8")
        sys.stdout.buffer.write(edited(path, head).encode("utf-8"))
        return
    for path in EDITS:
        p = Path(path)
        raw = p.read_bytes().decode("utf-8")
        if path == "notes/framework/framework_plan.md" and "### 38.9 The gateway listens on IPv6" in raw:
            raise SystemExit("already done")
        p.write_bytes(edited(path, raw).encode("utf-8"))
        print("edited", path)


if __name__ == "__main__":
    main()
