"""Corrections to gain_stability_section8.md before it was inserted, after its numbers were checked against the
logger's table (it was run from standard input; kept here as the record): the steady hours' range (24.4 to 25.5 degC,
not 24.5 to 25.3), the second dip's times and the warming's size and duration, input 2's phase residual (17 %), the
effect of a clock offset on c, and one wording. Each replacement must match once, so the script stops on the changed
file.

    python fix_section8_numbers.py   (from this folder)
"""
from pathlib import Path

p = Path(__file__).resolve().parent / "gain_stability_section8.md"
s = p.read_text(encoding="utf-8")


def rep(old, new):
    global s
    assert s.count(old) == 1, old[:60]
    s = s.replace(old, new)


rep("""Figure 6 shows the whole record. From 11:35 to 18:45 the room stayed between 24.5 and 25.3 °C, apart from two short
dips. One was to 23.9 °C at 12:28; the other, at 18:49 to 18:58, went to 23.8 °C. Then the room warmed by about 2.7 K
within 15 minutes, to 26.5 °C at 19:15 and 27.1 °C at 20:05.""",
    """Figure 6 shows the whole record. From 11:35 to 18:45 the room stayed between 24.4 and 25.5 °C, apart from two short
dips. One reached 23.9 °C at 12:28; the other held 23.8 °C from 18:50 to 18:58. Then the room warmed from 23.8 °C to
26.5 °C at 19:15, 2.7 K in 17 minutes, and to 27.1 °C at 20:05.""")
rep("""a thousand, while the room changed by less than 1 K.""", """a thousand, while the room stayed within about 1 K.""")
rep("""- For the phases, the residual falls to 18 % of what the drift alone leaves, at $\\tau = 26$ min for both, and rises
  steeply on either side.""", """- For the phases, the residual falls to 18 % (input 1) and 17 % (input 2) of what the drift alone leaves, at
  $\\tau = 26$ min for both, and rises steeply on either side.""")
rep("""A clock offset of a few minutes would move $\\tau$ by about as much and change $c$ only slightly.""",
    """A clock offset of a few minutes would move $\\tau$ by about as much, and the phases' $c$ by about 1 % per minute
(Figure 7, bottom).""")
rep("""coefficient is close to the difference of the two inputs' coefficients, $264.8 - 179.7 = 85.1$ ppm/K, as Eq. (3)
requires.""", """coefficient is close to the difference of the two inputs' coefficients, $264.8 - 179.7 = 85.1$ ppm/K, as Eq. (3)
leads one to expect.""")
p.write_text(s, encoding="utf-8")
print("ok")
