"""Checks of the general sweeper (notes/framework/interfaces.md, Section 26.3; framework_plan.md, Sections 33 and 35)
without the engine, the browser or sound: the lists of levels, frequencies and steps, the twin tones, the block's
spectrum measurement, and the gateway's sweeps run through the stand-in engine and input of sweep_standin.py, whose
device is the model of plan Section 33.2, y = g x - c x^3 + n with g = 0.5, c = 0.2 and white noise of 3e-6 FS rms:

- a sweep of level at 1 kHz from -60 to 0 dBFS in 1 dB steps: the received level against Eq. (100), the reference
  input against the generator, the phase, THD and the third harmonic against (c A^3 / 4) / B_1, THD+N and the SNR
  against the model with the noise in the band, and the readings: the compression point against Eq. (101), the level
  at 1 % THD+N, the least THD+N, the dynamic range against Eq. (104); the Hann window against whole periods;
- a sweep of frequency at -20 dBFS through a first-order low-pass before the device: gain and phase against it, the
  harmonics counted only below 0.49 fs;
- a grid, in both orders, with a stop rule ending each inner sweep at its own step;
- twin tones: the CCIF d3 against Eq. (102) and its slope, the gain of the pair, and SMPTE's d3 against the same
  model; the multitone on engine source 7 and its settings put back;
- each stop rule at its step (clipping, THD+N, compression), the output limits checked before the start (V rms and W
  into a load), Cancel and Stop output, the settings put back, the filtered input with its correction, the messages a
  page gets, and the refusals.

Each check prints its value, the reference, the error and the tolerance.

    python frontend/checks/sweeper_check.py"""
import asyncio
import json
import math
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sweep_standin as SI  # noqa: E402
import gateway  # noqa: E402
from scm_client import input_filter as IF  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client import sweeper as SW  # noqa: E402

RESULTS = []


def check(name, value, reference, tolerance):
    value = float("nan") if value is None else float(value)
    err = abs(value - reference)
    ok = bool(err <= tolerance)
    RESULTS.append(ok)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.6g}, reference {reference:.6g}, error {err:.3g}, "
          f"tolerance {tolerance:.3g}")


def yes(name, cond):
    check(name + " (1 = yes)", 1.0 if cond else 0.0, 1.0, 0)


def db20(x):
    return 20.0 * math.log10(x)


FS = 48000.0
G, C, SIGMA = 0.5, 0.2, 3e-6
# The noise power in the band of the measurement, 20 Hz to 20 kHz at 48 kHz: sigma^2 times the band's share of fs / 2
P_N = SIGMA ** 2 * (20000.0 - 20.0) / (FS / 2)


def b1(a, g=G, c=C):
    """Eq. (100): the fundamental of y = g x - c x^3 for a tone of peak a."""
    return g * a - 0.75 * c * a ** 3


def h3(a, c=C):
    return c * a ** 3 / 4.0


def thdn_model(a):
    """THD+N of the model in dB: the third harmonic and the band's noise over the fundamental."""
    return 10 * math.log10((h3(a) ** 2 / 2 + P_N) / (b1(a) ** 2 / 2))


def dev_model(level):
    """The gain's fall below g at a level in dBFS (dB)."""
    a = 10 ** (level / 20)
    return db20(b1(a) / (G * a))


def bisect(fn, lo, hi, target):
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        if (fn(mid) - target) * (fn(lo) - target) <= 0:
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)


def interp_error(fn, steps, target):
    """How far linear interpolation between the two steps that bracket fn = target lies from the exact root."""
    exact = bisect(fn, steps[0], steps[-1], target)
    for a, b in zip(steps, steps[1:]):
        if (fn(a) - target) * (fn(b) - target) <= 0:
            return abs(a + (target - fn(a)) * (b - a) / (fn(b) - fn(a)) - exact), exact
    raise ValueError("no bracket")


def start_msg(**over):
    m = {"type": "sweep", "action": "start", "levels": {"start_dbfs": -60.0, "stop_dbfs": 0.0, "step_db": 1.0},
         "freqs": {"start_hz": 1000.0}, "order": "levels_inner", "stimulus": "tone", "outputs": 1, "response": 1,
         "reference": 0, "input": "raw", "settle_ms": 300.0, "dwell_ms": 500.0, "window": "periods", "harmonics": 10,
         "stops": {}, "thdn_target_pct": 1.0}
    m.update(over)
    return m


def make(engine=None, **kw):
    gw = gateway.Gateway(30.0)  # its loop is not started: no engine is looked for
    engine = engine or SI.StandInEngine(**kw)
    SI.install(gw, SW, engine)
    pages = []

    async def capture(data, view=None, sockets=None):
        pages.append(json.loads(data))
    gw._broadcast = capture
    gw._wanted = lambda view: [None]  # one page, the check, shows every view
    return gw, engine, pages


async def sweep(gw, pages, **over):
    """Starts a sweep and waits for its end: (the reply, the final result)."""
    await gw.handle(start_msg(**over))
    reply = [p for p in pages if p["type"] == "sweep_reply"][-1]
    if gw.sweeps.task is not None:
        await gw.sweeps.task
    results = [p for p in pages if p["type"] == "sweep_result"]
    return reply, (results[-1] if results and reply["ok"] else None)


def part_lists():
    print("1. The lists of levels, frequencies and steps; the twin tones")
    lv = SW.level_list(-60.0, 0.0, 2.0)
    check("levels from -60 to 0 dBFS in 2 dB: count", len(lv), 31, 0)
    check("  the last (dBFS)", lv[-1], 0.0, 1e-12)
    check("from -60 to -1 in 2 dB: the last falls short of the stop (dBFS)", SW.level_list(-60.0, -1.0, 2.0)[-1], -2.0,
          1e-12)
    check("one level when start equals stop: count", len(SW.level_list(-20.0, -20.0, None)), 1, 0)
    refused = 0
    for args in ((-10.0, -20.0, 1.0), (-60.0, 0.0, 0.0), (-60.0, 3.0, 1.0), (-160.0, 0.0, 1.0), (math.nan, 0.0, 1.0),
                 (-100.0, 0.0, 0.01)):
        try:
            SW.level_list(*args)
        except ValueError:
            refused += 1
    check("refused: start above stop, step 0, above 0 dBFS, below -140 dBFS, not a number, over 2000 levels", refused,
          6, 0)
    fq = SW.freq_list(100.0, 10000.0, 3)
    check("100 Hz to 10 kHz at 3 per decade: count (both ends, 3 per decade)", len(fq), 7, 0)
    check("  the third (Hz), 100 x 10^(2/3)", fq[2], 100 * 10 ** (2 / 3), 1e-9)
    check("  the last (Hz)", fq[-1], 10000.0, 1e-9)
    check("20 Hz to 20 kHz at 10 per decade: count, ceil(10 x 3) + 1", len(SW.freq_list(20.0, 20000.0, 10)), 31, 0)
    check("one frequency: count", len(SW.freq_list(997.0)), 1, 0)
    refused = 0
    for args in ((0.0,), (1000.0, 500.0, 3), (100.0, 1000.0, 0.5), (-5.0, 100.0, 3)):
        try:
            SW.freq_list(*args)
        except ValueError:
            refused += 1
    check("refused: 0 Hz, a stop below the start, under 1 per decade, a negative start", refused, 4, 0)
    st = SW.step_list([-20.0, -10.0], [100.0, 1000.0, 10000.0], "levels_inner")
    yes("levels inside frequencies: (outer, level, f) runs the levels at each frequency",
        st == [(0, -20.0, 100.0), (0, -10.0, 100.0), (1, -20.0, 1000.0), (1, -10.0, 1000.0), (2, -20.0, 10000.0),
               (2, -10.0, 10000.0)])
    st = SW.step_list([-20.0, -10.0], [100.0, 1000.0, 10000.0], "freqs_inner")
    yes("frequencies inside levels: the frequencies at each level", st[:3] == [(0, -20.0, 100.0), (0, -20.0, 1000.0),
                                                                              (0, -20.0, 10000.0)] and st[3][0] == 1)
    yes("one frequency makes a sweep of level whatever the order asked",
        SW.effective_order([-1.0, 0.0], [1000.0], "freqs_inner") == "levels_inner")
    yes("one level makes a sweep of frequency", SW.effective_order([-1.0], [1e3, 2e3], "levels_inner") == "freqs_inner")
    try:
        SW.step_list(SW.level_list(-100.0, 0.0, 1.0), SW.freq_list(20.0, 20000.0, 7), "levels_inner")
        yes("101 levels by 22 frequencies refused (2222 steps)", False)
    except ValueError as e:
        yes(f"101 levels by 22 frequencies refused ({e})", "2000" in str(e))
    check("the multitone's period at 48 kHz (frames), the first power of two of a second or more", SW.twin_period(FS),
          65536, 0)
    tw = SW.twin_tones("smpte", 7000.0, -6.0, FS)
    check("SMPTE at -6 dBFS: the two peaks add to the step's level (FS)", tw[0][1] + tw[1][1], 10 ** (-6 / 20), 1e-15)
    check("  the lower tone four times the upper", tw[0][1] / tw[1][1], 4.0, 1e-12)
    check("  60 Hz on the bin nearest, k = round(60 x 65536 / 48000) = 82 (Hz)", tw[0][0], 82 * FS / 65536, 1e-9)
    tw = SW.twin_tones("ccif", 19000.0, -6.0, FS)
    check("CCIF: equal tones", tw[0][1] / tw[1][1], 1.0, 1e-12)
    check("  1 kHz apart, each on its bin (Hz)", tw[1][0] - tw[0][0], 1000.0, FS / 65536)


def part_block():
    print("2. One block: a sine of -6.02 dBFS at 1 kHz with a third harmonic at -60 dBc and white noise, 0.5 s at "
          "48 kHz")
    n, f0, amp, hh, sigma = 24000, 1000.0, 0.5, 1e-3, 1e-5
    rng = np.random.default_rng(7)
    t = np.arange(n) / FS
    x = (amp * np.sin(2 * math.pi * f0 * t) + hh * amp * np.sin(2 * math.pi * 3 * f0 * t) +
         sigma * rng.standard_normal(n))
    m = SW.measure_point(x, FS, f0, 20.0, 20000.0)
    check("fundamental (dBFS)", m["level_dbfs"], db20(amp), 0.01)
    check("THD from the spectrum (dB)", m["thd_db"], db20(hh), 0.01)
    p1 = amp ** 2 / 2
    ref = 10 * math.log10((p1 * hh ** 2 + sigma ** 2 * (20000.0 - 20.0) / (FS / 2)) / p1)
    check("THD+N (dB), the harmonic and the noise in the band", m["thdn_db"], ref, 0.05)
    yes("noise alone: no tone found, no measurement",
        SW.measure_point(sigma * rng.standard_normal(n), FS, f0, 20.0, 20000.0) is None)
    yes("a tone elsewhere than asked: no measurement", SW.measure_point(x, FS, 1500.0, 20.0, 20000.0) is None)


async def part_level():
    print("3. A sweep of level at 1 kHz, -60 to 0 dBFS in 1 dB steps, through y = 0.5 x - 0.2 x^3 + noise")
    gw, eng, pages = make()
    reply, res = await sweep(gw, pages)
    yes(f"the start is accepted ({reply['message']})", reply["ok"])
    check("steps", reply["total"], 61, 0)
    pts = res["points"]
    check("points measured", len(pts), 61, 0)
    yes(f"phase complete ({res['message']})", res["phase"] == "complete")
    levels = [p["level_dbfs"] for p in pts]
    a = [10 ** (lv / 20) for lv in levels]
    worst = max(abs(p["input_dbfs"] - db20(b1(x))) for p, x in zip(pts, a))
    # the coherent fit's amplitude scatters by sigma sqrt(2 / N): 2.7e-8 FS over 24000 frames, 0.0005 dB of the
    # fundamental at -60 dBFS; four times that
    check("received level against Eq. (100), B1 = g A - 3 c A^3 / 4, every step: largest error (dB)", worst, 0.0, 0.002)
    worst = max(abs(p["gain_db"] - db20(b1(x) / x)) for p, x in zip(pts, a))
    check("gain against 20 log10(B1 / A), every step: largest error (dB)", worst, 0.0, 0.002)
    worst = max(abs(p["ref_dbfs"] - p["level_dbfs"]) for p in pts)
    check("the reference input (the device's input) against the generator's level: largest error (dB)", worst, 0.0,
          1e-6)
    worst = max(abs(p["phase_deg"]) for p in pts)
    check("the fundamental's phase against tone 0 (no delay in the model): largest (deg)", worst, 0.0, 0.02)
    loud = [(p, x) for p, x in zip(pts, a) if p["level_dbfs"] >= -24]
    worst = max(abs(p["thd_db"] - db20(h3(x) / b1(x))) for p, x in loud)
    check("THD (coherent) against (c A^3 / 4) / B1 from -24 dBFS up: largest error (dB)", worst, 0.0, 0.05)
    worst = max(abs(p["hd_dbc"][1] - db20(h3(x) / b1(x))) for p, x in loud)
    check("the third harmonic (dBc) likewise: largest error (dB)", worst, 0.0, 0.05)
    top = max(p["hd_dbc"][0] for p, _ in loud)
    yes(f"the second harmonic, absent from the model, lies below -100 dBc from -24 dBFS up (highest {top:.1f} dBc)",
        top < -100)
    check("harmonics 2 to 10 in each record", len(pts[0]["hd_dbc"]), 9, 0)
    # the noise power over 11990 bins of the 7-term window scatters by about 1.5 %; THD+N carries the noise's share
    worst = max(abs(p["thdn_db"] - thdn_model(x)) for p, x in zip(pts, a))
    check("THD+N against the model (third harmonic and the band's noise), every step: largest error (dB)", worst, 0.0,
          0.25)
    worst = max(abs(p["snr_db"] - 10 * math.log10(b1(x) ** 2 / 2 / P_N)) for p, x in zip(pts, a))
    check("SNR against B1^2 / 2 over the band's noise, every step: largest error (dB)", worst, 0.0, 0.25)
    rd = res["readings"]
    check("readings: one record for the one inner sweep", len(rd), 1, 0)
    r = rd[0]
    err, exact = interp_error(dev_model, levels, -1.0)
    print(f"  Eq. (101): A_1dB = sqrt(4 g (1 - 10^(-1/20)) / (3 c)) = {exact:.4f} dBFS; linear interpolation between "
          f"1 dB steps errs by {err:.4f} dB")
    a1db = math.sqrt(4 * G / (3 * C) * (1 - 10 ** (-1 / 20)))
    check("Eq. (101) by bisection against the closed form (dBFS)", exact, db20(a1db), 1e-9)
    check("the 1 dB compression point (dBFS) against Eq. (101)", r["compression_dbfs"], db20(a1db), err + 0.02)
    check("  the received level there (dBFS) against B1(A_1dB), Eq. (100)", r["compression_input_dbfs"],
          db20(b1(a1db)), err + 0.02)
    check("  the small-signal gain, the median of the steps with SNR > 40 dB (dB) against 20 log10 g",
          r["small_signal_gain_db"], db20(G), 0.01)
    err, exact = interp_error(lambda lv: thdn_model(10 ** (lv / 20)), [x for x in levels if x >= -40], -40.0)
    check(f"the level at 1 % THD+N (dBFS) against the model's {exact:.3f}", r["thdn_target_dbfs"], exact, err + 0.05)
    model = [thdn_model(x) for x in a]
    k = int(np.argmin(model))
    # near its least the model's THD+N is flat within the noise's scatter (0.07 dB from -32 to -25 dBFS), so the step
    # read as the least is checked by the model's value there, which must lie within that scatter of the model's least
    at = model[levels.index(r["least_thdn_dbfs"])]
    print(f"  the model's least THD+N: {model[k]:.3f} dB at {levels[k]:g} dBFS; the sweep's least at "
          f"{r['least_thdn_dbfs']:g} dBFS, where the model reads {at:.3f} dB")
    check("the least THD+N's level: the model's THD+N there above the model's least (dB)", at - model[k], 0.0, 0.25)
    check("  its value (dB) against the model at that step", r["least_thdn_db"], at, 0.25)
    dr = 10 * math.log10(G ** 2 / (2 * P_N))
    print(f"  Eq. (104): DR = 10 log10(g^2 / (2 P_N)) = {dr:.2f} dB with P_N = {P_N:.4g} FS^2")
    check("the dynamic range at -60 dBFS (dB) against Eq. (104)", r["dynamic_range_db"], dr, 0.25)
    check("the largest level before the input clipped: none clipped, the top step (dBFS)", r["largest_unclipped_dbfs"],
          0.0, 0)
    yes("no clipping, no stop rule", r["clipped_dbfs"] is None and r["stopped_by"] is None)
    q = [s for s in eng.sent if s[0] == L.CMD_HARMONICS_MEASURE]
    check("code 97 once per step", len(q), 61, 0)
    yes("code 97: mask of inputs 1 and 2, whole periods, raw input, tone 0 as reference, K = 10",
        all(s[3][2] == 3 and s[3][3] == 0 and s[2][1] == 10.0 for s in q))
    yes("code 97: the block of the dwell, 24000 frames, starting the settling time after the command",
        all(s[3][1] == 24000 for s in q))
    tones = [s for s in eng.sent if s[0] in (L.CMD_TONE_SET, L.CMD_TONE_OFF)]
    check("tone commands: one per step, then tone 0 off as it was", len(tones), 62, 0)
    yes("tone 0 on output mask 1 at each step's peak, phase 0", all(s[1] == 0 and s[3] == (1,) and s[2][2] == 0.0
                                                                   for s in tones[:-1]))
    yes("the last is TONE_OFF", tones[-1][0] == L.CMD_TONE_OFF)
    st = [p for p in pages if p["type"] == "sweep_status"]
    yes("a status per step with the step's record, and one at the start and the end",
        sum(1 for p in st if "point" in p) == 61 and st[-1]["phase"] == "complete" and st[-1]["done"] == 61)
    s = res["settings"]
    yes("the result carries the settings: levels, frequencies, order, band, stimulus",
        len(s["levels_dbfs"]) == 61 and s["freqs_hz"] == [1000.0] and s["order"] == "levels_inner" and
        s["band_hz"] == [20.0, 20000.0] and s["stimulus"] == "tone" and res["sample_rate"] == FS)
    yes("a sweep may start again: none running", not gw.sweeps.running() and gw.sweeps.state()["phase"] == "complete")

    print("   the Hann window against whole periods, -40 to 0 dBFS in 10 dB steps")
    gw2, eng2, pages2 = make()
    _, rh = await sweep(gw2, pages2, levels={"start_dbfs": -40.0, "stop_dbfs": 0.0, "step_db": 10.0}, window="hann")
    yes("code 97 asked for Hann (window bit 65536)",
        all(s[3][2] == 3 + 65536 for s in eng2.sent if s[0] == L.CMD_HARMONICS_MEASURE))
    worst = max(abs(p["input_dbfs"] - db20(b1(10 ** (p["level_dbfs"] / 20)))) for p in rh["points"])
    check("Hann: received level against Eq. (100), largest error (dB)", worst, 0.0, 0.003)
    worst = max(abs(p["thd_db"] - db20(h3(10 ** (p["level_dbfs"] / 20)) / b1(10 ** (p["level_dbfs"] / 20))))
                for p in rh["points"] if p["level_dbfs"] >= -20)
    check("Hann: THD against the model from -20 dBFS up, largest error (dB)", worst, 0.0, 0.05)


async def part_frequency():
    print("4. A sweep of frequency at -20 dBFS, 100 Hz to 16 kHz at 3 per decade, through a low-pass at 5 kHz first")
    fc = 5000.0
    gw, eng, pages = make(device=SI.Device(fc=fc))
    reply, res = await sweep(gw, pages, levels={"start_dbfs": -20.0, "stop_dbfs": -20.0},
                             freqs={"start_hz": 100.0, "stop_hz": 16000.0, "per_decade": 3})
    pts = res["points"]
    check("frequencies (3 per decade over 2.2 decades, both ends)", len(pts), 8, 0)
    yes("one level: an inner sweep of frequency", res["settings"]["order"] == "freqs_inner" and
        all(p["outer"] == 0 for p in pts))
    a = 10 ** (-20 / 20)
    worst_g = worst_p = 0.0
    for p in pts:
        h = 1 / complex(1, p["freq_hz"] / fc)
        u = abs(h) * a
        gain = db20((G * u - 0.75 * C * u ** 3) / a)
        worst_g = max(worst_g, abs(p["gain_db"] - gain))
        worst_p = max(worst_p, abs(p["phase_deg"] - math.degrees(math.atan2(h.imag, h.real))))
    check("gain against 20 log10(B1(|H| A) / A), every frequency: largest error (dB)", worst_g, 0.0, 0.002)
    check("phase against arg H = -atan(f / fc), every frequency: largest error (deg)", worst_p, 0.0, 0.01)
    lim = 0.49 * FS / 3
    hi = [p for p in pts if p["freq_hz"] >= lim]
    lo = [p for p in pts if p["freq_hz"] < lim and p["freq_hz"] <= 5000]
    yes(f"the third harmonic is counted below {lim:.0f} Hz (3 f < 0.49 fs) and absent above",
        all(p["hd_dbc"][1] is not None for p in lo) and hi and all(p["hd_dbc"][1] is None for p in hi))
    worst = 0.0
    for p in lo:
        u = abs(1 / complex(1, p["freq_hz"] / fc)) * a
        worst = max(worst, abs(p["hd_dbc"][1] - db20(C * u ** 3 / 4 / (G * u - 0.75 * C * u ** 3))))
    check("the third harmonic against c u^3 / 4 over B1(u), u = |H| A (the cubic acts after the low-pass): largest "
          "error (dB)", worst, 0.0, 0.05)
    r = res["readings"][0]
    yes("readings of an inner sweep of frequency: kind frequency, at its level, no compression point",
        r["kind"] == "frequency" and r["level_dbfs"] == -20.0 and r["compression_dbfs"] is None)
    yes("  the least THD+N names its frequency", r["least_thdn_hz"] in [p["freq_hz"] for p in pts])


async def part_grid():
    print("5. A grid: -40 to 0 dBFS in 10 dB steps at 100 Hz, 1 kHz and 10 kHz, with a THD+N limit of -50 dB")
    gw, eng, pages = make()
    reply, res = await sweep(gw, pages, levels={"start_dbfs": -40.0, "stop_dbfs": 0.0, "step_db": 10.0},
                             freqs={"start_hz": 100.0, "stop_hz": 10000.0, "per_decade": 1}, stops={"thdn_db": -50.0})
    check("steps planned: 5 levels by 3 frequencies", reply["total"], 15, 0)
    pts = res["points"]
    # the model's THD+N: -59.96 dB at -20 dBFS, -39.74 dB at -10 dBFS, so the limit acts at -10 dBFS at 100 Hz and
    # 1 kHz; at 10 kHz the third harmonic, 30 kHz, lies beyond fs / 2 and the converter's filter removes it, so THD+N
    # stays at the noise and that inner sweep runs to 0 dBFS
    print("  model THD+N at -20 and -10 dBFS: " + ", ".join(f"{thdn_model(10 ** (x / 20)):.2f} dB" for x in (-20, -10)))
    check("points: 4 at 100 Hz and at 1 kHz (ended at -10 dBFS), 5 at 10 kHz", len(pts), 13, 0)
    yes("the outer index counts the frequencies, 0 to 2", [p["outer"] for p in pts] == [0] * 4 + [1] * 4 + [2] * 5)
    yes("at 100 Hz and 1 kHz the last step is -10 dBFS, stopped by the THD+N limit",
        all(pts[4 * j + 3]["level_dbfs"] == -10.0 and pts[4 * j + 3]["stopped_by"] == "thdn" for j in range(2)))
    yes("the runner went on with the next frequency after each stop",
        [pts[4 * j]["freq_hz"] for j in range(3)] == [100.0, 1000.0, 10000.0])
    yes("at 10 kHz no stop: its THD+N at 0 dBFS lies at the noise, below the limit",
        pts[-1]["level_dbfs"] == 0.0 and pts[-1]["stopped_by"] is None and pts[-1]["thdn_db"] < -50)
    rd = res["readings"]
    yes("three readings records, one per frequency, the first two stopped by thdn",
        len(rd) == 3 and [r["freq_hz"] for r in rd] == [100.0, 1000.0, 10000.0] and
        [r["stopped_by"] for r in rd] == ["thdn", "thdn", None])
    yes(f"phase complete, the message says so ({res['message']})", res["phase"] == "complete" and "2 of" in
        res["message"])
    print("   the same grid with the frequencies inside the levels, no stop rule")
    gw, eng, pages = make()
    reply, res = await sweep(gw, pages, levels={"start_dbfs": -40.0, "stop_dbfs": 0.0, "step_db": 10.0},
                             freqs={"start_hz": 100.0, "stop_hz": 10000.0, "per_decade": 1}, order="freqs_inner")
    pts = res["points"]
    check("points", len(pts), 15, 0)
    yes("five inner sweeps of frequency, one per level",
        [p["outer"] for p in pts] == [j for j in range(5) for _ in range(3)] and
        [r["level_dbfs"] for r in res["readings"]] == [-40.0, -30.0, -20.0, -10.0, 0.0])


async def part_twin():
    print("6. Twin tones: CCIF (19 and 20 kHz) from -40 to -6 dBFS in 2 dB steps, the pair's peak being the level")
    gw, eng, pages = make()
    gw.sources[7].update(on=True)  # input 2's pass-through plays on engine source 7 before the sweep
    gw.source_playing |= 1 << 7
    reply, res = await sweep(gw, pages, stimulus="ccif",
                             levels={"start_dbfs": -40.0, "stop_dbfs": -6.0, "step_db": 2.0},
                             freqs={"start_hz": 19000.0})
    yes(f"accepted ({reply['message']})", reply["ok"])
    pts = res["points"]
    src = [s for s in eng.sent if s[0] == L.CMD_SOURCE_SET and s[1] == 7]
    yes("code 40 on engine source 7: a multitone of zero phases, 2 tones, period 65536, on output mask 1",
        all(s[3] == (9 + 256 * 2, 1, 65536, 2) for s in src[:-1]))
    t0 = [float(v) for v in src[0][4].split()]
    check("  the first step's two amplitudes add to its peak, -40 dBFS (FS)", t0[1] + t0[3], 0.01, 1e-9)
    yes("  the text fits the command's 63 characters", max(len(s[4]) for s in src) <= 63)
    # The noise in a product's main lobe of 15 bins, P = sigma^2 x 15 / (N / 2), adds to the product's lobe with a
    # cross term, which moves its amplitude by up to 8.686 sqrt(P / P_product) dB; the products are read from
    # -14 dBFS up, where that is 0.009 dB, with twice that as the tolerance.
    p_lobe = SIGMA ** 2 * 15 / 12000

    def d3_model(level):
        a = 10 ** (level / 20) / 2  # each tone
        return 0.75 * C * a * a / (G - 2.25 * C * a * a)

    def noise_tol(amp):
        return 2 * 8.686 * math.sqrt(p_lobe / (amp * amp / 2))
    a14 = 10 ** (-14 / 20) / 2
    tol = noise_tol(0.75 * C * a14 ** 3)
    worst = max(abs(db20(p["d3_pct"] / 100) - db20(d3_model(p["level_dbfs"]))) for p in pts if p["level_dbfs"] >= -14)
    check("d3 against Eq. (102), (3 c a^2 / 4) / (g - 9 c a^2 / 4), from -14 dBFS up: largest error (dB)", worst, 0.0,
          tol)
    pa = {p["level_dbfs"]: p for p in pts}
    slope = (db20(pa[-8.0]["d3_pct"]) - db20(pa[-14.0]["d3_pct"])) / 6.0
    ref = (db20(d3_model(-8.0)) - db20(d3_model(-14.0))) / 6.0
    check("d3's slope from -14 to -8 dBFS (dB per dB) against Eq. (102)'s, near 2", slope, ref, 2 * tol / 6)
    worst = max(abs(p["gain_db"] - db20(G - 2.25 * C * (10 ** (p["level_dbfs"] / 20) / 2) ** 2)) for p in pts)
    check("gain of the pair, each tone g a - 9 c a^3 / 4: largest error (dB)", worst, 0.0, 0.002)
    yes("THD+N and the harmonics are not measured for two tones", all(p["thdn_db"] is None and p["thd_db"] is None
                                                                       for p in pts))
    yes("the record names the two tones as played", all(len(p["tones_hz"]) == 2 for p in pts))
    last = eng.sent[-1]
    yes("at the end source 7 plays input 2's pass-through again (code 40, kind 11)",
        last[0] == L.CMD_SOURCE_SET and last[1] == 7 and last[3][0] & 255 == 11)
    yes("  and its record is the one kept before the sweep", gw.sources[7]["kind"] == "pass" and gw.sources[7]["on"])

    print("   SMPTE (60 Hz and 7 kHz, 4:1) at -14, -10 and -6 dBFS; source 7 off before, off after")
    gw, eng, pages = make()
    reply, res = await sweep(gw, pages, stimulus="smpte",
                             levels={"start_dbfs": -14.0, "stop_dbfs": -6.0, "step_db": 4.0},
                             freqs={"start_hz": 7000.0})
    worst = 0.0
    for p in res["points"]:
        amp = 10 ** (p["level_dbfs"] / 20)
        a1, a2 = 0.8 * amp, 0.2 * amp
        side = 0.75 * C * a1 * a1 * a2  # each sideband at f2 +- 2 f1
        bb = a2 * (G - 0.75 * C * a2 * a2 - 1.5 * C * a1 * a1)  # the upper tone, compressed by both
        worst = max(worst, abs(db20(p["d3_pct"] / 100) - db20(math.sqrt(2) * side / bb)))
    amp = 10 ** (-14 / 20)
    check("SMPTE d3, sqrt(2) (3 c a1^2 a2 / 4) / B2, every level: largest error (dB)", worst, 0.0,
          noise_tol(0.75 * C * (0.8 * amp) ** 2 * 0.2 * amp))
    yes("source 7 off again at the end (code 41)", eng.sent[-1][0] == L.CMD_SOURCE_OFF and eng.sent[-1][1] == 7)


async def part_stops():
    print("7. Stop rules, each at its step: -40 to 0 dBFS in 2 dB steps")
    lv2 = {"start_dbfs": -40.0, "stop_dbfs": 0.0, "step_db": 2.0}
    gw, eng, pages = make(device=SI.Device(g=5.0, c=0.0, clip=1.0))
    gw.tone.update(on=True, freq_hz=440.0, dbfs=-20.0, channels=2, phase_deg=0.0)
    _, res = await sweep(gw, pages, levels=lv2)
    pts = res["points"]
    # 5 A reaches 0.999 FS at A = 0.1998, -13.99 dBFS: -14 dBFS reads 0.998 FS, -12 dBFS clips
    check("clipping: points from -40 to -12 dBFS", len(pts), 15, 0)
    yes("  the last is marked clipped and stopped by clip", pts[-1]["clipped"] and pts[-1]["stopped_by"] == "clip")
    r = res["readings"][0]
    check("  reading: the largest level before the input clipped (dBFS)", r["largest_unclipped_dbfs"], -14.0, 0)
    check("  reading: the level that clipped (dBFS)", r["clipped_dbfs"], -12.0, 0)
    last = [s for s in eng.sent if s[0] in (L.CMD_TONE_SET, L.CMD_TONE_OFF)][-1]
    yes("  tone 0 as it played before: TONE_SET at 440 Hz on output mask 2", last[0] == L.CMD_TONE_SET and
        last[2][0] == 440.0 and last[3] == (2,))
    check("  at its level, -20 dBFS (peak amplitude)", last[2][1], 0.1, 1e-12)

    model = {x: thdn_model(10 ** (x / 20)) for x in SW.level_list(-40.0, 0.0, 2.0)}
    lim = 0.5 * (model[-20.0] + model[-18.0])
    gw, eng, pages = make()
    _, res = await sweep(gw, pages, levels=lv2, stops={"thdn_db": lim})
    pts = res["points"]
    print(f"  model THD+N {model[-20.0]:.2f} dB at -20 dBFS and {model[-18.0]:.2f} dB at -18 dBFS; limit {lim:.2f} dB")
    check("THD+N limit: the last step (dBFS)", pts[-1]["level_dbfs"], -18.0, 0)
    yes("  stopped by thdn, its THD+N above the limit", pts[-1]["stopped_by"] == "thdn" and pts[-1]["thdn_db"] > lim)

    gw, eng, pages = make()
    _, res = await sweep(gw, pages, levels=lv2, stops={"compression_db": 0.5})
    pts = res["points"]
    print(f"  model gain fall {dev_model(-8.0):.3f} dB at -8 dBFS and {dev_model(-6.0):.3f} dB at -6 dBFS")
    check("compression limit 0.5 dB: the last step (dBFS)", pts[-1]["level_dbfs"], -6.0, 0)
    yes("  stopped by compression", pts[-1]["stopped_by"] == "compression")

    print("   the output limits, checked before the start, with output 1's K = 2 V/FS")
    gw, eng, pages = make()
    gw.calibration.cal["outputs"] = [{"channel": 0, "k_v_per_fs": 2.0}]
    # V rms = 2 A / sqrt 2 exceeds 1 V above A = 0.7071, -3.01 dBFS: the first step beyond is -2 dBFS, step 20
    reply, res = await sweep(gw, pages, levels=lv2, stops={"max_vrms": 1.0})
    yes(f"V rms limit 1 V: refused, naming step 20 at -2 dBFS ({reply['message']})",
        not reply["ok"] and "Step 20 (-2 dBFS" in reply["message"] and res is None)
    # P = (2 A)^2 / (2 x 8) exceeds 0.05 W above A = 0.4472, -6.99 dBFS: the first step beyond is -6 dBFS, step 18
    reply, _ = await sweep(gw, pages, levels=lv2, stops={"max_w": 0.05, "load_ohm": 8.0})
    yes(f"0.05 W into 8 ohm: refused, naming step 18 at -6 dBFS ({reply['message']})",
        not reply["ok"] and "Step 18 (-6 dBFS" in reply["message"])
    reply, _ = await sweep(gw, pages, levels={"start_dbfs": -40.0, "stop_dbfs": -10.0, "step_db": 2.0},
                           stops={"max_vrms": 1.0, "max_w": 0.05, "load_ohm": 8.0})
    yes("both limits kept by every step: accepted", reply["ok"])
    gw.calibration.cal["outputs"] = []
    reply, _ = await sweep(gw, pages, levels=lv2, stops={"max_vrms": 1.0})
    yes(f"a limit without the output's calibration: refused ({reply['message']})",
        not reply["ok"] and "output 1" in reply["message"])
    reply, _ = await sweep(gw, pages, levels=lv2, stops={"max_w": 1.0})
    yes("a power limit without a load: refused", not reply["ok"])


async def part_cancel():
    print("8. Cancel and Stop output")
    for reason, restores in (("cancel", True), ("stop", False)):
        gw, eng, pages = make()
        await gw.handle(start_msg(levels={"start_dbfs": -40.0, "stop_dbfs": 0.0, "step_db": 2.0}))
        while sum(1 for p in pages if p["type"] == "sweep_status" and "point" in p) < 3:
            await asyncio.sleep(0.001)
        if reason == "cancel":
            await gw.handle({"type": "sweep", "action": "cancel"})
        else:
            gw.sweeps.stop("stop")
        await gw.sweeps.task
        res = [p for p in pages if p["type"] == "sweep_result"][-1]
        yes(f"{reason}: ended early, phase cancelled ({res['message']})", len(res["points"]) < 21 and
            res["phase"] == "cancelled")
        off = [s for s in eng.sent if s[0] == L.CMD_TONE_OFF]
        check(f"{reason}: tone 0 {'set back (TONE_OFF)' if restores else 'left as Stop output left it'}", len(off),
              1 if restores else 0, 0)
        yes(f"{reason}: none running, a new sweep may start", not gw.sweeps.running())
    gw, eng, pages = make()
    await gw.handle({"type": "sweep", "action": "cancel"})
    yes("a cancel with nothing running is answered not ok", pages[-1]["type"] == "sweep_reply" and not pages[-1]["ok"])


async def part_filtered():
    print("9. The filtered input: a Butterworth low-pass of order 2 at 2 kHz on every channel, -20 to -4 dBFS")
    d = IF.design({"lowpass": {"on": True, "type": "butterworth", "order": 2, "corner_hz": 2000.0}}, FS)
    out = {}
    for inp in ("raw", "filtered"):
        eng = SI.StandInEngine(filter_sos=d["sos"])
        gw, eng, pages = make(engine=eng)
        gw.filt_fs, gw.filt_design, gw.filt_applied = FS, {0: d, 1: d}, {0: {}, 1: {}}
        _, out[inp] = await sweep(gw, pages, levels={"start_dbfs": -20.0, "stop_dbfs": -4.0, "step_db": 4.0}, input=inp)
        q = [s for s in eng.sent if s[0] == L.CMD_HARMONICS_MEASURE]
        bit = SW.INPUT_FILTERED_BIT if inp == "filtered" else 0
        yes(f"{inp}: code 97 {'with' if bit else 'without'} the filtered bit",
            all(s[3][2] & SW.INPUT_FILTERED_BIT == bit for s in q))
        yes(f"{inp}: the raw ring opened for the sweep is closed at its end", eng.raw.closed)
    raw, flt = out["raw"]["points"], out["filtered"]["points"]
    h = IF.response(d, np.array([1000.0, 3000.0]), FS)
    print(f"  |H| at 1 and 3 kHz: {db20(abs(h[0])):.3f} and {db20(abs(h[1])):.3f} dB")
    worst = max(abs(a["input_dbfs"] - b["input_dbfs"]) for a, b in zip(raw, flt))
    check("received level on the filtered input, divided by |H(f)|, against the raw input's: largest difference (dB)",
          worst, 0.0, 0.002)
    worst = max(abs(a["hd_dbc"][1] - b["hd_dbc"][1]) for a, b in zip(raw, flt))
    check("the third harmonic corrected by |H(f)| / |H(3f)| against the raw input's: largest difference (dB)", worst,
          0.0, 0.02)
    worst = max(abs(a["phase_deg"] - b["phase_deg"]) for a, b in zip(raw, flt))
    check("the phase, less arg H(f): largest difference (deg)", worst, 0.0, 0.01)
    yes("THD+N on the filtered input is the filter's band's: lower than on the raw input at -4 dBFS (the third "
        "harmonic is cut)", flt[-1]["thdn_db"] < raw[-1]["thdn_db"] - 3)


async def part_messages():
    print("10. Messages, state and refusals")
    gw, eng, pages = make()
    await gw.handle(start_msg(levels={"start_dbfs": -40.0, "stop_dbfs": 0.0, "step_db": 2.0}))
    while sum(1 for p in pages if p["type"] == "sweep_status" and "point" in p) < 2:
        await asyncio.sleep(0.001)
    st = json.loads(gw._state_message())
    yes("the state message: sweep running, its slot tone0", st["sweep"]["running"] and st["sweep"]["slot"] == "tone0")
    yes("  tone 0 says it is in use", "Sweeps page" in st["tone"]["message"])
    n = len(pages)
    await gw.sweeps.page_opened("late page")
    late = pages[n:]
    yes("a page that opens during the sweep gets the result so far (phase measuring) and the status",
        [p["type"] for p in late] == ["sweep_result", "sweep_status"] and late[0]["phase"] == "measuring" and
        len(late[0]["points"]) >= 2)
    replies = []

    async def grab(data, view=None, sockets=None):
        replies.append(json.loads(data))
    keep = gw._broadcast
    gw._broadcast = grab
    await gw._fra_message({"type": "fra", "action": "start", "_socket": None})
    await gw.handle(start_msg())
    gw._broadcast = keep
    yes("an FRA start while the sweep runs is refused", replies[0]["type"] == "fra_reply" and not replies[0]["ok"])
    yes("a second sweep is refused", replies[1]["type"] == "sweep_reply" and not replies[1]["ok"])
    before = len(eng.sent)
    await gw._tone({"dbfs": -3.0, "on": True})
    check("a change of the main page's tone while the sweep plays it sends nothing", len(eng.sent) - before, 0, 0)
    await gw.sweeps.task
    st = json.loads(gw._state_message())
    yes("after it: not running, tone 0 free", not st["sweep"]["running"] and st["tone"]["message"] == "")
    n = len(pages)
    await gw.sweeps.page_opened("late page")
    yes("a page that opens later gets the final result and status",
        [p["type"] for p in pages[n:]] == ["sweep_result", "sweep_status"] and pages[n]["phase"] == "complete")
    json.loads(gw.sweeps.result)  # no NaN or infinity in what is sent

    gw, eng, pages = make()
    await gw.handle(start_msg(stimulus="din", freqs={"start_hz": 8000.0}, levels={"start_dbfs": -30.0,
                                                                                 "stop_dbfs": -10.0, "step_db": 10.0}))
    while gw.sweeps.running() and sum(1 for p in pages if p["type"] == "sweep_status" and "point" in p) < 1:
        await asyncio.sleep(0.001)
    before = len(eng.sent)
    await gw._source({"slot": 7, "on": True})
    check("a twin tone's sweep: a change of source 7 sends nothing", len(eng.sent) - before, 0, 0)
    yes("  and its message says why", "Sweeps page" in gw.sources[7]["message"])
    await gw.sweeps.task

    print("   refusals")
    gw, eng, pages = make()
    cases = [({"levels": {"start_dbfs": 0.0, "stop_dbfs": -10.0, "step_db": 1.0}}, "a start above the stop"),
             ({"freqs": {"start_hz": 25000.0}}, "a frequency outside the band"),
             ({"stimulus": "ccif", "freqs": {"start_hz": 23000.0}}, "a CCIF pair beyond 0.49 fs (24 kHz)"),
             ({"settle_ms": 5.0}, "a settling time below 10 ms"),
             ({"dwell_ms": 6000.0}, "a dwell above 5 s"),
             ({"dwell_ms": 30.0, "freqs": {"start_hz": 50.0}}, "a dwell of fewer than 4 periods"),
             ({"response": 5}, "an input that does not exist"),
             ({"reference": 1}, "the reference equal to the response"),
             ({"outputs": 0}, "no output"),
             ({"stimulus": "noise"}, "an unknown stimulus"),
             ({"window": "flattop"}, "an unknown window"),
             ({"harmonics": 11}, "more than 10 harmonics"),
             ({"input": "filtered"}, "the filtered input without a filtered stream"),
             ({"levels": {"start_dbfs": -100.0, "stop_dbfs": 0.0, "step_db": 0.1},
               "freqs": {"start_hz": 100.0, "stop_hz": 1000.0, "per_decade": 2}}, "over 2000 steps"),
             ({"stops": {"compression_db": 0.0}}, "a compression limit of 0 dB"),
             ({"order": "diagonal"}, "an unknown order")]
    for extra, name in cases:
        reply, res = await sweep(gw, pages, **extra)
        yes(f"refused: {name} ({reply['message']})", not reply["ok"] and res is None and not gw.sweeps.running())
    gw.results.slots.pop("harmonics")
    reply, _ = await sweep(gw, pages)
    yes(f"refused: an engine without the harmonics slot ({reply['message']})", not reply["ok"] and "97" in
        reply["message"])
    gw.engine = None
    reply, _ = await sweep(gw, pages)
    yes("refused: no engine", not reply["ok"])
    gw, eng, pages = make()
    eng.refuse[L.CMD_HARMONICS_MEASURE] = (3, "frames not in the ring")
    reply, res = await sweep(gw, pages, levels={"start_dbfs": -20.0, "stop_dbfs": -10.0, "step_db": 10.0})
    yes(f"code 97 refused at a step: the sweep fails and says why ({res['message']})", res["phase"] == "failed" and
        "frames not in the ring" in res["message"])
    yes("  and tone 0 is put back (off)", eng.sent[-1][0] == L.CMD_TONE_OFF)
    gw, eng, pages = make()
    _, res = await sweep(gw, pages, levels={"start_dbfs": -20.0, "stop_dbfs": -10.0, "step_db": 10.0})
    yes("a result without a break: no point marked", not any(p["break"] for p in res["points"]))
    eng.flag_break = True
    _, res = await sweep(gw, pages, levels={"start_dbfs": -20.0, "stop_dbfs": -10.0, "step_db": 10.0})
    yes("code 97's result marked with a break in the data: every point marked", all(p["break"] for p in res["points"]))


async def main():
    part_lists()
    part_block()
    await part_level()
    await part_frequency()
    await part_grid()
    await part_twin()
    await part_stops()
    await part_cancel()
    await part_filtered()
    await part_messages()


asyncio.run(main())
print(f"{sum(RESULTS)} of {len(RESULTS)} checks pass")
sys.exit(0 if all(RESULTS) else 1)
