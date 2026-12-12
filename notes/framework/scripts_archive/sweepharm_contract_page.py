"""interfaces.md, Section 13.3, the page's paragraph after the page was built: the Distortion plot draws the THD and the
2nd to the 4th harmonic as the stepped sine's does (the 5th in the THD), the readout at the nearest of the harmonics'
frequencies, the message line, and the plot's own Save CSV with the 5th. Argument: the repository root."""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "notes" / "framework" / "interfaces.md"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
a = """**The page.** With the impulse method and a synchronized sweep, the FRA page's Distortion plot shows the THD and the
2nd to the 5th harmonic against frequency from `fra_harmonics`, in dBc, with a cursor readout as for the stepped
sine; its own Save CSV writes `frequency_hz`, `thd_dbc` and `hd2_dbc` to `hd5_dbc` (empty where not read)."""
b = """**The page.** With the impulse method and a synchronized sweep, the FRA page's Distortion plot shows the THD and the
2nd to the 4th harmonic against frequency from `fra_harmonics`, in dBc, as for the stepped sine, whose plot draws the
same four (the 5th is in the THD); the cursor readout gives them at the harmonics' frequency nearest to the cursor, and
a line under the plot's title gives the message. Its own Save CSV writes `frequency_hz`, `thd_dbc` and `hd2_dbc` to
`hd5_dbc` (empty where not read), since these frequencies are not the gated response's."""
if s.count(a) != 1:
    raise SystemExit("the page's paragraph is not there once")
p.write_bytes((s.replace(a, b).replace("\n", "\r\n") if crlf else s.replace(a, b)).encode("utf-8"))
print("edited")
