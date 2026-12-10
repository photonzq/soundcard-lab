"""The shared block list and the map of poles and zeros as built, in ../interfaces.md (Sections 25.4 and 25.5) and
../framework_plan.md (Sections 32.5 to 32.7, Table 65), and the scripts' rows in this archive's README.

    python polezero_docs.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, pairs, append=None):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        assert s.count(old) == 1, (rel, old[:70])
        s = s.replace(old, new)
    if append:
        s = s.rstrip("\n") + "\n" + append
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))


edit("notes/framework/interfaces.md", [
    ("""`problems`, and the plots `f`, `mag_db`, `phase_deg`, `gd_ms` on a log grid from 10 Hz to $0.45 f_s$. Apply loads it""",
     """`problems`, the plots `f`, `mag_db`, `phase_deg`, `gd_ms` on a log grid from 10 Hz to $0.45 f_s$, and `roots`, the
poles and zeros for the editor's map (plan, Section 32.6): `poles` and `zeros` as $[\\mathrm{Re}\\,z, \\mathrm{Im}\\,z,
\\mathrm{block}]$, each serial section's from its own numerator and denominator and the parallel group's poles from its
sections' denominators; `parallel_zeros`, true when the parallel group's zeros are left out (they are not computed,
plan Section 27.3); `fir_zeros`, the FIR's $L - 1$ zeros, counted and not listed; and `blocks`, per block with roots
its `block`, `kind`, `poles` and `zeros` as lists of `{f, q, real, n}` for the roots with $\\mathrm{Im}\\,z \\ge 0$: the
natural frequency $f = \\lvert s \\rvert/2\\pi$ of $s = f_s \\ln z$ (plan, Eq. 99), $Q = \\lvert s \\rvert/(-2\\,\\mathrm{Re}\\,s)$
for a complex root left of the frequency axis (otherwise null), whether $s$ is real, and how many equal roots there
are. Apply loads it"""),
    ("""blocks being edited (magnitude, phase and group delay, from previews), and Apply, Off and Close. The editor is one
script, `frontend/web/genfilter.js`, which only the Generator page loads; its explanations sit behind information
icons (Section 9.3).""",
     """blocks being edited (magnitude, phase and group delay, from previews), the map of their poles and zeros with each
block's roots listed under it, and Apply, Off and Close. The editor is `frontend/web/genfilter.js`, with the block
list of `filterblocks.js` and the map of `polezero.js`, which the Generator page loads before it; its explanations
sit behind information icons (Section 9.3). The map draws `roots` in one of five planes, chosen in its head: the
s-plane in hertz with a logarithmic radius from 0.1 Hz at the centre to $f_s/2$ at the edge (the first), the s-plane
with a linear radius of 100 Hz, 1 kHz or 10 kHz (roots beyond it counted), or the z-plane with the unit circle; poles
are crosses, zeros circles, and roots on one place are drawn once with their count. Under it, one line per block,
for example "1. High-pass: poles 20 Hz Q 0.541, 20 Hz Q 1.31; zeros 0 Hz ×4", and what the map leaves out."""),
])

edit("notes/framework/framework_plan.md", [
    ("""In both the FRA's correction follows Section 32.4, and the calibration's equaliser is loaded after the user's blocks.
""", """In both the FRA's correction follows Section 32.4, and the calibration's equaliser is loaded after the user's blocks.

As built, the block list is shared: `frontend/web/filterblocks.js` holds the kinds, their defaults and short texts,
and a list that any editor makes in a container of its own, given the blocks being edited and what to do after a
change. The generator's editor (`genfilter.js`) uses it; the Filters page does not yet, since its form (Figures 72 and
73) is a decision of Table 65.
"""),
    ("""Table 65 lists the decisions with their cases and consequences. None is made: the user decides which kinds the input takes, the limits, the FRA's correction, the page's form and the map's view.""",
     """Table 65 lists the decisions with their cases and consequences. Those of the input filter are open: the user decides which kinds the input takes, the limits, the FRA's correction and the page's form. The map of poles and zeros was built in the generator's editor with the cases marked "built", which the user can change."""),
    ("""*Table 65. The decisions of more kinds of filter on the input, with their cases; none is made.*""",
     """*Table 65. The decisions of more kinds of filter on the input, with their cases; the map's cases as built.*"""),
    ("""| | Both, switchable | |
| The FIR's zeros on the map | Left out | The sections' roots readable |
| | Drawn apart or on request | Up to 1022 zeros for 1023 taps |
| The parallel group's zeros | Its poles only | No computation of the sum's zeros |""",
     """| | Both, switchable, built: the s-plane with a log radius first, linear radii of 100 Hz, 1 kHz and 10 kHz, the z-plane | Each view at hand; the log radius shows 0.1 Hz to $f_s/2$ at once, at the roots' true angles |
| The FIR's zeros on the map | Left out, built (counted under the map) | The sections' roots readable |
| | Drawn apart or on request | Up to 1022 zeros for 1023 taps |
| The parallel group's zeros | Its poles only, built (said under the map) | No computation of the sum's zeros |"""),
    ("""close a notch's poles sit to its zeros, and how slowly a pole near the frequency axis settles. A map of a measured
response, as Tonebench draws it, needs the fit and belongs to the FRA page; it is not part of this section.
""", """close a notch's poles sit to its zeros, and how slowly a pole near the frequency axis settles. A map of a measured
response, as Tonebench draws it, needs the fit and belongs to the FRA page; it is not part of this section.

As built in the generator's editor: `genfilter.roots` in the gateway gives the poles and zeros of each preview, and
`frontend/web/polezero.js` draws them under the response plots, in the s-plane with a logarithmic radius from 0.1 Hz to
$f_s/2$ (first), with a linear radius of 100 Hz, 1 kHz or 10 kHz, or in the z-plane, and lists each block's roots as
natural frequency and $Q$ under the map (`interfaces.md`, Sections 25.4 and 25.5). For the fourth-order Butterworth
high-pass at 20 Hz at 48 kHz the gateway's check finds the pole pairs at 20 Hz with $Q$ = 1.3066 and 0.5412, against
$1/(2\\sin(\\pi/8)) = 1.3066$ and $1/(2\\sin(3\\pi/8)) = 0.5412$ of the analog prototype, and for the step-invariant
Bessel of order 4 the analog Bessel's $Q$ of 0.5219 and 0.8055 to within $4 \\times 10^{-10}$, since its poles are
$e^{pT}$ of the analog poles $p$ and Eq. (99) gives $p$ back exactly. An eighth-order Butterworth low-pass at 20 kHz
shows what Eq. (99) means near $f_s/2$: its prototype's pairs have $Q$ from 0.51 to 2.56, while the digital filter's
poles map to 20.1 to 23.5 kHz with $Q$ from 2.87 to 13.4, the modes its impulse response actually rings with after
the bilinear transform has compressed the band above the corner into the last 4 kHz.
"""),
])

ROWS = [
    ("polezero_gateway.py", "`frontend/scm_client/genfilter.py` and `frontend/gateway.py`: each section's block "
     "recorded by `design`, and `roots` (poles and zeros, the blocks' natural frequencies and Q) in every "
     "`genfilter_view`; the entries were then made dicts `{f, q, real, n}` by hand.", "Historical"),
    ("polezero_editor_js.py", "`frontend/web/genfilter.js`: the block list taken from `filterblocks.js` (new, shared), "
     "and the map of poles and zeros from `polezero.js` (new) under the response plots. Argument: the path of "
     "`genfilter.js`.", "Historical"),
    ("polezero_markup.py", "`frontend/web/generator.html` and `style.css`: the shared scripts loaded before the "
     "editor, the map's taller canvas and its list; `polezero.js`: the rings labelled along 45 degrees and 0 Hz "
     "for a frequency below a micro-hertz, after the first screenshots.", "Historical"),
    ("polezero_page_check.py", "`frontend/checks/genfilter_page_check.js` and `generator_page_check.js`: the shared "
     "scripts loaded, the fourth information icon, the map in each plane, the roots beyond a radius, the blocks' "
     "roots listed, the page's script order.", "Historical"),
    ("polezero_gateway_check.py", "`frontend/checks/genfilter_check.py`, part 9: the roots against SciPy's "
     "`sos2zpk`, the step-invariant Bessel's poles mapped back onto the analog Bessel's, the Butterworth's and the "
     "notch's Q, a peaking section's $Q_p = QA$, and the roots in the gateway's view.", "Historical"),
    ("polezero_editor_shots.py", "Screenshots of the map in the generator filter's editor (log radius, 100 Hz, "
     "z-plane), served by the gateway without an engine, in a headless Microsoft Edge with a fresh profile; prints "
     "the markers drawn, the blocks' roots and the JavaScript errors. Arguments: the repository root and the output "
     "folder.", "Reusable"),
    ("polezero_docs.py", "`../interfaces.md` Sections 25.4 and 25.5, `../framework_plan.md` Sections 32.5 to 32.7 and "
     "Table 65, and these rows.", "Historical"),
]
rows = "".join(f"| `frontend_edits/{n}` | {t}{'' if 'Argument' in t else ' Argument: the repository root.'} | {k} |\n"
               for n, t, k in ROWS)
edit("notes/framework/scripts_archive/README.md", [], append=rows)
print("ok")
