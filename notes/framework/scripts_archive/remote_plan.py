"""framework_plan.md: Section 50, control by programs (planned): the gateway's ways in, one remote layer under a REST
and an SCPI front end, the alternatives, HiSLIP, VXI-11 and LXI; Eqs. 172-173, Figures 130-134, Tables 92-95,
references RC1-RC10. Argument: the section's text file. Run from the repository's root."""
import sys
from pathlib import Path
text = Path(sys.argv[1]).read_text(encoding="utf-8").rstrip("\n") + "\n"
p = Path("notes/framework/framework_plan.md"); raw = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in raw else "\n"; s = raw.replace("\r\n", "\n")
o = "\n## References\n"
assert s.count(o) == 1
s = s.replace(o, "\n" + text + o)
refs = """- [RC1] QuantAsylum, "QA40x API", GitHub wiki of the QA402 repository, last edited 3 September 2021 (port 9402 on
  localhost; `/Status/Version`, `/Settings/...`, `POST /Acquisition`, `/Data/Time/Input` with base64 doubles; the timing
  log). https://github.com/QuantAsylum/QA402/wiki/QA40x-API (read 12 December 2026)
- [RC2] J. Mulcahy, REW help, "API" (port 4735 at localhost, not reachable from other machines; Swagger UI and
  `/doc.json`, `/doc.yaml`; blocking mode; subscriptions and result addresses; base64 of 32-bit floats; the Pro licence
  for automated sweeps). https://www.roomeqwizard.com/help/help_en-GB/html/api.html (read 12 December 2026)
- [RC3] SCPI Consortium, Standard Commands for Programmable Instruments, Volume 1: Syntax and Style, version 1999.0,
  May 1999, §4.1.1 "IEEE Mandated Commands", p. 4-1. https://www.ivifoundation.org/downloads/SCPI/scpi-99.pdf
- [RC4] The same, Volume 2: Command Reference, §9.2 `FORMat[:DATA]`, p. 9-2 (REAL: IEEE 754 numbers of 32 or 64 bits
  in a definite length block).
- [RC5] IVI Foundation, IVI-6.1: IVI High-Speed LAN Instrument Protocol (HiSLIP), revision 2.0, 23 April 2020: §2.2
  "HiSLIP Port Assignment", p. 8 (port 4880); p. 33 (the VISA device name beginning with "hislip", default "hislip0";
  vendor identifications assigned free of charge).
  https://www.ivifoundation.org/downloads/Protocol%20Specifications/IVI-6.1_HiSLIP-2.0-2020-04-23.pdf
- [RC6] LXI Consortium, "LXI Protocols" (the table of ports: mDNS 5353, HiSLIP 4880, VXI-11 111 "Builds upon Sun-RPC
  and port-mapper", scpi-raw 5025). https://lxistandard.org/lxi-protocols/ (read 12 December 2026)
- [RC7] LXI Consortium, "LXI Core Features" (every LXI device includes an IVI driver), "LXI Conformance" (membership
  first, PlugFests and test houses, the use of the name) and "How to Join" (yearly dues by class).
  https://lxistandard.org/lxi-core-features/, https://lxistandard.org/lxi-conformance/,
  https://lxistandard.org/about-lxi/how-to-join/ (read 12 December 2026)
- [RC8] Wikipedia, "High Speed LAN Instrument Protocol", sections "Features" and "Benefits" (two connections to port
  4880, overlapped and synchronized modes, device clear and service requests on the asynchronous channel, shared and
  exclusive locks); a secondary source. https://en.wikipedia.org/wiki/High_Speed_LAN_Instrument_Protocol
- [RC9] J. Breuer, scpi-parser, README (instrument-side SCPI parser, BSD 2-Clause licence, SCPI-99 "as much as
  possible", examples "not production ready"). https://github.com/j123b567/scpi-parser (read 12 December 2026)
- [RC10] PyVISA documentation, "VISA resource names" (`TCPIP::host::port::SOCKET`) and "Reading and writing values"
  (binary blocks in the IEEE convention by default). https://pyvisa.readthedocs.io/en/latest/introduction/names.html,
  https://pyvisa.readthedocs.io/en/latest/introduction/rvalues.html
"""
s = s.rstrip("\n") + "\n" + refs
p.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", p)
