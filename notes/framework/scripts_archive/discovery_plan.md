## 112. Announcing the program on the network: a name ending in .local and its services, as LXI instruments announce theirs (planned)

An instrument on a network is found by its name, without an address that someone must look up first. An LXI
instrument claims a name ending in `.local` with multicast DNS (mDNS) and announces its services with DNS service
discovery (DNS-SD), so that a VISA tool's search lists it and a browser opens it by that name. Section 50.6 left
discovery for later. This section reads what the LXI specification asks for, what the VISA tools look for and what
Windows and Linux already offer; it weighs four ways to announce the program, UPnP among them, and says what each
costs. Nothing of it is built.

### 112.1 An LXI instrument claims a name and announces at least two services

LXI made mDNS and DNS-SD mandatory in its version 1.3 of 2008; version 1.2 had them as future rules only [RC18,
revision history, pp. 10–12]. The current specification, revision 1.6.2, requires mDNS as RFC 6762 and RFC 6763 define
it [RC17, §10.3, p. 66]. The instrument claims a host name ending in `.local` and, when another device holds it, takes
the next free one by appending a number, `Instr-ABC-2` and then `Instr-ABC-3` [RC17, §10.3.1.1, p. 67]. All its
services carry one instance name, by default its description of manufacturer, type, model and serial number, which a
conflict turns into `Vendor Instrument (2)` [RC17, §10.4.2 to §10.4.2.3, p. 68, and §9.5.1, p. 62]. A name won in a
conflict is kept in non-volatile storage, with the name wanted beside it, so that the instrument returns to that name
once it is free [RC17, §10.7, p. 72]. mDNS is on by default, and there must be a way to switch it off [RC17, §10.5,
p. 72]. An LXI instrument also serves an identification document, an XML file at `/lxi/identification` with its
manufacturer, model, serial number and firmware revision [RC17, §10.2, p. 66; RC20, §23.10.7, p. 17], and paths that
begin with `lxi` are reserved for the uses the Consortium defines [RC17, §9.14, p. 65].

Two services are required, `_http._tcp` and `_lxi._tcp`, and the SCPI services are recommended where an instrument has
them (Table 287). Every service carries a TXT record of `key=value` entries: `txtvers` comes first, keys are printable
ASCII and their case is ignored, and keys that begin with `LXI` are the Consortium's [RC17, §10.4.3 to §10.4.3.9,
pp. 68–70]. The four keys after `txtvers` of `_lxi._tcp` are the first four fields of the instrument's answer to
`*IDN?` [RC17, §10.4.3, p. 69]. The registry of service names gives the ports [RC22].

*Table 287. The services an LXI instrument announces, and what the program could announce under each.*

| Service | Port in the registry [RC22] | TXT keys | What the program would offer under it | When the program could announce it |
|---|---|---|---|---|
| `_http._tcp`, required | 80; the program's own is 8765 | `txtvers`, `path` | The pages and the REST routes of Section 50.9 | Now |
| `_lxi._tcp`, required | None: a name only, announced with the web server's port | `txtvers`, `Manufacturer`, `Model`, `SerialNumber`, `FirmwareVersion` | The identification document and the instrument's services | With `/lxi/identification` served, and the question of the name settled (Section 112.6) |
| `_scpi-raw._tcp`, recommended | 5025 | As for `_lxi._tcp` | The SCPI socket of Section 50.5 | Once that socket is built |
| `_hislip._tcp`, required of an instrument with HiSLIP [RC19, §20.7, pp. 9–11] | 4880 | As for `_lxi._tcp` | HiSLIP (Section 50.6) | Once HiSLIP is built |
| `_vxi-11._tcp` | None; VXI-11 itself goes through the port mapper on port 111 | As for `_lxi._tcp`, with `Address` | Nothing: VXI-11 is not pursued (Section 50.6) | Never |

### 112.2 The VISA tools look for different services

What a VISA tool lists depends on the tool, and none of the tools read here lists an instrument by its web page alone.
PyVISA's back end written in Python, pyvisa-py 0.8.1, lists instruments found by VXI-11's broadcast and by
`_hislip._tcp`, which it browses with the `zeroconf` package; it lists no socket instruments, and it reads `_lxi._tcp`
only to find LeCroy's VICP instruments [RC29, `pyvisa_py/tcpip.py`, lines 89–90, 116–126, 429 on, 849–860 and
1093–1095]. Its unreleased main branch also browses `_scpi-raw._tcp` for socket instruments [RC29, pull request 623];
those show only with `list_resources('?*')`, since the default pattern lists `INSTR` resources alone, and the names it
gives carry the address found, not the name ending in `.local`. The library of lxi-tools browses `_lxi._tcp`,
`_vxi-11._tcp`, `_scpi-raw._tcp`, `_scpi-telnet._tcp` and `_hislip._tcp` [RC30]. NI-VISA has found LXI instruments that
announce themselves with mDNS since its version 4.4 on Windows [RC31], and Keysight's IO Libraries find instruments on
the same subnet that announce themselves with mDNS [RC32]; neither names the services it browses. A developer reported
in NI's forum that NI MAX listed a device that announced `_http._tcp` and `_lxi._tcp` and then read its
`/lxi/identification`; that is a forum report, not NI's documentation [RC31]. The program, once it announces itself,
would therefore be listed by lxi-tools under any service of Table 287, by pyvisa-py once it has HiSLIP or, from its next
release on, the SCPI socket, and by NI's and Keysight's tools probably only under `_lxi._tcp`, which was not confirmed.

### 112.3 Windows and Linux each run a responder that a program can register with

Windows has resolved and answered mDNS in its DNS Client service since Windows 10 version 1703 [RC26]. A program
registers a service with `DnsServiceRegister` (`windns.h`, `dnsapi.lib`, Windows 10): it gives the instance name, a
host name, addresses, the port and the TXT entries, built with `DnsServiceConstructInstance`; the call returns at once
and a callback reports the result; the registration ends when the program ends, and `DnsServiceDeRegister` ends it
earlier [RC25]. The DNS Client answers the queries, so the program opens no socket on UDP port 5353, and Windows's own
firewall rules for mDNS, which allow port 5353 to the DNS Client for the domain, private and public profiles, already
cover the answers [RC26]. On the Windows computer of the checks (Windows 11 Enterprise, build 26300) the six
rules are on, the inbound ones for the private and public profiles limited to the local subnet, and Apple's Bonjour
responder shares the port with the DNS Client. Microsoft documents three things nowhere that were looked for: whether
Windows answers for its own name, `COMPUTERNAME.local`; whether a host name other than the computer's gets address
answers; and whether `DnsServiceRegister` renames a service whose name is taken, as the Windows Runtime's
`DnssdServiceInstance` does by appending a number in parentheses [RC25]. An administrator can switch Windows's mDNS off
by the group policy "Configure multicast DNS (mDNS) protocol" (`EnableMDNS`), as a managed computer may have it.

A test between the two computers of the checks settles part of this. From the Linux test computer, the Windows
computer's name ending in `.local` resolved through nss-mdns to its address on the network. From the Windows
computer, the Linux computer's name resolved through the system's resolver (`getaddrinfo`), which browsers use, to
its IPv4 and IPv6 addresses, while PowerShell's `Resolve-DnsName` reported the same name as not existing. Apple's
Bonjour runs on the Windows computer beside the DNS Client, so the test does not tell which of the two answered
for the Windows computer's name; on a Windows computer without Bonjour that remains to be tried.

Linux has Avahi, a responder that publishes the computer's name and the services that programs register with it over
D-Bus, and nss-mdns, which resolves names ending in `.local` through it [RC27]. A program uses the client library
`libavahi-client` (LGPL 2.1 or later): it makes an entry group, adds its services with
`avahi_entry_group_add_service`, leaving the host name to the daemon, and commits the group; a conflict arrives as the
group's state `AVAHI_ENTRY_GROUP_COLLISION`, and `avahi_alternative_service_name` gives the next name, `Name #2`; and
`avahi_entry_group_add_address` adds a host name of the program's own [RC27]. Ubuntu 24.04's desktop installs Avahi and
nss-mdns; its server installs neither, and systemd-resolved's own mDNS is off there by default [RC28]. systemd-resolved
can publish services from `.dnssd` files, but only with its mDNS on, and on a desktop it then competes with Avahi
[RC28]. On the Linux test computer (Ubuntu 24.04.5) `avahi-daemon` 0.8 runs and is enabled, publishing the computer's
name; nss-mdns 0.15.1 is in the host lookup (`mdns4_minimal`); systemd-resolved's mDNS is off on every link; and the
client library `libavahi-client3` is installed while its headers, `libavahi-client-dev` in Ubuntu's archive, are not.
Table 288 sets the two systems side by side.

*Table 288. What Windows and Linux offer a program that announces itself.*

| | Windows 10 and 11 | Ubuntu 24.04 |
|---|---|---|
| Resolves other computers' `.local` names | Yes, since version 1703, unless a group policy switches it off | On the desktop, through nss-mdns and Avahi, for IPv4 with `mdns4_minimal`; not on the server |
| Answers for its own name | Not documented by Microsoft (see the test above) | Yes, wherever Avahi runs |
| The interface for a service | `DnsServiceRegister`, in `dnsapi.lib` | `libavahi-client`, or Avahi's D-Bus interface directly |
| Who answers on UDP port 5353 | The DNS Client service | `avahi-daemon` |
| A service name already taken | Not documented for this interface | Reported to the program, which takes the next name |
| What the computer needs | Windows 10 or later, whose mDNS firewall rules are there | `avahi-daemon`, there on a desktop; the library's headers to build the program |

### 112.4 Four ways to announce the program

The program can register with the system's own responder on each system (Figure 359), run a responder of its own
(Figure 360), announce itself to Windows's Network folder with UPnP (Figure 361), or announce nothing and rely on the
computer's own name (Figure 362).

**Registering with the system's own responder is recommended** (Figure 359). On Windows the gateway calls
`DnsServiceRegister`, on Linux `libavahi-client`; the system's responder answers and probes for the names, and on Linux
it reports a conflict to the program. The program needs no socket of its own on UDP port 5353 and on Windows no
firewall rule of its own, and nothing on the computer answers twice. Its limits are the systems' own: a Linux server
without Avahi announces nothing, and Windows's interface documents neither its answers for a host name of the
program's own nor its renaming.

![Figure 359](figures/framework_discovery_system.png)

*Figure 359. Registering with the system's own responder: the gateway registers its services with the DNS Client on
Windows or with Avahi on Linux when it starts, and withdraws them when it ends; the system's responder answers.
Recommended.*

**A responder of the program's own is limited** (Figure 360). One code would serve both systems, but a second
responder on a computer that runs one already shares UDP port 5353 with it: answers sent to one address reach only the
socket that bound the port first, so the program must not ask for such answers, and the two keep caches of their own
[RC23, §15.1 to §15.3]. RFC 6762 recommends one responder per computer, shared by every program, while allowing that one
embedded in a program usually works [RC23, §15.4]. The small libraries do not probe for their names or handle
conflicts: `mdns.h` (mjansson, public domain) has building blocks for queries, answers and announcements but no probing
[RC35], and Apple's `mDNSResponder`, a full responder, is heavy to embed. On Windows the program's own socket on UDP
port 5353 is not covered by the DNS Client's firewall rules, so Windows asks when the program first listens, and for a
user without administrator rights it makes a rule that blocks the program whatever the user answers [RC36].

![Figure 360](figures/framework_discovery_own.png)

*Figure 360. A responder of the program's own, one code for both systems, beside the system's responder on the same
port. Limited: two answerers for one computer, no probing in the small libraries, and on Windows a firewall prompt.*

**UPnP for Windows's Network folder is limited** (Figure 361). A UPnP device multicasts `NOTIFY` messages to
239.255.255.250 on port 1900, three for a root device, each valid for at least 1800 s and renewed before it expires;
it answers searches; and it serves a description with its type, name, manufacturer, model and identifier and,
recommended, the address of its page [RC33, §1.2.2, pp. 24–27, and §2.3, pp. 50–53]. Windows offers a device host for
it, `IUPnPRegistrar`, a COM interface whose caller must be able to act as the Local Service account [RC34]. A socket of
the program's own on port 1900, beside Windows's SSDP Discovery service, which binds that port on the computer's own
addresses, may also receive the searches; that was not tried. How Windows 10 and 11 show such a device in Explorer's
Network folder, and whether a double click opens its page, is not in Microsoft's current documentation. The VISA tools
of Section 112.2 do not read UPnP, so this design serves people at Windows computers only, at several times the work of
the recommended one.

![Figure 361](figures/framework_discovery_ssdp.png)

*Figure 361. UPnP's notices and a device description, for Windows Explorer's Network folder. Limited: VISA tools look
for mDNS services and find none here.*

**Announcing nothing is limited** (Figure 362). Where Avahi runs, the computer's own name resolves already, so
`http://HOST.local:8765/` opens the pages with no code, and on Windows the test above found the name answered with
Bonjour installed beside the DNS Client. No service is announced, so a person must know the port, and no VISA tool
lists the program.

![Figure 362](figures/framework_discovery_none.png)

*Figure 362. Nothing announced: the system's responder answers for the computer's own name, and a person types it with
the port. Limited: no service is listed, so VISA tools find nothing.*

### 112.5 The names, and how soon they are answered

An instance name is at most 63 bytes of UTF-8 and may hold any character but the control characters, spaces and dots
included; it should be one the user can change, but it must not need changing to work, and a default name should not
carry a MAC address or a serial number [RC24, §4.1.1]. LXI's default carries the serial number, which RFC 6763 advises
against (Section 112.1). A host name is a single label before `.local` [RC23, §3, p. 6]. Either name can be taken by
another device, after which the responder takes the next one (Section 112.1), and LXI keeps the name won for the next
start [RC17, §10.7, p. 72].

A responder claims its names before it announces them. It waits a random delay $t_\mathrm{d}$, spread evenly over 0
to 250 ms, sends three probes $\Delta_\mathrm{p} = 250$ ms apart, and announces when no conflicting answer has come
$\Delta_\mathrm{p}$ after the third [RC23, §8.1, p. 26]; it repeats the announcement at least once, 1 s later [RC23,
§8.3, p. 30]. The first announcement therefore follows the registration by

$$t_\mathrm{a} = t_\mathrm{d} + 3\,\Delta_\mathrm{p}, \qquad 0 \le t_\mathrm{d} \le 250\ \mathrm{ms}, \tag{469}$$

with $t_\mathrm{a}$ the time from the registration to the first announcement. For $t_\mathrm{d} = 0$,
$t_\mathrm{a} = 0 + 3 \times 250$ ms $= 750$ ms; for $t_\mathrm{d} = 250$ ms, $t_\mathrm{a} = 250 + 750$ ms
$= 1000$ ms. The program is announced 0.75 to 1.0 s after it registers. A conflict sends the responder back to probing
with the next name [RC23, §9], which takes as long again.

### 112.6 The work, and the choices it leaves

The recommended design is small in code; most of what an LXI instrument has besides it depends on servers that do not
exist yet. The work would be:

1. A small interface in the gateway, `announce.h`, with one source file for each system. `main.cpp` calls it once the
   server listens and the page's addresses are printed, and withdraws the services before `server_stop`. With
   `--local-only` nothing is announced, since nothing outside the computer can reach it; with `--host` and one address
   the announcement names that address alone.
2. On Windows, `DnsServiceConstructInstance`, `DnsServiceRegister` with a callback that logs the name registered or the
   failure, and `DnsServiceDeRegister` at the end, linked with `dnsapi.lib`: one file about the size of
   `net_addresses.cpp` (170 lines).
3. On Linux, `libavahi-client`, loaded when the gateway starts (`dlopen` of `libavahi-client.so.3`), so that a gateway
   on a computer without Avahi still starts and says why it announces nothing, naming Avahi, the failure and
   the fix, such as installing and starting `avahi-daemon`. Avahi's threaded poll runs
   the client's events on a thread of its own; on a conflict the gateway takes the next name and commits the group
   again. One file somewhat larger than the Windows one; building it needs `libavahi-client-dev` on the build
   computer, which the Linux test computer does not have yet.
4. A check program that browses with the same interfaces (`DnsServiceBrowse` on Windows, an Avahi service browser on
   Linux) and finds the gateway's service with its port and TXT keys, on both systems; and a section of
   interfaces.md, `BUILDING.md` and the Linux package's notes brought to it.

That announces `_http._tcp`, so that a browser opens the program by name and lxi-tools lists it. To be listed as an
instrument by the other VISA tools the program also needs the SCPI socket of Section 50.5 or HiSLIP, and to behave as
an LXI instrument it needs the identification document, a welcome page under `/lxi`, `_lxi._tcp` and the names kept
across starts, besides the question of the name.

**Whether an uncertified program may announce `_lxi._tcp` is not settled by any rule found.** The specification, the
Consortium's trademark and conformance policies, its interpretations and its web pages say nothing of DNS-SD service
types for uncertified devices [RC21]. Only certified products may use or display the LXI mark [RC21, Trademark
Policies, §2.2.2, p. 8]; the conformance policy has a process for complaints of illegitimate claims of conformance
[RC21, Conformance Policy, §2.5.1 to §2.5.5, pp. 8–11]; and the VISA tools present a device that announces `_lxi._tcp`
as an LXI instrument. Only the Consortium can say whether announcing it counts as such a claim.

The choices are the user's:

1. *Whether the program announces itself by default.* It can announce by default, with an option that switches it
   off, as LXI asks of an instrument [RC17, §10.5, p. 72], or only when an option asks for it. Announcing by default
   tells every device on the network the computer's name and that the program runs there, which the pages already
   offer to every device that knows the address (interfaces.md, Section 8.9). Announcing by default is recommended,
   since the gateway already listens on the network by default.
2. *The instance name.* It can be fixed, such as "Sound card lab on HOST", given by an option, or set in the gear's
   Settings dialog and kept with the settings. A fixed name needs nothing new; a name kept with the settings is what
   LXI asks for.
3. *The host name.* The program can use the computer's own name, for which the systems answer already, or a name of
   its own, such as `soundcardlab.local`, which Avahi publishes with `avahi_entry_group_add_address` and for which
   Windows's answers are not documented. The computer's own name is recommended, since it needs no record of the
   program's own.
4. *The services.* `_http._tcp` can be announced now, and `_scpi-raw._tcp` and `_hislip._tcp` as their servers are
   built. `_lxi._tcp`, with the identification document, waits for the Consortium's answer to the question above.
5. *UPnP.* It can be left out, or added later through a socket of the program's own on port 1900, to be tried first,
   or through Windows's device host.
