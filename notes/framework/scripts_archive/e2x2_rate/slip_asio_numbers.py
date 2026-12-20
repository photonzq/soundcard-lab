"""The numbers of the frame-drops note's Section 12 (the slip test through ASIO), from the results file: each event's
zero run in packets of 24 frames and in milliseconds at 192 kHz, the silences' lengths modulo the tone's period of
192 frames against the steps observed after them, and the chance of the coincidences in time between openings
(the note's Eq. 34): for two independent times spread evenly over T, the chance that they lie within delta of each
other, p = 1 - (1 - delta / T)^2, the expected number lambda = n_pairs p of such pairs among the pairs of events from
different openings, and the Poisson chance of two or more, 1 - exp(-lambda) (1 + lambda).

    python slip_asio_numbers.py <results file>"""
import itertools
import json
import math
import sys
from pathlib import Path

RATE = 192000
PERIOD = 192        # frames per cycle of the 1 kHz tone at 192 kHz
PACKET = 24         # frames per USB packet of 125 us at 192 kHz
T_REC = 500.0       # seconds recorded per opening


def main():
    rows = [json.loads(ln) for ln in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines() if ln.strip()]
    events = []
    for r in rows:
        for s in r.get("slips", []):
            events.append((r["opening"], s["t_s"], s["frames"], s["zero_frames"]))
    print("opening, time (s), step (frames), longest zero run (frames): packets, ms, run modulo 192, step modulo 192")
    for op, t, step, zeros in events:
        print(f"  {op:2d}  {t:8.3f}  {step:+5d}  {zeros:4d}: {zeros / PACKET:6.3f} packets, {1000 * zeros / RATE:6.3f} ms, "
              f"run mod {PERIOD} = {zeros % PERIOD:3d}, step mod {PERIOD} = {step % PERIOD:3d}")
    pairs = [(a, b) for a, b in itertools.combinations(events, 2) if a[0] != b[0]]
    close = sorted(abs(a[1] - b[1]) for a, b in pairs)
    print(f"events {len(events)}, pairs from different openings {len(pairs)}; the closest gaps (s): "
          + ", ".join(f"{g:.3f}" for g in close[:4]))
    delta = 0.59
    p = 1 - (1 - delta / T_REC) ** 2
    lam = len(pairs) * p
    tail = 1 - math.exp(-lam) * (1 + lam)
    print(f"Eq. (34): delta = {delta} s, T = {T_REC:g} s: p = {p:.6f}; lambda = {len(pairs)} x p = {lam:.5f}; "
          f"chance of two or more pairs that close = {tail:.3e}")

    # The events sorted by path as slip_event_paths.py sorts them (research_records/.../windows_asio/event_paths.txt):
    # capture-path events have exact zeros on the analog inputs 1 and 2 as well, playback-path events on input 3 only.
    capture = [e for e in events if e[2] == -24 and e[3] == 24]
    playback = [e for e in events if e not in capture]
    t_asio = len(rows) * T_REC
    print(f"capture-path events {len(capture)}, playback-path events {len(playback)} in "
          f"{len({e[0] for e in playback})} openings, in {t_asio:g} s")
    # The conditional binomial test of the note's Eq. (17): k events in T_a against n in T_b, the chance of k or more
    # (or k or fewer) of the n + k events falling in T_a if both runs had the same rate.
    def tail_at_least(k, n, t_a, t_b):
        q = t_a / (t_a + t_b)
        return sum(math.comb(n + k, j) * q ** j * (1 - q) ** (n + k - j) for j in range(k, n + k + 1))

    def tail_at_most(k, n, t_a, t_b):
        q = t_a / (t_a + t_b)
        return sum(math.comb(n + k, j) * q ** j * (1 - q) ** (n + k - j) for j in range(0, k + 1))

    # Linux: one capture-path event in all its runs, 87 100 s (the note's Table 19: 2300 + 32 000 + 24 000 + 4000 +
    # 4000 + 4000 + 16 800 s; Section 8.16); Windows through WASAPI: none in 4655 s (Table 19's last row).
    k = len(capture)
    print(f"capture-path rate against Linux (1 in 87100 s): chance of {k} or more = "
          f"{tail_at_least(k, 1, t_asio, 87100.0):.3e}; against WASAPI (0 in 4655 s): "
          f"{tail_at_least(k, 0, t_asio, 4655.0):.3f}")
    # Linux without the flag, Section 7.1's 58 openings of 500 s: 54 slipped, 85 events in 29 000 s, every one a
    # playback slip (slip_asio_compare.py's BASE500 line in compare.txt; Table 19 counts no capture-path event there).
    slipped = len({e[0] for e in playback})
    from scipy.stats import fisher_exact
    _, p_f = fisher_exact([[slipped, len(rows) - slipped], [54, 4]], alternative="less")
    print(f"openings with a playback slip, ASIO {slipped} of {len(rows)} against 54 of 58: Fisher's exact test, "
          f"one-sided p = {p_f:.3e}; playback slips {len(playback)} in {t_asio:g} s against 85 in 29000 s: expected "
          f"{85 * t_asio / 29000:.2f}, chance of {len(playback)} or fewer = "
          f"{tail_at_most(len(playback), 85, t_asio, 29000.0):.3e}")


if __name__ == "__main__":
    main()
