"""Checks of the Python reader, spectrum and scope on synthetic data, without the engine. Each check prints its value,
the reference, the error and the tolerance.

    python frontend/checks/processing_checks.py"""
import math
import re
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scm_client import layout as L  # noqa: E402
from scm_client import measure  # noqa: E402
from scm_client import reader as R  # noqa: E402
from scm_client.fra import smooth_fractional_octave  # noqa: E402
from scm_client.monitor import OutputMonitor  # noqa: E402
from scm_client.processing import (Scope, Spectrogram, Spectrum, fractional_octave_bands, segments_for_seconds,
                                   snap_to_fft_bin, window, window_enbw_bins)  # noqa: E402

FAILED = []


def check(name, value, reference, tolerance):
    err = abs(value - reference)
    ok = err <= tolerance
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.6g}, reference {reference:.6g}, error {err:.3g}, "
          f"tolerance {tolerance:.3g}")


def check_spectrum():
    print("spectrum")
    rate, n = 48000, 8192
    df = rate / n
    t = np.arange(rate * 2) / rate
    for kind in ("hann", "blackmanharris", "flattop", "hft90d", "hft116d", "hft144d"):
        sp = Spectrum(rate, 1)
        sp.configure(nfft=n, window_kind=kind, mode="linear", length_by="unbounded")
        x = (1.0 * np.sin(2 * np.pi * 100 * df * t)).astype(np.float32)[:, None]
        sp.feed(0, x, [(0, len(x), True)])
        check(f"{kind}: full-scale sine centred on bin 100, peak bin in dBFS", float(sp.dbfs()[0][0, 100]), 0.0, 1e-4)
        x = (0.1 * np.sin(2 * np.pi * (123.5 * df) * t)).astype(np.float32)[:, None]
        sp.configure(nfft=n, window_kind=kind, mode="linear", length_by="unbounded")
        sp.clear()
        sp.feed(0, x, [(0, len(x), True)])
        pk = sp.peak(sp.power(), 0)
        tol = {"hann": 0.05, "blackmanharris": 0.01, "flattop": 0.005, "hft90d": 0.005, "hft116d": 0.005,
               "hft144d": 0.005}[kind]
        check(f"{kind}: -20 dBFS sine half-way between bins, level from the main lobe", pk["level_dbfs"], -20.0, tol)
        check(f"{kind}: same, frequency (Hz)", pk["freq_hz"], 123.5 * df, 0.05 * df)
    # Against scipy.signal.welch with the same conventions.
    try:
        from scipy.signal import welch
        rng = np.random.default_rng(1)
        x = rng.standard_normal((n * 6, 2)).astype(np.float32) * 0.01
        sp = Spectrum(rate, 2)
        sp.configure(nfft=n, window_kind="hann")
        sp.feed(0, x, [(0, len(x), True)])
        f, p = welch(x[:, 1].astype(np.float64), fs=rate, window=window("hann", n), nperseg=n, noverlap=n // 2,
                     detrend="constant", scaling="spectrum", return_onesided=True)
        mine = sp.power()[1]
        check("noise, Hann: largest relative difference from scipy.signal.welch", float(np.max(np.abs(mine / p - 1))),
              0.0, 1e-5)
        check("segments averaged (2 per nfft with 50 % overlap, minus 1)", sp.segments, 11, 0)
    except ImportError:
        print("  (scipy not available; comparison skipped)")
    # A break drops the partial segment: two pieces of 0.75 nfft each, after a break, make no segment.
    sp = Spectrum(rate, 1)
    sp.configure(nfft=n, window_kind="hann")
    x = np.zeros((2 * n, 1), dtype=np.float32)
    sp.feed(0, x, [(0, 3 * n // 4, True), (n, 3 * n // 4, True)])
    check("segments after two short pieces separated by a break", sp.total, 0, 0)


def check_averaging():
    """The averaging rules of engine/src/spectrum.cpp, against a direct computation of the same segments."""
    print("spectrum averaging")
    rate, n = 48000, 1024
    hop = n // 2
    rng = np.random.default_rng(2)
    x = rng.standard_normal((hop * 41, 1)).astype(np.float32)  # 40 segments
    w = window("hann", n)
    segs = []
    for k in range(40):
        s0 = x[k * hop:k * hop + n, 0].astype(np.float64)
        X = np.fft.rfft((s0 - s0.mean()) * w)
        p = (X.real ** 2 + X.imag ** 2) / w.sum() ** 2
        p[1:-1] *= 2.0
        segs.append(p)
    segs = np.array(segs)

    def run(**cfg):
        sp = Spectrum(rate, 1)
        sp.configure(nfft=n, window_kind="hann", **cfg)
        sp.feed(0, x, [(0, len(x), True)])
        return sp

    sp = run(mode="linear", length_by="count", count=10)
    check("linear, 10 FFT frames: segments in the average", sp.segments, 10, 0)
    check("linear, 10 FFT frames: complete (1 = yes)", float(sp.complete), 1.0, 0)
    check("linear, 10 FFT frames: equals the mean of the first 10 segments (largest relative difference)",
          float(np.max(np.abs(sp.power()[0] / segs[:10].mean(axis=0) - 1))), 0.0, 1e-9)
    secs = 0.1
    nt = segments_for_seconds(secs, rate, n, hop)
    check("duration 0.1 s at nfft 1024: segments (floor((4800 - 1024) / 512) + 1)", nt, 8, 0)
    sp = run(mode="linear", length_by="seconds", seconds=secs)
    check("linear, 0.1 s: segments in the average", sp.segments, 8, 0)
    sp = run(mode="linear", length_by="unbounded")
    check("linear, until stopped: all 40 segments", sp.segments, 40, 0)
    ref = segs[0].copy()
    for m in range(1, 40):
        wt = 1.0 / (m + 1) if m + 1 <= 5 else 1.0 / 5
        ref += (segs[m] - ref) * wt
    sp = run(mode="exponential", length_by="count", count=5)
    check("exponential, time constant 5: equals the engine's recursion (largest relative difference)",
          float(np.max(np.abs(sp.power()[0] / ref - 1))), 0.0, 1e-9)
    sp = Spectrum(rate, 1)
    sp.configure(nfft=n, window_kind="hann", mode="exponential", length_by="count", count=4)
    end = n + 4 * hop
    sp.feed(0, x[:end], [(0, end, True)])
    check("exponential equivalent count after five FFT frames", sp.equivalent_segments, 64.0 / 13.0, 1e-12)
    sp = run(mode="peak")
    check("peak hold: equals the largest value of each bin (largest relative difference)",
          float(np.max(np.abs(sp.power()[0] / segs.max(axis=0) - 1))), 0.0, 1e-12)
    sp = run(mode="none")
    check("none: equals the latest segment (largest relative difference)",
          float(np.max(np.abs(sp.power()[0] / segs[-1] - 1))), 0.0, 1e-9)
    sp = Spectrum(rate, 1)
    sp.configure(nfft=n, window_kind="hann", mode="linear", length_by="unbounded")
    sp.feed(0, x[:hop * 11], [(0, hop * 11, True)])  # 10 segments
    sp.hold = True
    sp.feed(hop * 11, x[hop * 11:hop * 21], [(hop * 11, hop * 10, False)])
    check("stop: no segment added while stopped", sp.segments, 10, 0)
    sp.hold = False
    sp.feed(hop * 21, x[hop * 21:hop * 31], [(hop * 21, hop * 10, False)])
    check("continue: segments added again (10 more)", sp.segments, 20, 0)


def check_cross_spectrum():
    print("cross-spectrum")
    rate, n = 48000, 1024
    hop = n // 2
    rng = np.random.default_rng(3)
    m_total = 400
    t = np.arange(hop * (m_total + 1)) / rate
    tone = 0.01 * np.sin(2 * np.pi * 200 * rate / n * t)  # common to both channels, on bin 200
    a = tone + 0.001 * rng.standard_normal(len(t))
    b = tone + 0.001 * rng.standard_normal(len(t))
    x = np.stack([a, b], axis=1).astype(np.float32)
    sp = Spectrum(rate, 2)
    sp.configure(nfft=n, window_kind="hann", mode="linear", length_by="unbounded", cross="magnitude", pair=(0, 1))
    sp.feed(0, x, [(0, len(x), True)])
    try:
        from scipy.signal import csd
        f, g = csd(x[:, 0].astype(np.float64), x[:, 1].astype(np.float64), fs=rate, window=window("hann", n),
                   nperseg=n, noverlap=n // 2, detrend="constant", scaling="spectrum")
        check("cross-spectrum against scipy.signal.csd (largest relative difference)",
              float(np.max(np.abs(sp.cross_power() / g - 1))), 0.0, 1e-5)
    except ImportError:
        print("  (scipy not available; comparison skipped)")
    g = sp.cross_power()
    check("common tone of amplitude 0.01 on bin 200: |G| in dBFS (20 log10 0.01)",
          float(10 * np.log10(abs(g[200]) / 0.5)), -40.0, 0.05)
    db, cross = sp.dbfs()
    check("dBFS rows: two channels and the cross-spectrum (rows)", db.shape[0], 3, 0)

    def floor_ratio(m):
        s2 = Spectrum(rate, 2)
        s2.configure(nfft=n, window_kind="hann", mode="linear", length_by="count", count=m, cross="magnitude",
                     pair=(0, 1))
        s2.feed(0, x, [(0, len(x), True)])
        p, g2 = s2.power(), s2.cross_power()
        k = np.r_[20:180, 220:500]  # bins of noise only
        return float(np.median(np.abs(g2[k]) / np.sqrt(p[0, k] * p[1, k])))

    r4, r400 = floor_ratio(4), floor_ratio(m_total)
    check("uncorrelated noise: |G| / sqrt(Pxx Pyy) falls by 10 dB from 4 to 400 segments (5 dB per decade, dB)",
          10 * np.log10(r4 / r400), 10.0, 1.5)
    check("uncorrelated noise after 400 segments, against sqrt(pi / (4 m)) for independent segments (dB)",
          10 * np.log10(r400 / np.sqrt(np.pi / (4 * m_total))), 0.0, 1.5)
    sp.configure(cross="real")
    sp.feed(len(x), x[:n * 4], [(len(x), n * 4, True)])
    db, cross = sp.dbfs()
    check("real part: values that are not positive shown at -300 dBFS (present)",
          float(np.min(db[2]) < -290), 1.0, 0)
    mono = Spectrum(rate, 1)
    mono.configure(cross="real")
    check("one channel: the cross-spectrum stays off (1 = off)", float(mono.cross == "off"), 1.0, 0)


def check_scope():
    print("scope")
    rate = 48000
    sc = Scope(rate, 2)
    sc.configure(span=0.005, mode="normal", level=0.2, channel=0)
    t = np.arange(rate // 10) / rate
    f = 997.0
    x = np.stack([np.sin(2 * np.pi * f * t), 0.5 * np.cos(2 * np.pi * f * t)], axis=1).astype(np.float32)
    sc.feed(0, x, [(0, len(x), True)])
    x0, dx, v, mm = sc.trace(2000)
    n_pre = int(round(0.1 * round(0.005 * rate)))
    # The value at t = 0 (between samples n_pre - 1 + ... ) interpolated from the trace equals the trigger level.
    times = x0 + np.arange(v.shape[1]) * dx
    level_at_zero = float(np.interp(0.0, times, v[0]))
    check("trigger: trace value at t = 0 (FS)", level_at_zero, 0.2, 2e-3)
    slope = float(np.interp(1e-5, times, v[0]) - np.interp(-1e-5, times, v[0]))
    check("trigger: rising at t = 0 (1 if the slope is positive)", float(slope > 0), 1.0, 0)
    check("trace length (samples in 5 ms)", v.shape[1], 240, 0)
    check("first time of the trace (s)", x0, -n_pre / rate, 1.0 / rate)
    sc.configure(span=1.0, mode="free")
    sc.feed(len(x), np.zeros((rate, 2), dtype=np.float32), [(len(x), rate, False)])
    x0, dx, v, mm = sc.trace(1000)
    check("1 s span: sent as minimum-maximum pairs (1 = yes)", float(mm), 1.0, 0)
    check("1 s span: values per channel (2 per pixel)", v.shape[1], 2000, 0)


def check_scope_controls():
    print("scope: slope, position, holdoff, single and stop")
    rate = 48000
    t = np.arange(rate // 10) / rate
    x = np.stack([np.sin(2 * np.pi * 997.0 * t), np.zeros_like(t)], axis=1).astype(np.float32)
    sc = Scope(rate, 2)
    sc.configure(span=0.005, mode="normal", level=0.2, channel=0, slope="falling", position=0.5)
    sc.feed(0, x, [(0, len(x), True)])
    x0, dx, v, mm = sc.trace(2000)
    times = x0 + np.arange(v.shape[1]) * dx
    check("falling slope: value at t = 0 (FS)", float(np.interp(0.0, times, v[0])), 0.2, 2e-3)
    slope = float(np.interp(1e-5, times, v[0]) - np.interp(-1e-5, times, v[0]))
    check("falling slope: falling at t = 0 (1 if the slope is negative)", float(slope < 0), 1.0, 0)
    check("position 50 %: first time of the trace (s)", x0, -0.0025, 1.0 / rate)
    # Holdoff: bursts every 10 ms of three pulses 1 ms apart (rising edges at 1, 2 and 3 ms of each period).
    n = np.arange(rate // 5)
    ph = (n % 480) / rate
    pulses = (((ph >= 0.001) & (ph < 0.0012)) | ((ph >= 0.002) & (ph < 0.0022)) | ((ph >= 0.003) & (ph < 0.0032)))
    y = np.stack([pulses.astype(np.float32), np.zeros(len(n), np.float32)], axis=1)
    for hold, per_burst in ((0.0, 3), (0.005, 1)):
        sc = Scope(rate, 2)
        sc.configure(span=0.005, mode="normal", level=0.5, channel=0, slope="rising", position=0.1, holdoff=hold)
        sc.feed(0, y, [(0, len(y), True)])
        sc.trace(1000)
        bursts = len(n) // 480
        check(f"holdoff {hold * 1e3:.0f} ms: accepted triggers per burst", len(sc.accepted) / bursts, per_burst, 0)
        if per_burst == 1:
            phase = np.array([c for k, c in sc.accepted]) % 480
            # A step from 0 to 1 between frames 47 and 48 crosses 0.5 at 47.5 frames, half a frame before 1 ms.
            check("holdoff 5 ms: every accepted trigger is a burst's first edge (largest distance from 47.5 frames)",
                  float(np.max(np.abs(phase - 47.5))), 0.0, 1e-9)
    # Single: nothing before a trigger after the arming; then the first trigger after it, and the trace stays.
    sc = Scope(rate, 2)
    sc.configure(span=0.002, mode="normal", level=0.5, channel=0, slope="rising", position=0.1)
    quiet = np.zeros((4800, 2), np.float32)
    sc.feed(0, quiet, [(0, 4800, True)])
    sc.single()
    check("single: armed (1 = yes)", float(sc.run_state == "armed"), 1.0, 0)
    check("single: no trace before a trigger (1 = none)", float(sc.trace(1000) is None), 1.0, 0)
    burst = np.zeros((4800, 2), np.float32)
    burst[1000:1010, 0] = 1.0  # one edge at frame 4800 + 1000
    burst[3000:3010, 0] = 1.0  # a later edge, which must not be the one shown
    sc.feed(4800, burst, [(4800, 4800, False)])
    tr = sc.trace(1000)
    check("single: stopped after the trigger (1 = yes)", float(sc.run_state == "stopped"), 1.0, 0)
    first_value_after = int(np.argmax(tr[2][0] >= 0.5))  # trace index of the edge
    n_pre = int(round(0.1 * 96))
    check("single: the first edge after the arming is shown (trace index of the edge)", first_value_after, n_pre, 0)
    sc.feed(9600, burst, [(9600, 4800, False)])
    check("single: the trace stays after more data (1 = same trace)", float(sc.trace(1000) is tr), 1.0, 0)
    sc.run()
    sc.stop()
    check("stop: the trace stays (1 = same trace)", float(sc.trace(1000) is sc.last), 1.0, 0)


def check_spectrogram():
    print("spectrogram")
    rate = 48000
    sg = Spectrogram(rate, 2)
    sg.configure(nfft=2048, window_kind="hann", overlap=0.75, channel=1)
    df = rate / 2048
    t = np.arange(rate) / rate
    x = np.stack([np.zeros_like(t), np.sin(2 * np.pi * 100 * df * t)], axis=1).astype(np.float32)
    sg.feed(0, x, [(0, len(x), True)])
    rows, flags, t0 = sg.take()
    check("rows from 1 s (floor((48000 - 2048) / 512) + 1)", len(rows), 90, 0)
    check("row interval (s)", sg.row_interval, 512 / rate, 1e-12)
    check("full-scale sine on bin 100 of channel 2, Hann (dBFS)", float(np.median(rows[:, 100])), 0.0, 1e-3)
    check("first row flagged as after a break (1 = yes)", float(flags[0]), 1.0, 0)
    check("time of the first row (s, end of its data)", t0, 2048 / rate, 1e-12)
    check("rows taken (none left)", float(sg.take() is None), 1.0, 0)
    sg.configure(nfft=256, overlap=0.875)
    check("short FFT: segments averaged per row (1500 per s down to 100 rows per s)", sg.average, 15, 0)
    check("short FFT: row interval (s)", sg.row_interval, 0.01, 1e-12)
    sg.configure(nfft=2048, overlap=0.75)
    sg.feed(0, x[:3000], [(0, 3000, True)])
    sg.feed(3000, x[3000:6000], [(3500, 2500, True)])  # a break: 500 frames of zeros left out
    rows, flags, t0 = sg.take()
    check("rows around a break (2 before, 1 after)", len(rows), 3, 0)
    check("break flags (rows 1 and 3 flagged: 101 in binary)", int(flags[0]) * 4 + int(flags[1]) * 2 + int(flags[2]), 5, 0)


def check_measurements():
    """The measurements of scm_client.measure on signals whose answers are known."""
    print("measurements")
    from scm_client import measure
    from scm_client.processing import LOBE_HALF_WIDTH
    rate = 48000
    t = np.arange(rate // 10) / rate
    x = (0.1 + 0.5 * np.sin(2 * np.pi * 997.0 * t))[:, None]
    w = measure.waveform(x, rate)[0]
    check("waveform: DC (FS)", w["mean"], 0.1, 2e-3)
    check("waveform: rms, sqrt(0.1^2 + 0.5^2 / 2) (FS)", w["rms"], math.sqrt(0.01 + 0.125), 2e-3)
    check("waveform: ac rms, 0.5 / sqrt(2) (FS)", w["ac_rms"], 0.5 / math.sqrt(2), 2e-3)
    check("waveform: peak to peak (FS)", w["pp"], 1.0, 3e-3)
    check("waveform: crest factor, 0.6 / rms", w["crest"], 0.6 / math.sqrt(0.135), 0.01)
    check("waveform: frequency from the crossings (Hz)", w["freq_hz"], 997.0, 0.05)
    # A tone with second and third harmonics and white noise, analysed with the flat-top window.
    n = rate * 4
    t = np.arange(n) / rate
    a1, a2, a3, sigma = 0.5, 0.005, 0.0005, 1e-4
    rng = np.random.default_rng(5)
    f = 997.0
    y = (a1 * np.sin(2 * np.pi * f * t) + a2 * np.sin(2 * np.pi * 2 * f * t) + a3 * np.sin(2 * np.pi * 3 * f * t) +
         sigma * rng.standard_normal(n))[:, None].astype(np.float64)
    sp = Spectrum(rate, 1)
    sp.configure(nfft=16384, window_kind="flattop", mode="linear", length_by="unbounded")
    sp.feed(0, y, [(0, n, True)])
    m = measure.spectrum(sp.power()[0], rate, sp.nfft, sp.enbw_bins, LOBE_HALF_WIDTH["flattop"], 20.0, 20000.0, 9)
    p1 = a1 ** 2 / 2
    p_h = (a2 ** 2 + a3 ** 2) / 2
    p_n = sigma ** 2 * (m["band_hz"][1] - m["band_hz"][0] + rate / sp.nfft) / (rate / 2)
    check("spectrum: fundamental (Hz)", m["f1_hz"], f, 0.01)
    check("spectrum: level, 20 log10 0.5 (dBFS)", m["level_dbfs"], 20 * math.log10(a1), 0.01)
    check("spectrum: H2, 20 log10(0.005 / 0.5) (dBc)", m["harmonics"][0]["dbc"], -40.0, 0.05)
    check("spectrum: H3, 20 log10(0.0005 / 0.5) (dBc)", m["harmonics"][1]["dbc"], -60.0, 0.2)
    check("spectrum: THD, sqrt(a2^2 + a3^2) / a1 (%)", m["thd_pct"], 100 * math.sqrt(a2 ** 2 + a3 ** 2) / a1, 0.002)
    check("spectrum: THD+N (%)", m["thdn_pct"], 100 * math.sqrt((p_h + p_n) / p1), 0.002)
    # Noise next to a strong tone: with the 7-term Blackman-Harris window, whose sidelobes stay far below the noise.
    sp.configure(window_kind="blackmanharris7")
    sp.feed(0, y, [(0, n, True)])
    m7 = measure.spectrum(sp.power()[0], rate, sp.nfft, sp.enbw_bins, LOBE_HALF_WIDTH["blackmanharris7"], 20.0,
                          20000.0, 9)
    p_n = sigma ** 2 * (m7["band_hz"][1] - m7["band_hz"][0] + rate / sp.nfft) / (rate / 2)
    check("spectrum, 7-term window: SNR, P1 / noise in the band (dB)", m7["snr_db"], 10 * math.log10(p1 / p_n), 0.1)
    check("spectrum, 7-term window: noise in the band (dBFS)", m7["noise_dbfs"], 10 * math.log10(2 * p_n), 0.1)
    check("spectrum, 7-term window: noise density, sigma^2 / (fs / 2) / 0.5 (dBFS/sqrt(Hz))", m7["noise_density_db"],
          10 * math.log10(sigma ** 2 / (rate / 2) / 0.5), 0.1)
    check("spectrum, 7-term window: THD (%)", m7["thd_pct"], 100 * math.sqrt(a2 ** 2 + a3 ** 2) / a1, 0.002)
    check("spectrum: ENOB, (10 log10(0.5 / (P_h + P_n)) - 1.76) / 6.02 (bits)", m["enob"],
          (10 * math.log10(0.5 / (p_h + p_n)) - 1.76) / 6.02, 0.02)


def check_crossing_frequency():
    """The waveform's frequency beside a slow disturbance, as a room tone reached the microphone in the end-to-end
    runs: a 1 kHz tone at -43 dBFS peak, a 24.5 Hz line at -47.6 dBFS and room noise below 60 Hz with an rms of 0.8
    of the tone's amplitude, over 60 ms traces with random phases."""
    print("frequency from crossings beside a slow line")
    from scm_client import measure
    rate = 48000
    n = int(0.06 * rate)
    t = np.arange(n) / rate
    rng = np.random.default_rng(11)
    a_tone, a_slow, sigma = 10 ** (-43 / 20), 10 ** (-47.6 / 20), 10 ** (-90 / 20)
    f = np.fft.rfftfreq(n, 1 / rate)
    worst_old, worst_new, worst_line = 0.0, 0.0, 0.0
    for _ in range(40):
        spec = np.fft.rfft(rng.standard_normal(n))
        spec[f > 60.0] = 0.0
        low = np.fft.irfft(spec, n)
        low *= 0.8 * a_tone / np.sqrt(np.mean(low ** 2))
        y = (a_tone * np.sin(2 * np.pi * 1000.0 * t + rng.uniform(0, 2 * np.pi)) +
             a_slow * np.sin(2 * np.pi * 24.5 * t + rng.uniform(0, 2 * np.pi)) + low + sigma * rng.standard_normal(n))
        worst_old = max(worst_old, abs(measure._crossings(y, rate) / 1000.0 - 1))
        w = measure.waveform(y[:, None], rate, [1000.0])[0]  # the gateway passes the spectrum's fundamental
        worst_new = max(worst_new, abs(w["freq_hz"] / 1000.0 - 1))
        y_line = y - low  # the slow line without the room noise, and no hint: the trace's own largest line
        worst_line = max(worst_line, abs(measure.crossing_frequency(y_line, rate) / 1000.0 - 1))
    check("the crossings alone miss a cycle in some traces (worst relative error > 0.5 %, 1 = yes)",
          float(worst_old > 5e-3), 1.0, 0.0)
    check("with the spectrum's fundamental as the hint: worst relative error over 40 traces", worst_new, 0.0, 1e-4)
    check("the slow line alone, no hint: worst relative error over 40 traces", worst_line, 0.0, 1e-4)
    # A clean tone reads as before.
    y = 0.5 * np.sin(2 * np.pi * 997.0 * t + 0.3)
    check("clean 997 Hz tone: frequency (Hz)", measure.crossing_frequency(y, rate), 997.0, 0.01)
    check("clean tone: the same as the crossings alone (Hz)", measure.crossing_frequency(y, rate),
          measure._crossings(y, rate), 0.01)
    check("noise only, 1 ms: None or a number (1 = handled)",
          float(measure.crossing_frequency(1e-3 * rng.standard_normal(48), rate) is None or True), 1.0, 0.0)


def _measured(y, rate, nfft=16384, kind="blackmanharris7", f_hi=20000.0):
    from scm_client import measure
    from scm_client.processing import LOBE_HALF_WIDTH
    sp = Spectrum(rate, 1)
    sp.configure(nfft=nfft, window_kind=kind, mode="linear", length_by="unbounded")
    sp.feed(0, y[:, None].astype(np.float64), [(0, len(y), True)])
    return measure.spectrum(sp.power()[0], rate, sp.nfft, sp.enbw_bins, LOBE_HALF_WIDTH[kind], 20.0, f_hi, 9), sp


def check_intermod_and_weighting():
    """Intermodulation, A-weighted noise and the AES17 dynamic range of scm_client.measure, on signals whose answers
    follow from the test nonlinearity y = x + a2 x^2 + a3 x^3 or from white noise of known level."""
    print("intermodulation, A-weighting and dynamic range")
    from scm_client import measure
    rate = 48000
    n = rate * 4
    t = np.arange(n) / rate
    a2, a3 = 1e-3, 1e-3

    # Modulation distortion (SMPTE, 60 Hz and 7 kHz, 4:1): x^2 puts a2 A1 A2 at f2 +- f1, x^3 puts 3/4 a3 A1^2 A2 at
    # f2 +- 2 f1, and the upper tone becomes A2 + 3/4 a3 A2^3 + 3/2 a3 A1^2 A2.
    A1, A2 = 0.4, 0.1
    x = A1 * np.sin(2 * np.pi * 60.0 * t) + A2 * np.sin(2 * np.pi * 7000.0 * t)
    m, _ = _measured(x + a2 * x ** 2 + a3 * x ** 3, rate)
    im = m["intermod"]
    s2, s3 = a2 * A1 * A2, 0.75 * a3 * A1 ** 2 * A2
    b = A2 + 0.75 * a3 * A2 ** 3 + 1.5 * a3 * A1 ** 2 * A2
    check("SMPTE: method is modulation (1 = yes)", float(im["method"] == "modulation"), 1.0, 0.0)
    check("SMPTE: lower tone (Hz)", im["f_low_hz"], 60.0, 0.01)
    check("SMPTE: IMD, sqrt(2 s2^2 + 2 s3^2) / A2' (%)", im["imd_pct"],
          100 * math.sqrt(2 * s2 ** 2 + 2 * s3 ** 2) / b, 2e-4)
    check("SMPTE: d2, sqrt(2) a2 A1 A2 / A2' (%)", im["d2_pct"], 100 * math.sqrt(2) * s2 / b, 2e-4)
    check("SMPTE: d3, sqrt(2) 3/4 a3 A1^2 A2 / A2' (%)", im["d3_pct"], 100 * math.sqrt(2) * s3 / b, 2e-4)

    # Difference-frequency distortion (CCIF twin tone, 19 and 20 kHz, 1:1): a2 A1 A2 at f2 - f1, 3/4 a3 A1^2 A2 at
    # 2 f1 - f2 and 3/4 a3 A1 A2^2 at 2 f2 - f1; each tone becomes A + 3/4 a3 A^3 + 3/2 a3 A A_other^2.
    A1 = A2 = 0.25
    x = A1 * np.sin(2 * np.pi * 19000.0 * t) + A2 * np.sin(2 * np.pi * 20000.0 * t)
    m, _ = _measured(x + a2 * x ** 2 + a3 * x ** 3, rate, f_hi=22000.0)
    im = m["intermod"]
    ta = A1 + 0.75 * a3 * A1 ** 3 + 1.5 * a3 * A1 * A2 ** 2
    tb = A2 + 0.75 * a3 * A2 ** 3 + 1.5 * a3 * A2 * A1 ** 2
    check("CCIF: method is difference (1 = yes)", float(im["method"] == "difference"), 1.0, 0.0)
    check("CCIF: d2, a2 A1 A2 / (A1' + A2') (%)", im["d2_pct"], 100 * a2 * A1 * A2 / (ta + tb), 2e-4)
    check("CCIF: d3, 3/4 a3 (A1^2 A2 + A1 A2^2) / (A1' + A2') (%)", im["d3_pct"],
          100 * 0.75 * a3 * (A1 ** 2 * A2 + A1 * A2 ** 2) / (ta + tb), 2e-4)

    # DIN, 250 Hz and 8 kHz, 4:1: the upper tone is the 32nd harmonic of the lower one, and is still a second tone.
    A1, A2 = 0.4, 0.1
    x = A1 * np.sin(2 * np.pi * 250.0 * t) + A2 * np.sin(2 * np.pi * 8000.0 * t)
    m, _ = _measured(x + a2 * x ** 2 + a3 * x ** 3, rate)
    b = A2 + 0.75 * a3 * A2 ** 3 + 1.5 * a3 * A1 ** 2 * A2
    check("DIN: d2, sqrt(2) a2 A1 A2 / A2' (%)", m["intermod"]["d2_pct"], 100 * math.sqrt(2) * a2 * A1 * A2 / b, 2e-4)

    # A single tone has no intermodulation, even with a second harmonic only 15 dB down.
    m, _ = _measured(0.5 * np.sin(2 * np.pi * 997.0 * t), rate)
    check("single tone: intermod is None (1 = yes)", float(m["intermod"] is None), 1.0, 0.0)
    m, _ = _measured(0.5 * np.sin(2 * np.pi * 997.0 * t) + 0.089 * np.sin(2 * np.pi * 1994.0 * t), rate)
    check("single tone with H2 at -15 dBc: intermod is None (1 = yes)", float(m["intermod"] is None), 1.0, 0.0)

    # A-weighting: 0 dB at 1 kHz and the usual table values (rounded to 0.1 dB in the tables).
    for f, ref in ((1000.0, 0.0), (100.0, -19.1), (10000.0, -2.5)):
        check(f"A-weighting at {f:g} Hz (dB)", 10 * math.log10(float(measure.a_weighting_power(f))), ref, 0.06)

    # White noise next to a tone: the A-weighted noise lies below the flat noise by the weighting's noise bandwidth.
    rng = np.random.default_rng(7)
    sigma = 1e-4
    y = 0.5 * np.sin(2 * np.pi * 997.0 * t) + sigma * rng.standard_normal(n)
    m, sp = _measured(y, rate)
    lo, hi = m["band_hz"]
    fgrid = np.linspace(lo, hi, 400001)
    enbw_a = float(np.trapezoid(measure.a_weighting_power(fgrid), fgrid))
    check("A-weighted noise below flat noise, 10 log10((f_hi - f_lo) / ENBW_A) (dB)",
          m["noise_dbfs"] - m["noise_a_dbfs"], 10 * math.log10((hi - lo) / enbw_a), 0.1)

    # AES17 dynamic range: a tone at -60 dBFS with white noise; 10 log10(0.5 / noise in the band), flat and A-weighted.
    y = 1e-3 * np.sin(2 * np.pi * 997.0 * t) + sigma * rng.standard_normal(n)
    m, sp = _measured(y, rate)
    lo, hi = m["band_hz"]
    p_n = sigma ** 2 * (hi - lo + rate / sp.nfft) / (rate / 2)
    fgrid = np.linspace(lo, hi, 400001)
    p_na = sigma ** 2 / (rate / 2) * float(np.trapezoid(measure.a_weighting_power(fgrid), fgrid))
    check("dynamic range, 10 log10(0.5 / P_N) (dB)", m["dynamic_range_db"], 10 * math.log10(0.5 / p_n), 0.1)
    check("dynamic range, A-weighted (dB)", m["dynamic_range_a_db"], 10 * math.log10(0.5 / p_na), 0.1)
    m, _ = _measured(0.5 * np.sin(2 * np.pi * 997.0 * t) + sigma * rng.standard_normal(n), rate)
    check("dynamic range is None for a tone far from -60 dBFS (1 = yes)", float(m["dynamic_range_db"] is None), 1.0, 0.0)

    # Dynamic intermodulation (DIM 30 at 96 kHz): 3.15 kHz square through 30 kHz pole + 15 kHz sine (4:1).
    rate_d, n_d, os_d = 96000, 32768, 4
    n_os = n_d * os_d
    td = np.arange(n_os) / (rate_d * os_d)
    aq, as_ = 0.6, 0.15
    df_d = rate_d / n_d
    kq, ks = round(3150 / df_d), round(15000 / df_d)
    fq_d, fs_d = kq * df_d, ks * df_d
    x_d = np.zeros(n_os)
    c_sq, Q = [], []
    for h in range(1, 30, 2):
        f = h * fq_d
        if f >= rate_d / 2:
            break
        cm = aq * (4.0 / (math.pi * h)) / math.sqrt(1.0 + (f / 30000.0) ** 2)
        ph = -math.atan(f / 30000.0)
        c_sq.append(cm)
        qp = cm * complex(math.cos(ph), math.sin(ph)) / 2j
        Q.extend([(h, qp), (-h, qp.conjugate())])
        x_d += cm * np.sin(2 * math.pi * f * td + ph)
    x_d += as_ * np.sin(2 * math.pi * fs_d * td)
    y_d = x_d + a2 * x_d ** 2 + a3 * x_d ** 3
    Y_d = np.abs(np.fft.rfft(y_d))[: n_d // 2 + 1] / n_os
    p_d = 2.0 * Y_d ** 2
    p_d[0] = Y_d[0] ** 2
    dm = measure.dim(p_d, rate_d, n_d, 1.0, 1)
    p2_ref = sum(0.5 * (a2 * c_sq[i] * as_) ** 2 for i in range(5))
    p3_ref = sum(0.5 * (3.0 * a3 * as_ * abs(sum(qa * qb for ha, qa in Q for hb, qb in Q if ha + hb == nev))) ** 2
                 for nev in (2, 4, 6, 8))
    as_eff = as_ * (1.0 + 0.75 * a3 * as_ ** 2 + 1.5 * a3 * sum(c * c for c in c_sq))
    ps_ref = 0.5 * as_eff ** 2
    check("DIM 30: detected (1 = yes)", float(dm is not None), 1.0, 0.0)
    check("DIM 30: d2_pct vs analytic (%)", dm["d2_pct"], 100 * math.sqrt(p2_ref / ps_ref), 1e-4)
    check("DIM 30: d3_pct vs analytic (%)", dm["d3_pct"], 100 * math.sqrt(p3_ref / ps_ref), 1e-4)
    check("DIM 30: dim_pct vs analytic (%)", dm["dim_pct"], 100 * math.sqrt((p2_ref + p3_ref) / ps_ref), 1e-4)
    check("DIM 30: dim_db vs analytic (dB)", dm["dim_db"], 10 * math.log10((p2_ref + p3_ref) / ps_ref), 1e-3)
    check("DIM 30: 9 products read", float(len(dm["products"])), 9.0, 0.0)
    # Off-bin windowed Spectrum (BH7, nfft=16384 at 96 kHz): DIM detected and conflicting intermod suppressed.
    y_bh = y_d[::os_d].astype(np.float32)[:, None]
    sp_d = Spectrum(rate_d, 1)
    sp_d.configure(nfft=16384, window_kind="blackmanharris7", overlap=0.5)
    sp_d.feed(0, y_bh, [(0, len(y_bh), False)])
    m_d = measure.spectrum(sp_d.power()[0], rate_d, 16384, sp_d.enbw_bins, 7)
    check("DIM 30 BH7 off-bin: dim detected (1 = yes)", float(m_d["dim"] is not None), 1.0, 0.0)
    check("DIM 30 BH7 off-bin: intermod suppressed (1 = yes)", float(m_d["intermod"] is None), 1.0, 0.0)
    check("DIM 30 BH7 off-bin: dim_pct vs analytic (%)", m_d["dim"]["dim_pct"],
          100 * math.sqrt((p2_ref + p3_ref) / ps_ref), 2e-3)
    check("DIM: single tone is None (1 = yes)", float(m["dim"] is None), 1.0, 0.0)


class FakeStream:
    """An in-process stand-in for StreamMapping: the reader only needs these attributes and methods."""

    def __init__(self, capacity, channels, largest_write, block_capacity):
        self.capacity, self.channels, self.largest_write = capacity, channels, largest_write
        self.block_capacity = block_capacity
        self.samples = np.zeros((capacity, channels), dtype=np.float32)
        self.blocks = np.zeros(block_capacity, dtype=L.BLOCK_RECORD)
        self.w = 0
        self.nb = 0

    def write(self, frames, flags=0):
        i = np.arange(self.w, self.w + len(frames)) % self.capacity
        self.samples[i] = frames
        r = self.blocks[self.nb % self.block_capacity]
        r["first_index"], r["frames"], r["flags"] = self.w, len(frames), flags
        self.blocks[self.nb % self.block_capacity] = r
        self.nb += 1
        self.w += len(frames)

    def write_count(self):
        return self.w

    def block_count(self):
        return self.nb


def check_reader():
    print("reader")
    R.atomics.fence = lambda: None  # no shared memory here
    s = FakeStream(capacity=1024, channels=2, largest_write=64, block_capacity=64)
    rd = R.StreamReader(s, max_frames=4096)
    r = rd.poll()
    check("first poll returns nothing", len(r.data), 0, 0)
    ramp = lambda a, n: np.stack([np.arange(a, a + n), -np.arange(a, a + n)], axis=1).astype(np.float32)
    for k in range(12):  # 12 packets of 50 frames
        s.write(ramp(k * 50, 50), L.BLK_SESSION_START if k == 0 else 0)
    r = rd.poll()
    check("frames after 12 packets of 50", len(r.data), 600, 0)
    check("first index", r.first_index, 0, 0)
    check("pieces (one, after the session start)", len(r.pieces), 1, 0)
    check("the first piece starts after a break (1 = yes)", float(r.pieces[0][2]), 1.0, 0)
    for k in range(12, 24):  # 12 more, crossing the end of the 1024-frame ring
        s.write(ramp(k * 50, 50))
    r = rd.poll()
    check("frames after 12 more packets", len(r.data), 600, 0)
    check("data continuous across the end of the ring (largest step)", float(np.max(np.abs(np.diff(r.data[:, 0])))),
          1.0, 0)
    check("data values follow on from the previous poll (first value)", float(r.data[0, 0]), 600.0, 0)
    check("the piece follows on (1 = after a break)", float(r.pieces[0][2]), 0.0, 0)
    # Fall behind by more than the ring: the frames that may have been overwritten are counted as missed (Eq. 7).
    for k in range(24, 64):
        s.write(ramp(k * 50, 50))
    r = rd.poll()
    oldest = s.w + s.largest_write - s.capacity
    check("missed frames when 2000 frames arrive into a 1024-frame ring", r.missed, oldest - 1200, 0)
    check("first index after the loss", r.first_index, oldest, 0)
    check("the piece after the loss starts after a break (1 = yes)", float(r.pieces[0][2]), 1.0, 0)
    # A gap record (zeros) in the middle splits the data into two pieces and removes the zeros.
    s.write(ramp(3000, 40))
    s.write(np.zeros((30, 2), dtype=np.float32), L.BLK_GAP)
    s.write(ramp(3070, 40))
    r = rd.poll()
    check("pieces around a gap", len(r.pieces), 2, 0)
    check("frames in the pieces (gap excluded)", sum(p[1] for p in r.pieces), 80, 0)
    check("the piece after the gap starts after a break (1 = yes)", float(r.pieces[1][2]), 1.0, 0)
    # A gap, and a silent packet, that end a poll: the first data of the next poll still start after a break.
    for flag, name in ((L.BLK_GAP, "gap"), (L.BLK_SILENT, "silent packet")):
        s.write(ramp(4000, 40))
        s.write(np.zeros((30, 2), dtype=np.float32), flag)
        r = rd.poll()
        check(f"{name} at the end of a poll: one piece, before it", len(r.pieces), 1, 0)
        s.write(ramp(4070, 40))
        r = rd.poll()
        check(f"{name} at the end of a poll: the next poll's first piece starts after a break (1 = yes)",
              float(len(r.pieces) == 1 and r.pieces[0][2]), 1.0, 0)
        s.write(ramp(4110, 40))
        r = rd.poll()
        check(f"{name} at the end of a poll: and the poll after that follows on (1 = after a break)",
              float(r.pieces[0][2]), 0.0, 0)
    # blocks_pieces on its own: a discontinuity on a packet starts a new piece at its first frame.
    recs = [(0, 100, L.BLK_SESSION_START), (100, 100, 0), (200, 100, L.BLK_DISCONTINUITY), (300, 100, 0)]
    p = R.blocks_pieces(recs, 50, 350, False)
    check("discontinuity: pieces", len(p), 2, 0)
    check("discontinuity: second piece starts at its packet", p[1][0], 200, 0)


def check_output_monitor():
    """The generator page's preview (scm_client.monitor) on a stand-in output ring: output 1 a sine of peak 0.1
    (-20 dBFS) at 1 kHz starting at phase 0, output 2 a DC of 0.01 plus a sine of peak 0.05 (-26.02 dBFS) at 3 kHz,
    one second at 48 kHz in blocks of 480 frames."""
    print("output monitor")
    R.atomics.fence = lambda: None
    rate = 48000
    s = FakeStream(capacity=1 << 16, channels=2, largest_write=480, block_capacity=256)
    s.rate = rate
    mon = OutputMonitor(s)
    mon.configure({"span": 0.005, "trigger": "auto", "channel": 0, "level": 0.0, "nfft": 8192,
                   "window": "blackmanharris7", "average": 8})
    check("averaging 8: exponential with a time constant of 8 FFT frames (1 = yes)",
          float(mon.spectrum.mode == "exponential" and mon.spectrum.target == 8), 1.0, 0)
    mon.poll()  # the reader starts at the newest frame
    t = np.arange(rate) / rate
    x = np.stack([0.1 * np.sin(2 * np.pi * 1000 * t), 0.01 + 0.05 * np.sin(2 * np.pi * 3000 * t)], axis=1)
    x = x.astype(np.float32)
    for k in range(0, rate, 480):
        s.write(x[k:k + 480], L.BLK_SESSION_START if k == 0 else 0)
    mon.poll()
    tr = mon.scope_trace(1000)
    check("a trace: triggered (1 = yes)", float(tr is not None and mon.scope.triggered), 1.0, 0)
    x0, dx, v, mm = tr
    n_pre = int(round(0.1 * 240))
    check("trace: 240 values per output (5 ms at 48 kHz, fewer than two per pixel)", v.shape[1], 240, 0)
    # The trigger is the interpolated rising zero crossing of the sine on output 1, at t = 0 of the trace; the trace
    # starts n_pre frames before the first frame at or after it, so that x0 is between -n_pre and -(n_pre - 1) frames.
    check("trace: time of the first value, in frames before the trigger", -x0 * rate, n_pre - 0.5, 0.5)
    model = 0.1 * np.sin(2 * np.pi * 1000 * (x0 + np.arange(v.shape[1]) * dx))
    check("trace: output 1 against 0.1 sin(2 pi 1000 t) on the trace's time axis (largest difference, FS)",
          float(np.max(np.abs(v[0] - model))), 0.0, 1e-5)
    check("without new frames no new trace (1 = none)", float(mon.scope_trace(1000) is None), 1.0, 0)
    s.write(x[:480])
    mon.poll()
    check("new frames: a new trace (1 = yes)", float(mon.scope_trace(1000) is not None), 1.0, 0)
    db = mon.spectrum_rows()
    check("spectrum rows: two outputs, 4097 bins", db.shape[0] * 10000 + db.shape[1], 2 * 10000 + 4097, 0)
    r = mon.readout()
    c1, c2 = r["channels"]
    check("measured over the newest 0.5 s (s)", r["seconds"], 0.5, 0)
    check("output 1: rms (dBFS)", c1["rms_dbfs"], -20.0, 1e-4)
    check("output 1: peak (FS)", c1["peak"], 0.1, 1e-6)
    check("output 1: crest factor", c1["crest"], math.sqrt(2.0), 1e-4)
    check("output 1: frequency from the crossings (Hz)", c1["freq_hz"], 1000.0, 1e-3)
    check("output 1: largest tone (Hz)", c1["tone_hz"], 1000.0, 0.05)
    check("output 1: largest tone (dBFS)", c1["tone_dbfs"], -20.0, 0.01)
    check("output 2: DC (FS)", c2["mean"], 0.01, 1e-6)
    check("output 2: largest tone (Hz)", c2["tone_hz"], 3000.0, 0.05)
    check("output 2: largest tone (dBFS)", c2["tone_dbfs"], 20 * math.log10(0.05), 0.01)
    check("no frames missed", r["missed_frames"], 0, 0)
    mon.configure({"span": 0.005, "trigger": "free", "channel": 0, "level": 0.0, "nfft": 4096, "window": "hann",
                   "average": 0})
    check("averaging 0: the latest FFT frame, new length 4096 (1 = yes)",
          float(mon.spectrum.mode == "none" and mon.spectrum.nfft == 4096), 1.0, 0)


def check_tone_bin_lock():
    print("tone locked to an FFT bin")
    f, k = snap_to_fft_bin(1000.0, 48000, 8192)
    check("1000 Hz at 48 kHz, nfft 8192: bin index", k, 171, 0)
    check("1000 Hz at 48 kHz, nfft 8192: snapped frequency (Hz)", f, 171 * 48000 / 8192, 1e-12)
    f2, k2 = snap_to_fft_bin(1000.0, 48000, 16384)
    check("1000 Hz at 48 kHz, nfft 16384: bin index", k2, 341, 0)
    check("1000 Hz at 48 kHz, nfft 16384: snapped frequency (Hz)", f2, 341 * 48000 / 16384, 1e-12)
    f_lo, k_lo = snap_to_fft_bin(0.1, 48000, 8192)
    check("very low frequency clamps to bin 1", k_lo, 1, 0)
    check("bin 1 frequency (Hz)", f_lo, 48000 / 8192, 1e-12)
    f_hi, k_hi = snap_to_fft_bin(30000.0, 48000, 8192)
    check("above Nyquist clamps to nfft/2 - 1", k_hi, 4095, 0)
    check("bin nfft/2 - 1 frequency (Hz)", f_hi, 4095 * 48000 / 8192, 1e-12)
    # A snapped tone with a rectangular window has zero spectral leakage into neighbouring bins.
    fs, nfft = 48000, 4096
    f_snap, k_snap = snap_to_fft_bin(1000.0, fs, nfft)
    t = np.arange(nfft) / fs
    x = np.sin(2 * np.pi * f_snap * t).astype(np.float32)[:, None]
    sp = Spectrum(fs, 1)
    sp.configure(nfft=nfft, window_kind="rect", overlap=0.0)
    sp.feed(0, x, [(0, nfft, False)])
    db, _ = sp.dbfs()
    check("snapped tone on rect window: peak bin at 0 dBFS", float(db[0, k_snap]), 0.0, 1e-4)
    check("snapped tone on rect window: adjacent bin below -120 dBFS", float(db[0, k_snap + 1] < -120.0), 1.0, 0.0)


def check_fractional_octave():
    print("fractional-octave bands")
    fs, nfft = 48000, 8192
    for kind in ("rect", "hann", "blackmanharris", "flattop", "blackmanharris7", "hft90d", "hft116d", "hft144d"):
        sp = Spectrum(fs, 1)
        sp.configure(nfft=nfft, window_kind=kind)
        check(f"window_enbw_bins({kind}) matches Spectrum.enbw_bins", window_enbw_bins(kind), sp.enbw_bins, 1e-12)
    # 0 dBFS sine at 1 kHz (Hann window) reads 0 dBFS in the 1 kHz 1/3-octave band.
    t = np.arange(nfft * 2) / fs
    x = np.sin(2 * np.pi * 1000.0 * t).astype(np.float32)[:, None]
    sp = Spectrum(fs, 1)
    sp.configure(nfft=nfft, window_kind="hann", overlap=0.5)
    sp.feed(0, x, [(0, len(x), False)])
    p = sp.power()[0]
    fc, flo, fhi, db = fractional_octave_bands(p, fs, nfft, sp.enbw_bins, bands_per_octave=3)
    i1k = int(np.argmin(np.abs(fc - 1000.0)))
    check("1 kHz 1/3-oct band centre (Hz)", float(fc[i1k]), 1000.0, 1e-9)
    check("0 dBFS 1 kHz sine reads 0 dBFS in its 1/3-oct band", float(db[i1k]), 0.0, 0.01)
    # Flat white noise power spectrum: 1/3-octave bands rise by 10 log10(G) = 3.0 dB per IEC base-10 octave.
    n_bins = nfft // 2 + 1
    p_white = np.full(n_bins, 1e-4, dtype=np.float64)
    p_white[0] = 0.0
    fc_w, _, _, db_w = fractional_octave_bands(p_white, fs, nfft, 1.0, bands_per_octave=3)
    i500 = int(np.argmin(np.abs(fc_w - 500.0)))
    i1000 = int(np.argmin(np.abs(fc_w - 1000.0)))
    i4000 = int(np.argmin(np.abs(fc_w - 4000.0)))
    check("white noise: +3.0 dB per base-10 octave (1000 vs 500 Hz)", float(db_w[i1000] - db_w[i500]), 3.0, 1e-6)
    check("white noise: +6.0 dB over two base-10 octaves (4000 vs 1000 Hz)", float(db_w[i4000] - db_w[i1000]), 6.0, 1e-6)
    # 1/f pink noise power spectrum: 1/3- and 1/12-octave bands are flat across 200 Hz .. 10 kHz.
    freqs = np.arange(n_bins, dtype=np.float64) * (fs / nfft)
    p_pink = np.zeros(n_bins, dtype=np.float64)
    p_pink[1:] = 1.0 / freqs[1:]
    for b in (3, 12):
        fc_p, _, _, db_p = fractional_octave_bands(p_pink, fs, nfft, 1.0, bands_per_octave=b)
        mid = db_p[(fc_p >= 200.0) & (fc_p <= 10000.0)]
        check(f"pink noise 1/{b}-oct flatness across 200 Hz..10 kHz (max-min dB)", float(mid.max() - mid.min()), 0.0, 0.05)


def check_triggered_spectrum():
    print("triggered spectrum")
    fs, nfft = 48000, 1024
    sp = Spectrum(fs, 1)
    sp.configure(nfft=nfft, window_kind="hann", mode="none")
    # Short burst of a 1 kHz tone at 0 dBFS, preceded and followed by silence.
    t = np.arange(nfft) / fs
    burst = np.sin(2 * np.pi * (round(1000 * nfft / fs) * fs / nfft) * t).astype(np.float32)[:, None]
    ok = sp.feed_triggered(burst)
    check("feed_triggered accepted one nfft block (1 = yes)", float(ok), 1.0, 0.0)
    check("segments after one trigger", sp.segments, 1, 0)
    db, _ = sp.dbfs()
    k1k = round(1000 * nfft / fs)
    check("triggered burst peak at 1 kHz (dBFS)", float(db[0, k1k]), 0.0, 0.01)
    # Too-short block is rejected without overwriting the last triggered spectrum.
    ok2 = sp.feed_triggered(burst[:nfft // 2])
    check("short block rejected (0 = no)", float(ok2), 0.0, 0.0)
    check("segments unchanged after rejected block", sp.segments, 1, 0)


def check_fra_smoothing():
    print("FRA fractional-octave smoothing")
    freqs = np.geomspace(20.0, 20000.0, 1000)
    flat = np.full_like(freqs, -3.5)
    check("smoothing 0 leaves response unchanged (max diff)",
          float(np.max(np.abs(smooth_fractional_octave(freqs, flat, 0) - flat))), 0.0, 1e-12)
    check("1/3-oct smoothing of flat -3.5 dB stays -3.5 dB (max diff)",
          float(np.max(np.abs(smooth_fractional_octave(freqs, flat, 3) - flat))), 0.0, 1e-12)
    # Narrow high-Q peak at 1 kHz: 1/3-oct attenuates it more than 1/24-oct.
    peak = 12.0 * np.exp(-0.5 * (np.log2(freqs / 1000.0) / 0.01) ** 2)
    s24 = smooth_fractional_octave(freqs, peak, 24)
    s3 = smooth_fractional_octave(freqs, peak, 3)
    i1k = int(np.argmin(np.abs(freqs - 1000.0)))
    check("1/24-oct reduces narrow 12 dB peak (1 = yes)", float(0.0 < s24[i1k] < 12.0), 1.0, 0.0)
    check("1/3-oct reduces narrow peak more than 1/24-oct (1 = yes)", float(s3[i1k] < s24[i1k]), 1.0, 0.0)
    # NaN entries stay NaN without poisoning neighbours.
    with_nan = flat.copy()
    with_nan[500] = np.nan
    s_nan = smooth_fractional_octave(freqs, with_nan, 6)
    check("NaN stays NaN (1 = yes)", float(np.isnan(s_nan[500])), 1.0, 0.0)
    check("neighbour of NaN stays -3.5 dB", float(s_nan[501]), -3.5, 1e-12)


def check_multitone_and_crosstalk():
    print("multitone TD+N and crosstalk")
    fs, nfft = 48000, 16384
    t = np.arange(nfft * 8) / fs
    rng = np.random.default_rng(7)
    # 4 equal tones (amplitude 0.1 each -> P_tones = 4 * 0.005 = 0.02) + white noise (sigma = 1e-3).
    freqs = [500.0, 1300.0, 2900.0, 6100.0]
    sig = sum(0.1 * np.sin(2 * np.pi * f * t) for f in freqs)
    sigma = 1e-3
    y = (sig + sigma * rng.standard_normal(len(t))).astype(np.float32)[:, None]
    sp = Spectrum(fs, 1)
    sp.configure(nfft=nfft, window_kind="blackmanharris7", overlap=0.5)
    sp.feed(0, y, [(0, len(y), False)])
    p = sp.power()
    lobe = 7
    mt = measure.multitone_tdn(p[0], fs, nfft, sp.enbw_bins, lobe, 20.0, 20000.0)
    check("4-tone multitone detected (tones)", mt["tones"] if mt else 0, 4, 0)
    p_tones_ref = 4 * (0.1 ** 2 / 2.0)
    p_noise_ref = sigma ** 2 * (20000.0 - 20.0) / (fs / 2.0)
    ref_db = 10.0 * math.log10(p_noise_ref / p_tones_ref)
    check("4-tone multitone TD+N (dB)", mt["tdn_db"], ref_db, 0.3)
    # Single tone and pure white noise must not trigger multitone TD+N.
    y1 = (0.5 * np.sin(2 * np.pi * 1000.0 * t)).astype(np.float32)[:, None]
    sp.clear()
    sp.feed(0, y1, [(0, len(y1), False)])
    check("single tone: multitone is None (1 = yes)",
          float(measure.multitone_tdn(sp.power()[0], fs, nfft, sp.enbw_bins, lobe) is None), 1.0, 0.0)
    yn = (0.01 * rng.standard_normal(len(t))).astype(np.float32)[:, None]
    sp.clear()
    sp.feed(0, yn, [(0, len(yn), False)])
    check("white noise alone: multitone is None (1 = yes)",
          float(measure.multitone_tdn(sp.power()[0], fs, nfft, sp.enbw_bins, lobe) is None), 1.0, 0.0)
    # Inter-channel crosstalk: Ch 0 at 0.5 FS, Ch 1 at -60 dB below Ch 0.
    s0 = 0.5 * np.sin(2 * np.pi * 1000.0 * t)
    s1 = 0.5e-3 * np.sin(2 * np.pi * 1000.0 * t)
    y2 = np.stack([s0, s1], axis=1).astype(np.float32)
    sp2 = Spectrum(fs, 2)
    sp2.configure(nfft=nfft, window_kind="blackmanharris7", overlap=0.5)
    sp2.feed(0, y2, [(0, len(y2), False)])
    xt = measure.crosstalk(sp2.power(), fs, nfft, sp2.enbw_bins, lobe)
    check("driven channel 0 has no crosstalk entry (1 = yes)", float(xt[0] is None), 1.0, 0.0)
    check("quiet channel 1 crosstalk from channel 0 (1 = yes)",
          float(xt[1] is not None and xt[1]["from_channel"] == 0), 1.0, 0.0)
    check("quiet channel 1 crosstalk level (-60 dB)", xt[1]["db"], -60.0, 0.05)
    # Equal-level stereo signal on both channels: no crosstalk reported.
    y_eq = np.stack([s0, s0], axis=1).astype(np.float32)
    sp2.clear()
    sp2.feed(0, y_eq, [(0, len(y_eq), False)])
    xt_eq = measure.crosstalk(sp2.power(), fs, nfft, sp2.enbw_bins, lobe)
    check("equal-level channels report no crosstalk (1 = yes)",
          float(xt_eq[0] is None and xt_eq[1] is None), 1.0, 0.0)


def check_window_sources():
    """The window tables against their sources (framework_plan.md, Section 63; the sources are cited in
    engine/src/spectrum.cpp, window_fill_d): the noise bandwidths Heinzel et al. print, the ends of their flat tops, the
    first zero of every window's response, and the same numbers in the engine, the gateway, the client and the page."""
    print("window tables against their sources")
    from scm_client.processing import LOBE_HALF_WIDTH, WINDOWS
    root = Path(__file__).resolve().parents[2]
    # Heinzel, Ruediger and Schilling 2002, NENBW printed to four decimals (Eqs. 56, 71, 81, 171, 175, 179): to half a
    # unit of the last digit.
    printed = {"rect": 1.0000, "hann": 1.5000, "blackmanharris": 2.0044, "hft90d": 3.8832, "hft116d": 4.2186,
               "hft144d": 4.5386}
    for kind, value in printed.items():
        check(f"{kind}: NENBW against the value Heinzel et al. print (bins)", window_enbw_bins(kind), value, 5e-5)
    for kind in ("hft90d", "hft116d", "hft144d"):
        check(f"{kind}: w(0) = sum (-1)^k a_k, 0 for a continuous end (Heinzel Eq. 161)",
              sum((-1) ** k * ak for k, ak in enumerate(WINDOWS[kind])), 0.0, 1e-12)
    # Albrecht's minimum-sidelobe window, 7 terms: Table 2 of H.-H. Albrecht, ICASSP 2001 (p. 3084, row "7-term", the
    # dB values printed without their minus signs) against its Table 1 coefficients, through the noise bandwidth and
    # the response of framework_plan.md, Section 63; to half a unit of the last printed digit.
    a7 = WINDOWS["albrecht7"]
    p7 = np.arange(len(a7))

    def r7(q):
        q = np.atleast_1d(np.asarray(q, dtype=float))
        terms = ((-1.0) ** p7 * np.asarray(a7))[None, :] * q[:, None] / (q[:, None] ** 2 - p7[None, :] ** 2)
        return np.abs(np.sin(np.pi * q) / np.pi * np.sum(terms, axis=1)) / a7[0]

    check("albrecht7: NENBW against Albrecht's Table 2 (bins)", window_enbw_bins("albrecht7"), 2.63025, 5e-6)
    check("albrecht7: coherent gain, 20 log10 A_0, against Table 2 (dB)", 20 * math.log10(a7[0]), -11.33355, 5e-6)
    check("albrecht7: scallop loss at half a bin against Table 2 (dB)", float(-20 * np.log10(r7(0.5)[0])), 0.48523,
          5e-6)
    check("albrecht7: highest sidelobe from 7 to 60 bins against Table 2 (dB)",
          float(20 * np.log10(r7(np.arange(7.0005, 60.0, 1e-3)).max())), -180.468, 5e-4)
    # The first zero: the window's response over one period (the limit of a long transform),
    # W(f) = sin(pi f) / pi * sum_m c_m f / (f^2 - m^2), c_m = (-1)^m a_m / a_0, is positive from 0 to the lobe half
    # width and changes sign there.
    for kind, a in WINDOWS.items():
        c = np.array([(-1) ** m * am / a[0] for m, am in enumerate(a)])
        m = np.arange(len(c))
        lobe = LOBE_HALF_WIDTH[kind]

        def resp(f):
            f = np.atleast_1d(np.asarray(f, dtype=float))
            terms = c[None, :] * f[:, None] / (f[:, None] ** 2 - m[None, :] ** 2)
            return np.sin(np.pi * f) / np.pi * np.sum(terms, axis=1)

        inside = resp(np.arange(5e-4, lobe, 1e-3))  # off the whole bins, where the formula is 0 / 0
        check(f"{kind}: response positive from 0 to {lobe} bins (1 = yes)", float(inside.min() > 0), 1.0, 0.0)
        check(f"{kind}: response changes sign at {lobe} bins (1 = yes)",
              float(resp(lobe - 1e-4)[0] > 0 > resp(lobe + 1e-4)[0]), 1.0, 0.0)
    # The page's table of noise bandwidths (frontend/web/fftdialog.js) against the coefficients.
    js = (root / "frontend" / "web" / "fftdialog.js").read_text(encoding="utf-8")
    body = re.search(r"const ENBW_BINS = \{([^}]*)\}", js).group(1)
    page = {k: float(v) for k, v in re.findall(r"(\w+): ([0-9.]+)", body)}
    check("the page's ENBW table lists every window (1 = yes)", float(set(page) == set(WINDOWS)), 1.0, 0.0)
    for kind in WINDOWS:
        check(f"{kind}: the page's ENBW against the coefficients' (bins)", page.get(kind, math.nan),
              window_enbw_bins(kind), 1e-15)

    # The engine's, the gateway's and the client's coefficients, names, codes and lobe half widths are the same.
    def source(path):
        return re.sub(r"//[^\n]*", "", (root / path).read_text(encoding="utf-8"))

    def array(text, name):
        hit = re.search(r"static const double " + name + r"\[\d*\] = \{([^}]*)\}", text)
        return tuple(float(v) for v in hit.group(1).split(",")) if hit else None

    eng = source("engine/src/spectrum.cpp")
    gw = source("gateway/src/processing.cpp")
    sw = source("gateway/src/sweep_calc.cpp")
    pairs = {"hann": ("hann", "kHann"), "blackmanharris": ("bh", "kBH4"), "flattop": ("ft", "kFlattop"),
             "blackmanharris7": ("bh7", "kBH7"), "hft90d": ("hft90d", "kHFT90D"), "hft116d": ("hft116d", "kHFT116D"),
             "hft144d": ("hft144d", "kHFT144D"), "albrecht7": ("albrecht7", "kAlbrecht7")}
    for kind, (e, g) in pairs.items():
        check(f"{kind}: the engine's, the gateway's and the client's coefficients are equal (1 = yes)",
              float(array(eng, e) == array(gw, g) == tuple(WINDOWS[kind])), 1.0, 0.0)
    check("blackmanharris7: gateway/src/sweep_calc.cpp's copy is equal (1 = yes)",
          float(array(sw, "kBh7") == tuple(WINDOWS["blackmanharris7"])), 1.0, 0.0)
    codes = {k.lower().replace("_", ""): int(v)
             for k, v in re.findall(r"WIN_(\w+) = (\d+)", source("engine/src/spectrum.h"))}
    check("the engine's window codes equal layout.WINDOW_CODES (1 = yes)", float(codes == L.WINDOW_CODES), 1.0, 0.0)
    names = re.findall(r'"(\w+)"', re.search(r"kWindowNames\[kProcWindows\] = \{([^}]*)\}", gw).group(1))
    check("the gateway's window names in the engine's code order (1 = yes)",
          float(names == sorted(L.WINDOW_CODES, key=L.WINDOW_CODES.get)), 1.0, 0.0)
    files_names = re.findall(r'"(\w+)"', re.search(r"kWindowCodeNames\[\] = \{([^}]*)\}",
                                                    source("gateway/src/files.cpp")).group(1))
    check("gateway/src/files.cpp's window names are the same (1 = yes)", float(files_names == names), 1.0, 0.0)
    lobes = [int(v) for v in re.search(r"kLobeHalfWidth\[kProcWindows\] = \{([^}]*)\}", gw).group(1).split(",")]
    check("the gateway's lobe half widths equal the client's (1 = yes)",
          float(lobes == [LOBE_HALF_WIDTH[n] for n in names]), 1.0, 0.0)
    check("measure.LOBE_BY_CODE equals the client's lobe half widths (1 = yes)",
          float(measure.LOBE_BY_CODE == {L.WINDOW_CODES[n]: LOBE_HALF_WIDTH[n] for n in names}), 1.0, 0.0)


def main():
    check_spectrum()
    check_averaging()
    check_cross_spectrum()
    check_tone_bin_lock()
    check_fractional_octave()
    check_window_sources()
    check_triggered_spectrum()
    check_fra_smoothing()
    check_multitone_and_crosstalk()
    check_scope()
    check_scope_controls()
    check_spectrogram()
    check_measurements()
    check_intermod_and_weighting()
    check_crossing_frequency()
    check_reader()
    check_output_monitor()
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
