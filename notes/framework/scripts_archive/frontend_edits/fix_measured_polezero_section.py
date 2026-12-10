"""Section 34 of ../framework_plan.md after the note checkers: an inline formula kept on one line (a previewer reads
one split by a line end as text), and Figures 81 and 82 cited one by one before their images.

    python fix_measured_polezero_section.py <repository root>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes" / "framework" / "framework_plan.md"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
pairs = [
    (r"""point is known (`interfaces.md`, Section 13). With an output noise of power $N_m$ beside a signal of power $S_m$, $\gamma_m^2 =
S_m/(S_m + N_m)$, so $(1 - \gamma_m^2)/\gamma_m^2 = N_m/S_m$; the variance of the estimated $H_m$ relative to""",
     r"""point is known (`interfaces.md`, Section 13). With an output noise of power $N_m$ beside a signal of power $S_m$,
$\gamma_m^2 = S_m/(S_m + N_m)$, so $(1 - \gamma_m^2)/\gamma_m^2 = N_m/S_m$; the variance of the estimated $H_m$ relative to"""),
    ("""Two places fit (Figures 81 and 82). In the gateway,""", """Two places fit: the gateway (Figure 81) and the page (Figure 82). In the gateway,"""),
]
for o, n in pairs:
    assert s.count(o) == 1, o[:60]
    s = s.replace(o, n)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("ok")
