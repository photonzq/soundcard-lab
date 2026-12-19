"""Plan Section 96.11: the user's decision on the ratios in dB while the level axis is linear, in place of the
sentence that left it open. Rows with a per-cent twin (THD, THD+N, IMD, DIM, Multitone TD+N) keep both rows; the
dB-only ratios of a part to the whole (harmonics, J-test lines, crosstalk) show in per cent, Eq. (366); the ratios of
the signal to the noise (SINAD, SNR, SNR A-weighted, the two dynamic ranges) show as plain ratios in scientific
notation, Eq. (367). Keeps the file's line ends. Argument: the repository root.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
path = root / "notes" / "framework" / "framework_plan.md"

OLD = r"""The ratios the measurements give in dB (THD, SINAD, SNR, the J-test's dBc and the like) are ratios of two
levels, not levels; whether they change too (to per cent or to plain ratios) is not settled.
"""

NEW = r"""The ratios the measurements give in dB are ratios of two
levels, not levels, and the user chose how each kind shows while the axis is linear. A ratio $R$ in dB stands for the
amplitude ratio $10^{R/20}$, as the table's per-cent rows already take it (THD % is $100\sqrt{P_\mathrm{h}/P_1}$,
`meas_thd` in `gateway/src/measure.cpp`).

- **Rows with a per-cent twin stay as they are.** THD, THD+N, IMD, DIM and Multitone TD+N already show a row in
  per cent beside the row in dB, and both rows stay on either axis.
- **The ratios of a part to the whole that have only a dB row show in per cent.** These are the harmonics (dBc),
  the J-test's lines (dBc) and the crosstalk (dB), all below 0 dB:

$$r = 100 \cdot 10^{R/20}\ \%. \tag{366}$$

A harmonic at −100 dBc reads $100 \times 10^{-100/20} = 100 \times 10^{-5} = 0.001$ %, and a crosstalk of −90 dB
reads $100 \times 10^{-4.5} = 0.00316$ %.

- **The ratios of the signal to the noise show as plain ratios in scientific notation.** These are SINAD, SNR,
  SNR A-weighted and the two dynamic ranges, all above 0 dB, for which a per cent would read in millions:

$$q = 10^{R/20}. \tag{367}$$

An SNR of 100 dB reads $10^{100/20} = 1.00 \times 10^{5}$, a SINAD of 90 dB $10^{4.5} = 3.16 \times 10^{4}$, and a
dynamic range of 120 dB $1.00 \times 10^{6}$, without a unit.

The rows that are not ratios of levels, the frequencies, ENOB in bits and the J-test's jitter in ps, do not change.
"""

raw = path.read_bytes().decode("utf-8")
eol = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")
if s.count(OLD) != 1:
    sys.exit("the open sentence of 96.11 was not found once")
s = s.replace(OLD, NEW)
path.write_bytes(s.replace("\n", eol).encode("utf-8"))
print("96.11 ratios written")
