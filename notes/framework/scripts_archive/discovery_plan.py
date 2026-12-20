"""Plan Section 112: announcing the program on the network (mDNS and DNS-SD as LXI instruments use them, the VISA tools'
searches, Windows's and Linux's responders, four designs, the names and Eq. 469, the work and the choices; Tables 287
and 288, Figures 359 to 362, numbered after Section 111.16's Eqs. 467 and 468, Table 286 and Figure 358). Appends
the section's text, `discovery_plan.md`, at the plan's end; puts references RC14 to RC16 after RC13 and adds RC17 to
RC36; points Section 50.6's sentence on discovery to the new section. Anchored edits; each anchor must occur exactly
once, and Section 112 must not exist yet. Run from the repository's root."""
import sys
from pathlib import Path

PLAN = Path("notes/framework/framework_plan.md")
TEXT = Path("notes/framework/scripts_archive/discovery_plan.md")

RC14_16 = """- [RC14] W3C, Secure Contexts, Editor's Draft of 10 November 2023, §3.1 "Is origin potentially trustworthy?" (127.0.0.0/8
  and ::1/128 are potentially trustworthy; no rule makes a private network address so).
  https://w3c.github.io/webappsec-secure-contexts/ (read 18 December 2026)
- [RC15] W3C, Mixed Content Level 2, First Public Working Draft of 14 October 2020, §2 (a potentially trustworthy URL
  is a priori authenticated) and §4.4 "Should fetching request be blocked as mixed content?" (a request from a secure
  page to any other plain-HTTP URL is blocked). https://w3c.github.io/webappsec-mixed-content/level2.html
  (read 18 December 2026)
- [RC16] Chrome for Developers, blog post on Local Network Access, 9 June 2025, updated 29 September 2025 (a public
  site's requests to the local network or the loopback need the user's permission, the prompt launching
  in Chrome 142; such requests to a private address given as a number are exempt from mixed-content checks; it
  replaces Private Network Access). https://developer.chrome.com/blog/local-network-access (read 18 December 2026)
"""

RC13_END = """- [RC13] Atmelfan, lxi-rs, README (Rust; GPL-3.0, core crates MIT and Apache 2.0; HiSLIP v2.0 among its standards;
  example services per protocol). https://github.com/atmelfan/lxi-rs (read 18 December 2026)
"""

NEW_REFS = """- [RC17] LXI Consortium, LXI Device Specification 2023, Revision 1.6.2 (4 April 2026): §9.5.1, p. 62 (the default
  description); §9.14, p. 65 (paths beginning with "lxi" reserved); §10.2 and §10.3, p. 66 (the identification
  document; mDNS as RFC 6762 and 6763 define it); §10.3.1.1, p. 67 (a host name taken: a number appended); §10.4.2 to
  §10.4.2.3, p. 68 (one instance name for all services, its default, "(2)" on a conflict); §10.4.3 to §10.4.3.9,
  pp. 68–70 (the required services `_http._tcp` and `_lxi._tcp` and their TXT keys, the table on p. 69; the TXT rules);
  §10.4.3.10, pp. 70–71 (`_scpi-raw._tcp` and `_scpi-telnet._tcp` recommended); §10.5 and §10.7, p. 72 (mDNS on by
  default with a switch; names won in a conflict kept).
  https://lxistandard.org/wp-content/uploads/2026/06/LXI_Device_Specification_1.6.2_2026-04-02.pdf (read 20 December 2026)
- [RC18] LXI Consortium, LXI Device Specification 2011, Revision 1.4 (18 May 2011), revision history, pp. 10–12 (mDNS and
  DNS-SD future rules in 1.2, rules from 1.3 of 8 September 2008).
  https://lxistandard.org/wp-content/uploads/2025/10/LXI_Device_Specification_1.4_2011-05-18.pdf (read 20 December 2026)
- [RC19] LXI Consortium, LXI HiSLIP Extended Function, Revision 1.4 (10 September 2025), §20.7.1 to §20.7.6, pp. 9–11
  (`_hislip._tcp` announced by an instrument with HiSLIP, under the same instance name, with the keys of `_lxi._tcp`
  and the HiSLIP port). https://lxistandard.org/wp-content/uploads/2025/10/LXI_HiSLIP_Extended_Function_1.4_2025-09-10.pdf
  (read 20 December 2026)
- [RC20] LXI Consortium, LXI API Extended Function, Revision 1.1 (10 March 2025), §23.10.7, p. 17 (`GET
  /lxi/identification`, the identification schema, `text/xml`, no authentication).
  https://lxistandard.org/wp-content/uploads/2025/10/LXI_API_Extended_Function_1.1_2025-03-10.pdf (read 20 December 2026)
- [RC21] LXI Consortium, Trademark, Patent and Licensing Policies, Revision 1.0 (31 August 2016), §2.2.2, p. 8 (only
  certified products use or display the mark); Policy for Certifying Conformance to LXI Consortium Standards, V1.6
  Revision 2.4 (28 June 2026), §2.5.1 to §2.5.5, pp. 8–11 (complaints of illegitimate claims of conformance); and the
  Interpretations and Clarifications for LXI 1.6.1 (16 February 2025), the Guide to LXI Documentation 1.6 and the
  conformance, FAQ and protocols pages, none of which mentions DNS-SD service types for uncertified devices.
  https://lxistandard.org/specifcation-library/ (the site's spelling; read 20 December 2026)
- [RC22] IANA, Service Name and Transport Protocol Port Number Registry, updated 18 December 2026 (`http` 80; `lxi`
  without a port; `scpi-raw` 5025; `scpi-telnet` 5024; `hislip` 4880; `vxi-11` without a port).
  https://www.iana.org/assignments/service-names-port-numbers/service-names-port-numbers.xhtml (read 20 December 2026)
- [RC23] S. Cheshire and M. Krochmal, RFC 6762, Multicast DNS, February 2013: §3, p. 6 (names of one label before
  `.local`); §8.1, p. 26 (a random delay of 0 to 250 ms, three probes 250 ms apart); §8.3, p. 30 (announcements at least
  twice, 1 s apart); §9 (conflicts); §15.1 to §15.4 (several responders on one computer; one shared responder
  recommended). https://www.rfc-editor.org/rfc/rfc6762
- [RC24] S. Cheshire and M. Krochmal, RFC 6763, DNS-Based Service Discovery, February 2013: §4.1.1 (instance names: at
  most 63 bytes of UTF-8, changeable but not needing a change, no MAC address or serial number in a default); §6 (TXT
  records). https://www.rfc-editor.org/rfc/rfc6763
- [RC25] Microsoft, Win32 API reference, `windns.h`: `DnsServiceRegister` (Windows 10, desktop programs; `dnsapi.lib`;
  asynchronous; the registration tied to the program's lifetime), `DNS_SERVICE_REGISTER_REQUEST`,
  `DNS_SERVICE_INSTANCE`, `DnsServiceConstructInstance`, `DnsServiceDeRegister` and `DnsServiceBrowse`; and the
  Windows Runtime's `DnssdServiceInstance` (a name collision resolved by a number in parentheses).
  https://learn.microsoft.com/en-us/windows/win32/api/windns/nf-windns-dnsserviceregister and the pages it links;
  https://learn.microsoft.com/en-us/uwp/api/windows.networking.servicediscovery.dnssd.dnssdserviceinstance
  (read 20 December 2026)
- [RC26] Microsoft Networking Blog, "mDNS in the Enterprise", 4 April 2022, updated 9 November 2023 (mDNS in Windows
  since Windows 10 version 1703; several resolvers sharing UDP port 5353; the inbound "mDNS (UDP-In)" rules for the
  domain, private and public profiles). https://techcommunity.microsoft.com/blog/networkingblog/mdns-in-the-enterprise/3275777
  (read 20 December 2026)
- [RC27] Avahi: `avahi-client/publish.h` (entry groups, `avahi_entry_group_add_service`, `avahi_entry_group_add_address`,
  `AVAHI_ENTRY_GROUP_COLLISION`), `avahi-common/alternative.h` and `examples/client-publish-service.c`, LGPL 2.1 or
  later, https://github.com/avahi/avahi; nss-mdns, README (resolution through a running Avahi),
  https://github.com/lathiat/nss-mdns (read 20 December 2026)
- [RC28] Ubuntu 24.04: packages `ubuntu-desktop-minimal` 1.539 (recommends `avahi-daemon` and `libnss-mdns`),
  `ubuntu-server` 1.539 and `libavahi-client-dev`, https://packages.ubuntu.com/noble/; Launchpad bug 2038894
  (systemd-resolved's mDNS off by default), https://bugs.launchpad.net/cloud-images/+bug/2038894; the manual pages
  resolved.conf(5) and systemd.dnssd(5), https://manpages.ubuntu.com/manpages/noble/ (read 20 December 2026)
- [RC29] pyvisa-py 0.8.1, `pyvisa_py/tcpip.py`, lines 89–90, 116–126, 429 on, 849–860 and 1093–1095,
  https://github.com/pyvisa/pyvisa-py/blob/0.8.1/pyvisa_py/tcpip.py; its main branch, pull request 623 "List resources
  return socket" (19 August 2026). (read 20 December 2026)
- [RC30] lxi-tools, liblxi, `src/avahi.c`, lines 197–205 (the service types it browses). https://github.com/lxi-tools/liblxi
  (read 20 December 2026)
- [RC31] NI, NI-VISA 17.5 readme (LXI devices that support mDNS and DNS-SD detected automatically since NI-VISA 4.4 on
  Windows), https://ni.com/pdf/manuals/374899g.html; NI forum, 2017 thread on LXI mDNS and DNS-SD discovery in NI MAX
  (a user's report), https://forums.ni.com/t5/Instrument-Control-GPIB-Serial/LXI-mDNS-DNS-SD-implemntation-vs-VXI-11-for-its-discovery-in-NI/td-p/3636539
  (read 20 December 2026)
- [RC32] Keysight, IO Libraries Suite help, "Instrument Discovery and Identification on Specific Interface Types" and
  "viFindRsrc and the Instrument Discovery Service".
  https://helpfiles.keysight.com/IO_Libraries_Suite/English/IOLS_Windows/IOLS/Content/Conceptual_Topics/InstrumentDiscoveryAndIdentificationOnSpecificInterfaceTypes.htm
  (read 20 December 2026)
- [RC33] Open Connectivity Foundation, UPnP Device Architecture 2.0, 17 April 2020: §1.2.2, pp. 24–27 (`NOTIFY` with
  `ssdp:alive`, at least 1800 s); §2.3, pp. 50–53 (the device description and `presentationURL`).
- [RC34] Microsoft, Win32 API reference, `IUPnPRegistrar` (`upnphost.h`) and `RegisterRunningDevice` (the caller must be
  able to act as the Local Service account). https://learn.microsoft.com/en-us/windows/win32/api/upnphost/nn-upnphost-iupnpregistrar
  (read 20 December 2026)
- [RC35] mjansson, mdns, README and `mdns.h` (public domain under the Unlicense; queries, answers and announcements, no
  probing; release 1.4.3 of 11 June 2023). https://github.com/mjansson/mdns (read 20 December 2026)
- [RC36] Microsoft, "Windows Firewall rules", updated 8 October 2026 (the prompt when a program first listens; block
  rules for a user without administrator rights).
  https://learn.microsoft.com/en-us/windows/security/operating-system-security/network-security/windows-firewall/rules
  (read 20 December 2026)
"""

DISC_OLD = """resource of its own on the remote layer, not an SCPI query. Discovery by multicast DNS (port 5353, which the LXI Consortium
lists for service discovery [RC6]) would let VISA find the program on the network; the service names to announce were
not confirmed in this reading.
"""
DISC_NEW = """resource of its own on the remote layer, not an SCPI query. Discovery by multicast DNS (port 5353, which the LXI Consortium
lists for service discovery [RC6]) would let VISA find the program on the network; Section 112 gives the services an
LXI instrument announces and the ways the program could announce its own.
"""


def main():
    text = PLAN.read_text(encoding="utf-8")
    if "\n## 112. " in text:
        sys.exit("Section 112 exists already")
    for anchor in (RC14_16, RC13_END, DISC_OLD):
        n = text.count(anchor)
        if n != 1:
            sys.exit(f"anchor found {n} times: {anchor[:70]!r}")
    text = text.replace(RC14_16, "")
    text = text.replace(RC13_END, RC13_END + RC14_16 + NEW_REFS)
    text = text.replace(DISC_OLD, DISC_NEW)
    section = TEXT.read_text(encoding="utf-8")
    text = text.rstrip("\n") + "\n\n" + section.rstrip("\n") + "\n"
    PLAN.write_text(text, encoding="utf-8", newline="")
    print("Section 112 written")


if __name__ == "__main__":
    main()
