"""notes/framework/hp_dsa_comparison.md, Section 8: why the SR785's Kaiser window is worse than the program's windows,
with the numbers of scripts_archive/fig_window_kaiser.py (Table 4 gains the highest sidelobe beyond 8 bins; a paragraph
after Figure 3 compares the Kaiser window with each of the program's windows). Each anchor must occur exactly once.

    python edit_dsa_comparison_kaiser_worse.py <path to notes/framework>"""
import sys
from pathlib import Path

root = Path(sys.argv[1])

OLD_TABLE = r"""*Table 4. The SR785's Kaiser window beside the program's windows, at $N = 4096$: the noise bandwidth
$N\sum w_i^2/(\sum w_i)^2$, the first zero and the highest sidelobe of the transform zero-padded 64 times, and the
scalloping loss half a bin from a tone (`scripts_archive/fig_window_kaiser.py`).*

| Window | Noise bandwidth (bins) | First zero (bins) | Highest sidelobe (dB) | Scalloping loss (dB) |
|---|---|---|---|---|
| Kaiser, $\beta = 12$ (the SR785's) | 2.009 | 3.95 | $-89.9$ | $-0.82$ |
| Kaiser, $\beta = 9$ | 1.758 | 3.03 | $-66.3$ | $-1.07$ |
| Blackman–Harris, 4 terms | 2.004 | 4.00 | $-92.0$ | $-0.83$ |
| Blackman–Harris, 7 terms | 2.632 | 7.00 | $-180.1$ | $-0.48$ |
| HFT144D | 4.539 | 7.00 | $-144.0$ | $-0.00$ |"""
NEW_TABLE = r"""*Table 4. The SR785's Kaiser window beside the program's windows, at $N = 4096$: the noise bandwidth
$N\sum w_i^2/(\sum w_i)^2$, the first zero, the highest sidelobe and the highest sidelobe more than 8 bins from a tone,
of the transform zero-padded 64 times, and the scalloping loss half a bin from a tone
(`scripts_archive/fig_window_kaiser.py`).*

| Window | Noise bandwidth (bins) | First zero (bins) | Highest sidelobe (dB) | Highest beyond 8 bins (dB) | Scalloping loss (dB) |
|---|---|---|---|---|---|
| Kaiser, $\beta = 12$ (the SR785's) | 2.009 | 3.95 | $-89.9$ | $-104.1$ | $-0.82$ |
| Kaiser, $\beta = 9$ | 1.758 | 3.03 | $-66.3$ | $-80.5$ | $-1.07$ |
| Blackman–Harris, 4 terms | 2.004 | 4.00 | $-92.0$ | $-94.7$ | $-0.83$ |
| Blackman–Harris, 7 terms | 2.632 | 7.00 | $-180.1$ | $-180.4$ | $-0.48$ |
| HFT144D | 4.539 | 7.00 | $-144.0$ | $-144.0$ | $-0.00$ |"""

OLD_FIG = r"""lies on the 4-term Blackman–Harris through the main lobe. Drawing: `scripts_archive/fig_window_kaiser.py`.*
"""
NEW_FIG = OLD_FIG + r"""
**Why the Kaiser window is worse than the program's windows.** On each figure of Table 4 one of the program's windows
is as good or better; the numbers are those printed by `scripts_archive/fig_window_kaiser.py`.

- **Against the 4-term Blackman–Harris,** which has the same main lobe (2.004 against 2.009 bins of noise bandwidth,
  first zero at 4.00 against 3.95 bins) and the same scalloping loss (0.83 against 0.82 dB), the Kaiser window's
  highest sidelobe is 2.1 dB higher: $-89.9$ against $-92.0$ dB, 4 bins from the tone. Its sidelobes are lower only from
  6 to 14 bins, by up to 9.7 dB ($-102.8$ against $-93.1$ dB at 7 bins); nearer the tone, and from about 16 bins on,
  the Blackman–Harris's are as low or lower, and the two meet near $-122$ dB at 59 bins. That stretch is what the
  manual means by the Kaiser window's "lowest side-lobes" and "best for selectivity" (SR3 p. 2-14). The SR785's own
  Blackman-Harris, $1.0 - 1.36109\cos(2\pi i/N) + 0.39381\cos(4\pi i/N) - 0.032557\cos(6\pi i/N)$ (SR3 pp. 2-13 to
  2-14), is the program's 4-term Blackman–Harris divided by 0.35875.
- **Against the 7-term Blackman–Harris,** chosen where a strong tone must not hide a weak one near it, its sidelobes
  are 90 dB higher ($-89.9$ against $-180.1$ dB) for a noise bandwidth smaller by only 0.62 bins (2.009 against
  2.632).
- **Against HFT144D,** chosen where a tone's level must be read wherever it falls between two bins, its scalloping
  loss is 0.82 dB, where HFT144D's is below 0.01 dB.

So the Kaiser window would be worth having only as a trade between these that the user tunes, with $\beta$ as a
setting.
"""


def patch(path, pairs):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{path.name}: anchor found {n} times: {old[:80]!r}")
        s = s.replace(old, new)
    out = s.replace("\n", "\r\n") if crlf else s
    path.write_bytes(out.encode("utf-8"))
    print(f"{path}: {len(raw)} -> {len(out)} characters")


patch(root / "hp_dsa_comparison.md", [(OLD_TABLE, NEW_TABLE), (OLD_FIG, NEW_FIG)])
