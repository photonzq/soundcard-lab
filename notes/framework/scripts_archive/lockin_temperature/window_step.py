"""The change of each lock-in quantity and of the temperature between two clock-time windows (gain_stability.md,
Section 8: the step at the room's dip at 20:20).

Each quantity (each demodulator's level in ppm of its record mean, the ratio R1/R2 in ppm, each phase in microradians)
is averaged over the lock-in's frames inside each window, the temperature over the logger's samples inside it; the
second window's mean less the first's is printed. The clock of the lock-in's frames is taken as ../lockin_temperature.py
takes it (the file name's time as the last frame's, or --end).

    python window_step.py [LOCKIN.csv TEMPERATURE.csv] HH:MM-HH:MM HH:MM-HH:MM [--end "YYYY-MM-DD HH:MM:SS"]
    (without the two files: the record of gain_stability.md, Section 8, in research_records/lockin_stability/local/)
"""
import datetime as dt
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from lockin_temperature import DEFAULT_LOCKIN, DEFAULT_TEMP, end_from_name, read_lockin, read_logger  # noqa: E402


def window(day, text):
    a, b = text.split("-")
    return tuple(dt.datetime.combine(day, dt.datetime.strptime(x, "%H:%M").time()) for x in (a, b))


def main():
    args = sys.argv[1:]
    end = None
    if "--end" in args:
        k = args.index("--end")
        end = dt.datetime.strptime(args[k + 1], "%Y-%m-%d %H:%M:%S")
        del args[k:k + 2]
    if len(args) == 4:
        lock, temp_path, w1, w2 = Path(args[0]), Path(args[1]), args[2], args[3]
    else:
        lock, temp_path, (w1, w2) = DEFAULT_LOCKIN, DEFAULT_TEMP, args
    end = end or end_from_name(lock)
    t, demods = read_lockin(lock)
    clock = np.array([end - dt.timedelta(seconds=float(t[-1] - s)) for s in t])
    lt, temp, _h, _k = read_logger(temp_path)
    wins = [window(end.date(), w) for w in (w1, w2)]
    sel = [(clock >= a) & (clock < b) for a, b in wins]
    tsel = [(lt >= a) & (lt < b) for a, b in wins]
    print(f"{lock.name}: windows {w1} and {w2}; frames {sel[0].sum()} and {sel[1].sum()}, logger samples "
          f"{tsel[0].sum()} and {tsel[1].sum()}")
    print(f"  temperature: {temp[tsel[0]].mean():.2f} and {temp[tsel[1]].mean():.2f} degC, change "
          f"{temp[tsel[1]].mean() - temp[tsel[0]].mean():+.2f} K")
    nums = list(demods)
    for n in nums:
        x, y = demods[n]
        r, th = np.hypot(x, y), np.arctan2(y, x)
        m = np.nanmean(r)
        d_level = (np.nanmean(r[sel[1]]) - np.nanmean(r[sel[0]])) / m * 1e6
        d_phase = (np.nanmean(th[sel[1]]) - np.nanmean(th[sel[0]])) * 1e6
        print(f"  demodulator {n}: level change {d_level:+.1f} ppm, phase change {d_phase:+.2f} urad")
    if len(nums) >= 2:
        (x1, y1), (x2, y2) = demods[nums[0]], demods[nums[1]]
        rho = np.hypot(x1, y1) / np.hypot(x2, y2)
        print(f"  ratio R{nums[0]}/R{nums[1]}: change "
              f"{(np.nanmean(rho[sel[1]]) - np.nanmean(rho[sel[0]])) / np.nanmean(rho) * 1e6:+.1f} ppm")


if __name__ == "__main__":
    main()
