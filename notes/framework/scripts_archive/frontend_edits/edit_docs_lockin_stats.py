"""interfaces.md: the lock-in statistics window following the strip chart's span (command 65, the `stats` action, the
page's statistics table and Clear). Argument: the repository root."""
import sys

root = sys.argv[1]
path = f"{root}/notes/framework/interfaces.md"
s = open(path, encoding="utf-8", newline="").read()
nl = "\r\n" if "\r\n" in s else "\n"


def rep(old, new):
    global s
    old = old.replace("\n", nl)
    new = new.replace("\n", nl)
    if s.count(old) != 1:
        raise SystemExit(f"anchor found {s.count(old)} times: {old[:70]!r}")
    s = s.replace(old, new)


rep('''`ratio_to` (demodulator from 0, −1 none), `window` (statistics window, s); for `pll_set`:''',
    '''`ratio_to` (demodulator from 0, −1 none); the statistics window is not a demodulator setting: the gateway sends its
one `stats_window` with every `set`; `stats` with `window` (s, every demodulator's statistics window, kept as the state's
`lockin.stats_window`, the page's strip-chart span) and `reset` (true: the statistics start again), code 65; for `pll_set`:''')

rep('''| 53 | `LOCKIN_RESET` | demodulator, or −1 for all | none | none | Starts the filters again |''',
    '''| 53 | `LOCKIN_RESET` | demodulator, or −1 for all | none | none | Starts the filters again |
| 65 | `LOCKIN_STATS` | 0 (all demodulators) | `args[0]` statistics window (s; 0 keeps it); `iargs[0]` bit 0: start the statistics again | none | Sets every demodulator's statistics window (`lockin_set_stats`), keeping the newest outputs that fit the new window, and empties the statistics on request; the filters keep running. A demodulator set again after a stream reopens keeps the window |''')

rep('''row per demodulator that is on: $R$ in FS rms and dBFS, $\\theta$, $X$, $Y$, the statistics window's mean and standard
deviation, reference frequency, ENBW, input and reference, and the state in the status colours: settled, settling,
overload or no reference), a line per PLL that is on (locked or not, frequency, phase error, amplitude, time locked),
a strip chart of the time span set (30 s at first; at most 100 000 frames are kept, in a ring buffer of typed arrays,
Section 9) ($R$, $X$ and $Y$, or $\\theta$), a
square $X$-$Y$ plot with equal scales, whose trail has a persistence of its own (seconds, or 0 to keep everything until Clear) and fades with age linearly, exponentially or not at all, a Clear button that empties both plots' history, below it a phasor diagram of each demodulator's present''',
    '''row per demodulator that is on: $R$ in FS rms and dBFS, $\\theta$, $X$, $Y$, reference frequency, ENBW, input and
reference, and the state in the status colours: settled, settling, overload or no reference), a line per PLL that is on
(locked or not, frequency, phase error, amplitude, time locked), a strip chart of the time span set (30 s at first; at
most 100 000 frames are kept, in a ring buffer of typed arrays, Section 9) ($R$, $X$ and $Y$, or $\\theta$), with the
time span and a Clear button in its header and, under it, the engine's statistics of each demodulator that is on (the
mean and standard deviation of $X$ and $Y$, snapshot columns 5 to 8). The user set this layout: the statistics belong
to the chart and follow it. The time span is also the engine's statistics window: a change sends `stats` with the new
window (command 65), and the page shows the gateway's `stats_window`, so every open page and the engine agree. Clear
empties the history of both plots and starts the engine's statistics again (`stats` with `reset`), without starting
the filters again; a `set` also starts them again (the bank chooses its rate anew). Auto-phase uses the mean phase over
the same window. Beside the strip chart is a square $X$-$Y$ plot with equal scales, whose trail has a persistence of its own (seconds, or 0 to keep everything until Clear) and fades with age linearly, exponentially or not at all, and below it a phasor diagram of each demodulator's present''')

open(path, "w", encoding="utf-8", newline="").write(s)
print("patched", path)
