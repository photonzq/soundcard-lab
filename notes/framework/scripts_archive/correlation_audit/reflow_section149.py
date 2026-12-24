"""One-off rewrap of three passages of section149.md (plan Section 149) to lines of at most 120 characters, each passage
replaced whole by its rewrapped text. Run from this folder."""
from pathlib import Path

p = Path("section149.md")
t = p.read_bytes().decode("utf-8")

OLD_1 = """with $\\tau$ in seconds. At the integer lags of frames and $f_c=0.454\\,f_s$, the argument is $2\\pi\\times0.454\\times m$ for
lag $m$ frames: at $m=1$, $\\sin(2.8526)/2.8526=0.2850/2.8526=+0.0999$; at $m=2$,
$\\sin(5.7051)/5.7051=-0.5464/5.7051=-0.0958$; at $m=3$, $\\sin(8.5577)/8.5577=+0.7624/8.5577=+0.0891$. These are close
to the stand-in's exact values in Table 351, $+0.1045$, $-0.0997$ and $+0.0921$, whose transition band is not a brick
wall. The sign alternates from frame to frame, since the
cut-off lies near half the rate, and the size falls as $1/(2\\pi f_c\\tau)$. This is a property of the noise that reached
the inputs, and the averaging converges to it rather than averaging it away. A real converter's filter is not a brick
wall, so its own values differ, but the pattern is the same; with the noise sent digitally, never through a
converter, it is absent.
"""
NEW_1 = """with $\\tau$ in seconds. At the integer lags of frames and $f_c=0.454\\,f_s$, the argument is
$2\\pi\\times0.454\\times m$ for lag $m$ frames: at $m=1$, $\\sin(2.8526)/2.8526=0.2850/2.8526=+0.0999$; at $m=2$,
$\\sin(5.7051)/5.7051=-0.5464/5.7051=-0.0958$; at $m=3$, $\\sin(8.5577)/8.5577=+0.7624/8.5577=+0.0891$. The stand-in
filter of Table 351, whose transition band is not a brick wall, gives $+0.1045$, $-0.0997$ and $+0.0921$ there; a real
converter's filter gives values of its own, in the same pattern. The sign alternates from frame to frame, since the
cut-off lies near half the rate, and the size falls as $1/(2\\pi f_c\\tau)$. This is a property of the noise that reached
the inputs, and the averaging converges to it rather than averaging it away. With the noise sent digitally, never
through a converter, it is absent.
"""

OLD_2 = """*Table 351. The correlation of one noise on both signals, by the engine's definitions ($N=8192$, $K=32$ independent
records, 48 kHz): A white noise; B the same through a linear-phase low-pass at $0.454\\,f_s$ (255 taps, Kaiser $\\beta=8$),
a stand-in for the converters' filters;"""
NEW_2 = """*Table 351. The correlation of one noise on both signals, by the engine's definitions ($N=8192$, $K=32$ independent
records, 48 kHz): A white noise; B the same through a linear-phase low-pass at $0.454\\,f_s$ (255 taps, Kaiser
$\\beta=8$), a stand-in for the converters' filters;"""

for old, new in ((OLD_1, NEW_1), (OLD_2, NEW_2)):
    if t.count(old) != 1:
        raise SystemExit("a passage not found once")
    t = t.replace(old, new)
p.write_bytes(t.encode("utf-8"))
print("written", p)
