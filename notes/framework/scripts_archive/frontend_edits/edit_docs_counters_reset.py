"""interfaces.md: the streams' counters reset (command 66, the `counters` message, counters_message in the state) and a
new Section 8.4 listing every statistic the engine accumulates with its reset and its control on the pages.
Argument: the repository root."""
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


rep('''| `meters` | `interval_s` (the update interval in s, 0.001 or more; 0 switches the meters off): code 80; or `action` `reset`: code 81. The gateway keeps the interval and sends it again to an engine it finds later. Section 19 |''',
    '''| `meters` | `interval_s` (the update interval in s, 0.001 or more; 0 switches the meters off): code 80; or `action` `reset`: code 81. The gateway keeps the interval and sends it again to an engine it finds later. Section 19 |
| `counters` | `action` `reset` with `streams` (`input`, `output` or `both`): the streams' health counters back to zero, code 66 (Section 8.4); the gateway's reply goes into the state's `counters_message` |''')

rep('''`input_message` (the engine's reply to the page's last `input` request), `output_message` (to the last `output` request),''',
    '''`input_message` (the engine's reply to the page's last `input` request), `output_message` (to the last `output` request), `counters_message` (the last reset of the streams' counters, with its time, or the engine's refusal),''')

rep('''## 9. Colours and fonts of the page''',
    '''### 8.4 Statistics the engine accumulates, and how each is reset

The user set this rule: every statistic the engine accumulates can be started again, and the page that shows it has a
control for that. Table 8.4 lists them as built. A reset is applied by the thread that owns the statistic, so that no
count is lost to a race between that thread and the command: the processing thread for the spectrum, meters and
lock-in, which also handles the commands, and for the streams' counters the capture thread at its next packet and the
render thread at its next block (code 66 asks them through a request number that each thread acknowledges).

*Table 8.4. The engine's accumulated statistics, their reset and the control on the pages.*

| Statistic | Kept by | Reset | Control |
|---|---|---|---|
| Spectrum average (linear, exponential, peak hold) and the cross-spectrum's averages | processing thread (Welch) | `spectrum` `action` `restart` (code 34, `SPECTRUM_CLEAR`); also a change of the spectrum's settings (code 33) | Main page, Spectrum panel: Restart |
| Meters: Leq, the largest Fast levels, peak, largest and smallest holds | processing thread (meters) | code 81, `meters` `action` `reset` | Meters page: Reset Leq and holds |
| Lock-in statistics: mean and standard deviation of $X$ and $Y$ over the window | processing thread (lock-in bank) | code 65 with bit 0, `lockin` `stats` `reset` (Section 16.4); also a `set` | Lock-in page, strip chart: Clear (the window is the chart's time span) |
| Lock-in filters (their state, and so the settling) | processing thread | code 53, `lockin` `reset` | Lock-in page: Restart |
| Input stream counters: packets, gap events and frames, refused packets, discontinuities, time-stamp errors, silent packets, steps back, long gaps, repeats dropped, position corrections, the largest correction, packets dropped by the time rule | capture thread (ingest) | code 66 bit 0, `counters` `reset` `input`; the first repeat after it is reported again | Main page, Engine panel: Reset counters |
| Output stream counters: packets, underruns, frames skipped, clipped samples | render thread (output) | code 66 bit 1, `counters` `reset` `output`; the first clip after it is reported again | Generator page, output box: Reset counters |

Some figures are not reset because they are not accumulated statistics: the frames written, the sessions and the
ring's write count (positions, which readers and the offset's stream keys rely on); the measured sample rate, an
estimate over the stream's session that starts again with each session; a PLL's phase-error rms and time locked,
which follow the loop and start again when it is set (code 54); and the fast demodulators and the controller, which
keep no statistics (the controller's integral starts again with each `ctl_set`). The gateway's own count of frames it
missed is not the engine's and is not covered here.

## 9. Colours and fonts of the page''')

open(path, "w", encoding="utf-8", newline="").write(s)
print("patched", path)
