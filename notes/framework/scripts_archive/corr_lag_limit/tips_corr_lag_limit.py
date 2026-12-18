"""The main page's Cross-spectrum tip (cross-help in frontend_edits/info_tips_texts_main.py) for the correlation within
0.7 of the lags the record gives (framework_plan.md, Section 91): the plot's Whole range, the peak sought within the
limit and fitted only at a local maximum, and what Snapshot keeps. Then, from the repository root:
  python notes/framework/scripts_archive/frontend_edits/info_tips_apply.py . \\
      notes/framework/scripts_archive/frontend_edits/info_tips_texts_main.py --only cross-help
Usage: python tips_corr_lag_limit.py <repository root>"""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "notes/framework/scripts_archive/frontend_edits/info_tips_texts_main.py"
raw = p.read_bytes()
crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
s = raw.decode("utf-8").replace("\r\n", "\n")

pairs = [
    ("""It is drawn in the
plot under the lists over the Lag range (Whole range is $\\pm N/(4f_s)$), from the same averaged products summed over""",
     """It is drawn in the
plot under the lists over the Lag range (Whole range is $\\pm 0.7\\,N/(4f_s)$, the edges of the lags the record of $N$
frames gives being left out), from the same averaged products summed over"""),
    ("""The line under the plot gives the delay of $b$ against $a$ in ms and in frames and the peak's height: the
value of largest magnitude $\\rho_0$, at lag $\\tau_0$, refined by a parabola through it and its neighbours $\\rho_{-1}$ and
$\\rho_{+1}$,""",
     """The line under the plot gives the delay of $b$ against $a$ in ms and in frames and the peak's height: the
value of largest magnitude $\\rho_0$ among the lags $\\left|\\tau\\right|\\le 0.7\\,N/4$, at lag $\\tau_0$, refined, when
$\\left|\\rho_0\\right|$ is no smaller than its neighbours', by a parabola through it and its neighbours $\\rho_{-1}$ and
$\\rho_{+1}$,"""),
    ("""frame overlap, and the division restores the height but not the noise of the overlap lost.\"\"\"""",
     """frame overlap, and the division restores the height but not the noise of the overlap lost; that is why the edges
are left out. Snapshot keeps the whole row, from $-N/4$ to $N/4$, with the delay, the peak and the limit in its
header.\"\"\""""),
]
for old, new in pairs:
    if s.count(old) != 1:
        raise SystemExit(f"{s.count(old)} occurrences of {old[:70]!r}")
    s = s.replace(old, new)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("info_tips_texts_main.py edited;", "CRLF" if crlf else "LF")
