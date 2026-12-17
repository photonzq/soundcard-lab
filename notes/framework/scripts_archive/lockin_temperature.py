"""The lock-in's levels and phases against a temperature log (gain_stability.md, Section 8).

Inputs:
  - the Lock-in page's history saved as CSV: X and Y of every demodulator that was on, in FS rms, against the lock-in
    stream's time in seconds (any number of demodulators; an empty cell where one was off);
  - a temperature log: either the CSV report of a LogEt 5 THE logger (its table "Date,Time,Temperature,Humidity", the
    date as YY/MM/DD, checked against the report's "Start Time"), or a plain CSV whose first column is a date and time
    (ISO 8601, e.g. 2026-12-16 11:09:58) and whose second column is the temperature in degrees Celsius, a third column
    being read as the relative humidity when present.

The clock time of the lock-in's frames is time_s plus the absolute time of time_s = 0, which a lock-in CSV written by
the program since interfaces.md, Section 37, holds in its info line (time_zero_unix). An older file carries only the
stream's time: the clock then comes from the time the page saved it, which the file's name holds
(lockin_stream-YYYYMMDD-HHMMSS.csv), taken as the time of the last frame. --end "YYYY-MM-DD HH:MM:SS" gives the last
frame's time instead of either, and --shift-s S adds S seconds to the logger's clock, for a known offset between the
logger's clock and the computer's.

What it computes, on the logger's samples:
  - each demodulator's level R and phase theta (gain_stability.md, Eq. 1), the level relative to its mean in ppm, the
    phase relative to its mean in microradians, and with two or more demodulators the ratio rho = R1/R2 of the first
    two (Eq. 3), each as the mean over the logger's interval centred on the logger's sample (at least 80 % of the
    interval's frames present);
  - the temperature's moving average over --avg-min minutes (default 5), centred, from the logger's samples within
    half the window on either side; where the window runs past the log's ends the average is left out;
  - at zero lag, the correlation r of each quantity with that moving average and the least-squares slope;
  - the model of gain_stability.md, Eq. (18): each quantity v = a + b (t - <t>) + c (T_tau - <T_tau>), a straight
    drift in time plus the logger's temperature through a first-order lag of time constant tau (Eq. 19), fitted by
    least squares for every tau from 0 to --max-lag-min (default 180) in steps of the logger's interval; the tau with
    the smallest rms residual is kept, and the range of c over the taus whose rms lies within 10 % of the smallest is
    printed as a measure of how well the record fixes c. The residuals are correlated in time, so no formal standard
    error is given;
  - for each demodulator's phase coefficient c_theta, the quadrature signal c_theta R in FS per kelvin (Eq. 14 of the
    note: equal on all inputs for a quadrature signal added in the same amount, the phase coefficients equal for a
    delay).

Figures (the plotting note's style): a 600 dpi PNG in ../figures/, for the note, and a PDF with editable text in
../research_records/lockin_stability/local/figures/, which .gitignore keeps out of the repository:
  framework_lockin_temp_record_<suffix>: against clock time, the temperature (logger and moving average), each level,
      the ratio and each phase, with the fitted model dashed;
  framework_lockin_temp_xy_<suffix>: each quantity against the temperature, coloured by clock time; top row as
      measured against the moving average, bottom row with the fitted drift removed against the lagged temperature,
      the fitted coefficient dashed;
  framework_lockin_temp_lag_<suffix>: how the lag is found: for every tau of the scan, the fit's rms residual
      relative to the drift alone, and its coefficient c relative to c at the best tau.
The printed output is also written to ../research_records/lockin_stability/local/lockin_temperature_output_<suffix>.txt
(kept out of git with the records).

Run:  python lockin_temperature.py [LOCKIN.csv TEMPERATURE.csv] [--suffix S] [--labels "A|B"] [--setup "line|line"]
          [--end "YYYY-MM-DD HH:MM:SS"] [--shift-s S] [--avg-min M] [--max-lag-min M]
      Without the two files it analyses the record of gain_stability.md, Section 8:
      ../research_records/lockin_stability/local/lockin_stream-20261216-211428.csv and EB4266100093-0000001.csv in
      the same folder (kept outside the repository: local/ is in .gitignore), suffix e2x2_temp.
"""
import datetime as dt
import json
import math
import re
import sys
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from lockin_gain_stability import (C1, C2, COLORS, CR, DASH, LW, add_notes,  # noqa: E402
                                   configure_plot_style)

FIG = HERE.parent / "figures"
RECORDS = HERE.parent / "research_records"
LOCAL = RECORDS / "lockin_stability" / "local"
PDF_DIR = LOCAL / "figures"  # the PDFs stay out of git (local/ is in .gitignore); only the note's PNGs go in
DEFAULT_LOCKIN = LOCAL / "lockin_stream-20261216-211428.csv"
DEFAULT_TEMP = LOCAL / "EB4266100093-0000001.csv"
DEFAULT_SUFFIX = "e2x2_temp"
DEFAULT_SETUP = ["192 kHz capture, 1 kHz reference;", "logger LogEt 5 THE, external probe,", "1 min interval"]
INPUT_COLORS = [C1, C2, COLORS["purple_accent"], COLORS["teal_accent"], COLORS["brown_accent"]]
T_RAW, T_AVG = COLORS["grey_accent"], COLORS["brown_accent"]
# clock time, light to dark, from the plotting note's blue nodes and its text colour (a sequential map)
TIME_CMAP = LinearSegmentedColormap.from_list("clock", ["#C4CEDD", "#7891B8", "#385C9E", "#272727"], N=256)
MIN_FILL = 0.8  # share of an interval's frames needed for its mean
RMS_SPAN = 1.10  # the taus whose rms lies within 10 % of the smallest give c's range

OUT = []


def say(text=""):
    text = text.replace("\u00b5", "u")  # urad: the printed text stays ASCII for any console
    print(text)
    OUT.append(text)


# ---- reading ----------------------------------------------------------------------------------------------------------
def read_lockin(path):
    """The stream's time and, per demodulator number, X and Y (NaN where it was off)."""
    df = pd.read_csv(path, comment="#")
    t = df["time_s"].to_numpy(float)
    demods = {}
    for col in df.columns:
        m = re.fullmatch(r"X(\d+)", col)
        if m and f"Y{m.group(1)}" in df.columns:
            x, y = df[col].to_numpy(float), df[f"Y{m.group(1)}"].to_numpy(float)
            if np.isfinite(x).any():
                demods[int(m.group(1))] = (x, y)
    return t, dict(sorted(demods.items()))


def header_time_zero(path):
    """The Unix time of time_s = 0 from the CSV's info line (time_zero_unix, interfaces.md, Section 37), or None for a
    file written before the program wrote it."""
    with open(path, encoding="utf-8") as f:
        for _ in range(8):
            line = f.readline()
            if line.startswith("# info:"):
                return json.loads(line[len("# info:"):]).get("time_zero_unix")
    return None


def end_from_name(path):
    m = re.search(r"(\d{8})-(\d{6})", Path(path).name)
    if not m:
        raise SystemExit("the lock-in file's name holds no YYYYMMDD-HHMMSS time: give --end")
    return dt.datetime.strptime(m.group(1) + m.group(2), "%Y%m%d%H%M%S")


def read_logger(path):
    """(times, temperature in deg C, humidity or None, a description) from a LogEt report or a plain CSV."""
    lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
    head = next((i for i, ln in enumerate(lines) if ln.startswith("Date,Time,Temperature")), None)
    if head is not None:
        start = next((ln.split(":", 1)[1].strip() for ln in lines if ln.startswith("Start Time:")), None)
        rows = [ln.split(",") for ln in lines[head + 1:] if ln.strip()]
        for order in ("%y/%m/%d", "%d/%m/%y", "%m/%d/%y"):
            try:
                times = [dt.datetime.strptime(r[0].strip() + " " + r[1].strip(), order + " %H:%M:%S") for r in rows]
            except ValueError:
                continue
            if start is None or times[0] == dt.datetime.strptime(start, "%Y/%m/%d %H:%M:%S"):
                break
        else:
            raise SystemExit("the logger's dates match none of YY/MM/DD, DD/MM/YY, MM/DD/YY and its Start Time")
        temp = np.array([float(r[2]) for r in rows])
        hum = np.array([float(r[3]) for r in rows]) if len(rows[0]) > 3 else None
        serial = next((ln.split(":", 1)[1].strip() for ln in lines if ln.startswith("Serial Number:")), "")
        return np.array(times), temp, hum, f"LogEt report {serial}, date order {order}"
    df = pd.read_csv(path)
    times = pd.to_datetime(df.iloc[:, 0]).dt.to_pydatetime()
    temp = df.iloc[:, 1].to_numpy(float)
    hum = df.iloc[:, 2].to_numpy(float) if df.shape[1] > 2 else None
    return np.array(times), temp, hum, "plain CSV"


# ---- the quantities ---------------------------------------------------------------------------------------------------
def interval_means(t, v, centres, width):
    """The mean of v over [c - width/2, c + width/2) for each centre c; NaN with under MIN_FILL of the frames."""
    step = float(np.median(np.diff(t)))
    lo = np.searchsorted(t, centres - width / 2)
    hi = np.searchsorted(t, centres + width / 2)
    csum = np.concatenate([[0.0], np.cumsum(v)])
    n = hi - lo
    out = np.full(len(centres), np.nan)
    ok = n >= MIN_FILL * width / step
    out[ok] = (csum[hi[ok]] - csum[lo[ok]]) / n[ok]
    return out


def moving_average(ts, v, window_s):
    """Centred mean over |t - t_k| <= window/2; NaN where the window runs past the log's ends."""
    out = np.full(len(v), np.nan)
    for k, c in enumerate(ts):
        if c - window_s / 2 < ts[0] - 1e-6 or c + window_s / 2 > ts[-1] + 1e-6:
            continue
        m = np.abs(ts - c) <= window_s / 2 + 1e-6
        out[k] = v[m].mean()
    return out


def lagged(v, step_s, tau_s):
    """First-order lag: T_tau[k] = T_tau[k-1] + (1 - exp(-step/tau)) (T[k] - T_tau[k-1]), started at T[0] (Eq. 19)."""
    if tau_s <= 0:
        return v.copy()
    a = 1.0 - math.exp(-step_s / tau_s)
    out = np.empty_like(v)
    out[0] = v[0]
    for k in range(1, len(v)):
        out[k] = out[k - 1] + a * (v[k] - out[k - 1])
    return out


def fit_model(ts, v, temp, step_s, max_lag_s):
    """Eq. (18) for every tau: the best (tau, a, b per hour, c per K, rms), c's range and the drift-only rms."""
    ok = np.isfinite(v)
    th = (ts[ok] - ts[ok].mean()) / 3600.0
    a0 = np.column_stack([np.ones(ok.sum()), th])
    c0 = np.linalg.lstsq(a0, v[ok], rcond=None)[0]
    rms0 = float(np.sqrt(np.mean((v[ok] - a0 @ c0) ** 2)))
    scan = []
    for tau in np.arange(0.0, max_lag_s + step_s / 2, step_s):
        tl = lagged(temp, step_s, tau)[ok]
        a = np.column_stack([np.ones(ok.sum()), th, tl - tl.mean()])
        coef = np.linalg.lstsq(a, v[ok], rcond=None)[0]
        scan.append((float(np.sqrt(np.mean((v[ok] - a @ coef) ** 2))), tau, coef))
    best = min(scan, key=lambda s: s[0])
    near = [s[2][2] for s in scan if s[0] <= RMS_SPAN * best[0]]
    return {"rms": best[0], "tau": best[1], "a": best[2][0], "b": best[2][1], "c": best[2][2],
            "c_range": (min(near), max(near)), "rms_drift": rms0, "drift_only": c0,
            "scan_tau": np.array([s[1] for s in scan]), "scan_rms": np.array([s[0] for s in scan]),
            "scan_c": np.array([s[2][2] for s in scan])}


def model_curve(ts, v, temp, step_s, f):
    """The fitted Eq. (18) on the logger's samples, and the drift-removed values against T_tau."""
    ok = np.isfinite(v)
    tl = lagged(temp, step_s, f["tau"])
    th = (ts - ts[ok].mean()) / 3600.0
    tdev = tl - tl[ok].mean()
    curve = f["a"] + f["b"] * th + f["c"] * tdev
    curve[~ok] = np.nan  # drawn only where the lock-in has means
    resid_t = v - f["a"] - f["b"] * th  # the drift removed: what the temperature term has to explain
    return curve, tl, resid_t


# ---- main -------------------------------------------------------------------------------------------------------------
def option(args, name, default, kind=str):
    if name in args:
        k = args.index(name)
        val = args[k + 1]
        del args[k:k + 2]
        return kind(val)
    return default


def main():
    args = sys.argv[1:]
    suffix = option(args, "--suffix", None)
    labels = option(args, "--labels", None)
    setup = option(args, "--setup", None)
    end = option(args, "--end", None)
    shift_s = option(args, "--shift-s", 0.0, float)
    avg_min = option(args, "--avg-min", 5.0, float)
    max_lag_min = option(args, "--max-lag-min", 180.0, float)
    if args:
        lock_path, temp_path = Path(args[0]), Path(args[1])
        suffix = suffix or "record"
    else:
        lock_path, temp_path = DEFAULT_LOCKIN, DEFAULT_TEMP
        suffix = suffix or DEFAULT_SUFFIX
        setup = setup or "|".join(DEFAULT_SETUP)
    for p in (lock_path, temp_path):
        if not p.exists():
            raise SystemExit(f"{p} is missing: the records are kept outside the repository, in "
                             f"research_records/lockin_stability/local/; place the file there or give its path")
    configure_plot_style()

    t, demods = read_lockin(lock_path)
    nums = list(demods)
    names = labels.split("|") if labels else [f"Input {n}" for n in nums]
    # the clock of the frames: --end if given, else the file's own time zero (interfaces.md, Section 37), else the time
    # in the file's name taken as the last frame's
    t0_unix = None if end else header_time_zero(lock_path)
    if end:
        end_dt, clock_source = dt.datetime.strptime(end, "%Y-%m-%d %H:%M:%S"), "--end"
    elif t0_unix is not None:
        end_dt = dt.datetime.fromtimestamp(t0_unix + float(t[-1]))  # local time, as the logger's
        clock_source = "the file's time_zero"
    else:
        end_dt, clock_source = end_from_name(lock_path), "the file name"
    clock_note = {"--end": "(given with --end)", "the file's time_zero": "(from the file's time zero)",
                  "the file name": "(the time the file was saved)"}[clock_source]
    lt, temp, hum, kind = read_logger(temp_path)
    lt = np.array([x + dt.timedelta(seconds=shift_s) for x in lt])
    # the logger's samples on the stream's time axis: the last frame at end_dt
    ts = np.array([(x - end_dt).total_seconds() for x in lt]) + t[-1]
    step_s = float(np.median(np.diff(ts)))
    clock = lambda s: end_dt + dt.timedelta(seconds=float(s - t[-1]))  # noqa: E731

    say(f"Lock-in record {lock_path.name}: {len(t)} frames, {t[0]:.1f} to {t[-1]:.1f} s of the stream, "
        f"gaps over 1.5 frames: {int(np.sum(np.diff(t) > 1.5 * np.median(np.diff(t))))}")
    say(f"  clock: last frame at {end_dt:%Y-%m-%d %H:%M:%S} ({clock_source}), so the record "
        f"runs from {clock(t[0]):%H:%M:%S} to {clock(t[-1]):%H:%M:%S}")
    say(f"Temperature log {temp_path.name} ({kind}): {len(lt)} samples every {step_s:.0f} s, "
        f"{lt[0]:%H:%M:%S} to {lt[-1]:%H:%M:%S}, clock shift {shift_s:+.0f} s")

    q = {}  # name -> (values on the logger's samples, unit, colour, kind)
    levels = {}
    for i, n in enumerate(nums):
        x, y = demods[n]
        r, th = np.hypot(x, y), np.arctan2(y, x)
        levels[n] = float(np.nanmean(r))
        dbfs = 20 * math.log10(levels[n] * math.sqrt(2))  # a full-scale sine at 0 dBFS (gain_stability.md, Section 1)
        say(f"  demodulator {n} ({names[i]}): level {levels[n]:.6f} FS rms ({dbfs:.2f} dBFS "
            f"for a full-scale sine at 0 dBFS), phase mean {np.nanmean(th) * 1e6:+.2f} urad")
        q[f"{names[i]} level"] = ((interval_means(t, r, ts, step_s) / levels[n] - 1) * 1e6, "ppm",
                                  INPUT_COLORS[i % 5], "level", n)
    if len(nums) >= 2:
        x1, y1 = demods[nums[0]]
        x2, y2 = demods[nums[1]]
        rho = np.hypot(x1, y1) / np.hypot(x2, y2)
        say(f"  ratio rho = R{nums[0]}/R{nums[1]}: {np.nanmean(rho):.6f}")
        q["Ratio"] = ((interval_means(t, rho, ts, step_s) / np.nanmean(rho) - 1) * 1e6, "ppm", CR, "ratio", None)
    for i, n in enumerate(nums):
        x, y = demods[n]
        th = np.arctan2(y, x)
        q[f"{names[i]} phase"] = ((interval_means(t, th, ts, step_s) - np.nanmean(th)) * 1e6, "µrad",
                                  INPUT_COLORS[i % 5], "phase", n)

    tavg = moving_average(ts, temp, avg_min * 60.0)
    have = np.isfinite(next(iter(q.values()))[0])
    say(f"Overlap: {have.sum()} logger samples with lock-in means, {lt[have][0]:%H:%M:%S} to {lt[have][-1]:%H:%M:%S}; "
        f"temperature there {temp[have].min():.1f} to {temp[have].max():.1f} degC, mean {temp[have].mean():.2f}")
    say("")
    say(f"Each quantity on the logger's samples (means over {step_s:.0f} s), against the temperature:")
    say(f"  zero lag: correlation r and slope against the {avg_min:g}-min moving average;")
    say(f"  model Eq. (18): drift b plus c times the temperature through a lag tau (0 to {max_lag_min:g} min), "
        f"c's range over the taus within 10 % of the best rms")
    fits = {}
    for name, (v, unit, _c, _k, _n) in q.items():
        m = np.isfinite(v) & np.isfinite(tavg)
        r = float(np.corrcoef(tavg[m], v[m])[0, 1])
        slope = float(np.polyfit(tavg[m], v[m], 1)[0])
        f = fit_model(ts, v, temp, step_s, max_lag_min * 60.0)
        f["r0"], f["slope0"] = r, slope
        fits[name] = f
        say(f"  {name}: span {np.nanmax(v) - np.nanmin(v):.1f} {unit}; zero lag r {r:+.3f}, slope {slope:+.2f} "
            f"{unit}/K; drift alone leaves {f['rms_drift']:.2f} {unit} rms; with the temperature: tau "
            f"{f['tau'] / 60:.0f} min, b {f['b']:+.2f} {unit}/h, c {f['c']:+.2f} {unit}/K (range {f['c_range'][0]:+.2f} "
            f"to {f['c_range'][1]:+.2f}), rms {f['rms']:.2f} {unit}")
    say("")
    say("Phase coefficients as a quadrature signal, c_theta R (Eq. 14: equal on all inputs for an added quadrature "
        "signal; a delay gives equal c_theta):")
    for i, n in enumerate(nums):
        f = fits[f"{names[i]} phase"]
        say(f"  {names[i]}: c_theta {f['c']:+.3f} urad/K x R {levels[n]:.4f} FS = {f['c'] * 1e-6 * levels[n]:+.3e} FS/K")
    if len(nums) >= 2:
        c1, c2 = fits[f"{names[0]} phase"]["c"], fits[f"{names[1]} phase"]["c"]
        say(f"  c_theta,{nums[1]} / c_theta,{nums[0]} = {c2 / c1:.3f}; R{nums[0]}/R{nums[1]} = "
            f"{levels[nums[0]] / levels[nums[1]]:.3f}")

    # ---- the record against clock time
    when = np.array([clock(s) for s in ts])
    rows = ["temp"] + (["level"] if levels else []) + (["ratio"] if len(nums) >= 2 else []) + ["phase"]
    heights = {"temp": 1.0, "level": 1.4, "ratio": 1.0, "phase": 1.2}
    fig = plt.figure(figsize=(5.2 + 2.2, sum(heights[r] for r in rows)), constrained_layout=True)
    gs = fig.add_gridspec(len(rows), 2, width_ratios=[5.2, 2.2], height_ratios=[heights[r] for r in rows])
    axes = {}
    for i, r in enumerate(rows):
        axes[r] = fig.add_subplot(gs[i, 0], sharex=axes.get("temp"))
    notes_ax = fig.add_subplot(gs[:, 1])
    notes_ax.axis("off")
    handles, hlabels = [], []
    ax = axes["temp"]
    h1, = ax.plot(when, temp, color=T_RAW, lw=LW)
    h2, = ax.plot(when, tavg, color=T_AVG, lw=LW)
    handles += [h1, h2]
    hlabels += ["Temperature, logger", f"Temperature, {avg_min:g}-min average"]
    ax.set_ylabel("Temperature (°C)")
    for name, (v, unit, color, kind_, n) in q.items():
        curve = model_curve(ts, v, temp, step_s, fits[name])[0]
        ax = axes[kind_]
        h, = ax.plot(when, v, color=color, lw=LW)
        ax.plot(when, curve, color=color, lw=LW, linestyle=DASH)
        if kind_ != "phase":
            handles.append(h)
            hlabels.append(name.replace(" level", "") if kind_ == "level" else
                           rf"Ratio $\rho = R_{{{nums[0]}}}/R_{{{nums[1]}}}$")
    handles.append(Line2D([], [], color=COLORS["neutral"], lw=LW, linestyle=DASH))
    hlabels.append("Fit: drift + lagged temperature")
    axes["level"].set_ylabel("Level, $y$ (ppm)")
    if "ratio" in axes:
        axes["ratio"].set_ylabel(r"Ratio, $y_\rho$ (ppm)")
    axes["phase"].set_ylabel(r"Phase, $\theta - \langle\theta\rangle$ (µrad)")
    axes[rows[-1]].xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    axes[rows[-1]].set_xlabel("Clock time")
    for r in rows[:-1]:
        plt.setp(axes[r].get_xticklabels(), visible=False)
    notes = (setup.split("|") if setup else []) + [
        "", f"Lock-in: means over the logger's {step_s / 60:g} min",
        f"Clock: last frame at {end_dt:%H:%M:%S}", clock_note, ""]
    for name, f in fits.items():
        unit = q[name][1]
        notes.append(rf"{name}: $c$ = {f['c']:+.0f} {unit}/K" if unit == "ppm" else
                     rf"{name}: $c$ = {f['c']:+.1f} {unit}/K")
        notes.append(rf"    $\tau$ = {f['tau'] / 60:.0f} min, drift {f['b']:+.0f} {unit}/h" if unit == "ppm" else
                     rf"    $\tau$ = {f['tau'] / 60:.0f} min, drift {f['b']:+.1f} {unit}/h")
    add_notes(notes_ax, handles, hlabels, notes)
    export(fig, f"framework_lockin_temp_record_{suffix}")

    # ---- each quantity against the temperature
    names_q = list(q)
    ncol = len(names_q)
    fig = plt.figure(figsize=(1.62 * ncol + 0.5, 2 * 1.75 + 0.9), constrained_layout=True)
    gs = fig.add_gridspec(3, ncol + 1, width_ratios=[1.62] * ncol + [0.12], height_ratios=[1.75, 1.75, 0.9])
    hours = np.array([w.hour + w.minute / 60 + w.second / 3600 for w in when])
    sc = None
    for j, name in enumerate(names_q):
        v, unit, color, kind_, n = q[name]
        f = fits[name]
        curve, tl, resid = model_curve(ts, v, temp, step_s, f)
        m = np.isfinite(v) & np.isfinite(tavg)
        ax = fig.add_subplot(gs[0, j])
        sc = ax.scatter(tavg[m], v[m], c=hours[m], cmap=TIME_CMAP, s=3, linewidths=0)
        ax.set_title(f"{name}\n$r$ = {f['r0']:+.2f}, {f['slope0']:+.{0 if unit == 'ppm' else 1}f} {unit}/K")
        ax.set_xlabel(f"{avg_min:g}-min mean $T$ (°C)")
        ax.set_ylabel(f"{'Level' if kind_ == 'level' else 'Ratio' if kind_ == 'ratio' else 'Phase'} ({unit})")
        mm = np.isfinite(v)
        ax2 = fig.add_subplot(gs[1, j])
        ax2.scatter(tl[mm], resid[mm], c=hours[mm], cmap=TIME_CMAP, s=3, linewidths=0)
        xs = np.array([np.nanmin(tl[mm]), np.nanmax(tl[mm])])
        ax2.plot(xs, f["c"] * (xs - tl[mm].mean()), color=COLORS["neutral"], lw=LW, linestyle=DASH)
        ax2.set_title(rf"$c$ = {f['c']:+.{0 if unit == 'ppm' else 1}f} {unit}/K, $\tau$ = {f['tau'] / 60:.0f} min")
        ax2.set_xlabel(r"Lagged $T_\tau$ (°C)")
        ax2.set_ylabel(f"Drift removed ({unit})")
    cax = fig.add_subplot(gs[0:2, ncol])
    cb = fig.colorbar(sc, cax=cax)
    cb.set_label("Clock time")
    cb.ax.yaxis.set_major_formatter(plt.FuncFormatter(lambda h, _p: f"{int(h):02d}:{int(round(h % 1 * 60)):02d}"))
    nax = fig.add_subplot(gs[2, :])
    nax.axis("off")
    nax.text(0.0, 1.0, "\n".join([
        f"Top: the lock-in's means over the logger's {step_s / 60:g} min against the temperature's "
        f"{avg_min:g}-min moving average, at zero lag; $r$ and the least-squares slope.",
        r"Bottom: the same with the fitted straight drift in time removed, against the logger's temperature through "
        r"a first-order lag $\tau$;",
        r"the dashed line is the fitted coefficient $c$ (drift and $c$ fitted together, $\tau$ chosen for the "
        r"smallest rms residual).",
        f"Clock: the lock-in's last frame at {end_dt:%H:%M:%S} {clock_note}."]),
        transform=nax.transAxes, ha="left", va="top", linespacing=1.5)
    export(fig, f"framework_lockin_temp_xy_{suffix}")

    # ---- how the lag is found: the rms residual and the coefficient against tau
    fig = plt.figure(figsize=(4.2 + 2.2, 2 * 2.0), constrained_layout=True)
    gs = fig.add_gridspec(2, 2, width_ratios=[4.2, 2.2])
    ax_r = fig.add_subplot(gs[0, 0])
    ax_c = fig.add_subplot(gs[1, 0], sharex=ax_r)
    nax = fig.add_subplot(gs[:, 1])
    nax.axis("off")
    handles, hlabels = [], []
    for name, f in fits.items():
        _v, unit, color, kind_, _n = q[name]
        style = DASH if kind_ == "phase" else "-"
        taus = f["scan_tau"] / 60.0
        h, = ax_r.plot(taus, f["scan_rms"] / f["rms_drift"], color=color, lw=LW, linestyle=style)
        ax_r.plot([f["tau"] / 60.0], [f["rms"] / f["rms_drift"]], "o", color=color, ms=4)
        ax_c.plot(taus, f["scan_c"] / f["c"], color=color, lw=LW, linestyle=style)
        ax_c.plot([f["tau"] / 60.0], [1.0], "o", color=color, ms=4)
        handles.append(h)
        hlabels.append(name)
    ax_r.set_ylabel("rms residual / drift alone")
    ax_c.set_ylabel(r"$c(\tau)\,/\,c(\tau_\mathrm{best})$")
    ax_c.set_xlabel(r"Time constant of the lag, $\tau$ (min)")
    plt.setp(ax_r.get_xticklabels(), visible=False)
    add_notes(nax, handles, hlabels, [
        r"Each $\tau$: Eq. (18) fitted by least squares,",
        r"drift $b$ and coefficient $c$ together;",
        r"dots: the $\tau$ with the smallest rms.",
        "Phases dashed.",
        f"Logger interval {step_s / 60:g} min."])
    export(fig, f"framework_lockin_temp_lag_{suffix}")

    LOCAL.mkdir(parents=True, exist_ok=True)
    out = LOCAL / f"lockin_temperature_output_{suffix}.txt"
    out.write_text("\n".join(OUT) + "\n", encoding="utf-8")
    print(f"  wrote research_records/lockin_stability/local/{out.name} (kept out of git)")


def export(fig, stem):
    FIG.mkdir(parents=True, exist_ok=True)
    PDF_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / f"{stem}.png", dpi=600)
    fig.savefig(PDF_DIR / f"{stem}.pdf")
    plt.close(fig)
    say(f"  wrote figures/{stem}.png, and the PDF in research_records/lockin_stability/local/figures/")


if __name__ == "__main__":
    main()
