"""Checks of the engine's live results (notes/framework/interfaces.md, Sections 10 to 12) against the gateway's
reference code, on the same frames, and of the generator's sources through the room, from the speakers to the
microphone. Starts its own engine with both streams in shared mode, talks to it directly (no gateway), and stops it with
the SHUTDOWN command. Plays sound for about 20 seconds; with --silent the engine opens no output, nothing is played, and
only the comparisons with the reference code run. Each check prints its value, the reference, the error and the
tolerance.

    python frontend/checks/engine_results_check.py [--silent]"""
import math
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
from scm_client import programs  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client import measure  # noqa: E402
from scm_client.engine import Engine, EngineGone, StreamMapping  # noqa: E402
from scm_client.processing import Spectrum  # noqa: E402
from scm_client.reader import copy_range  # noqa: E402
from scm_client.results import ResultsMapping  # noqa: E402

FAILED = []
# The tone of the room-path checks. At 1 kHz the built-in speakers and microphone of a laptop can give a weak path with
# room noise close to the tone (a floor of -71 dBFS there against -87 dBFS at 1.5 kHz, and low-frequency lines near
# -48 dBFS, on the computer these checks were written on), which fails the time-domain checks for reasons of the room.
TONE_HZ = 1500.0
GAIN = 1.0  # every level played, times 10^(gain_db/20) (--gain-db; the room may need more)


def check(name, value, reference, tolerance):
    err = abs(value - reference)
    ok = err <= tolerance
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.6g}, reference {reference:.6g}, error {err:.3g}, "
          f"tolerance {tolerance:.3g}")


def check_at_least(name, value, minimum):
    ok = value >= minimum
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.4g}, at least {minimum:.4g}")


def engine_bin():
    return programs.engine_dir()


class Rig:
    def __init__(self, e, res, stream):
        self.e, self.res, self.s = e, res, stream
        self.fs = stream.rate
        self.n = {"scope": res.published("scope"), "spectrum": res.published("spectrum")}

    def cmd(self, code, target=0, args=(), iargs=(), text=""):
        r = self.e.command(code, target=target, args=args, iargs=iargs, text=text)
        if r["status"] != L.CS_DONE or r["result_code"] != 0:
            print(f"  (command {code}: {r['reply']})")
        return r

    def fresh(self, slot):
        self.n[slot] = self.res.published(slot)

    def wait(self, slot, cond=lambda r: True, timeout=10.0):
        t0 = time.monotonic()
        while time.monotonic() - t0 < timeout:
            r = self.res.read(slot, self.n[slot])
            if r is not None:
                self.n[slot] = r.number
                if cond(r):
                    return r
            else:
                time.sleep(0.005)
        raise TimeoutError(f"no {slot} result")

    def spectrum(self, nfft=8192, window="flattop", average="linear", count=4, overlap=0.5):
        self.cmd(L.CMD_SPECTRUM_SET, args=(overlap, 0.0),
                 iargs=(nfft, L.WINDOW_CODES[window], L.AVERAGE_CODES[average], count))
        self.fresh("spectrum")
        return self.wait("spectrum", lambda r: r.flag_set & L.RESF_COMPLETE and not r.flag_set & L.RESF_BREAK, 30)

    @staticmethod
    def power(r):
        rows = r.values[:r.channels - 1] if r.flag_set & L.RESF_CROSS else r.values
        p = np.power(10.0, rows.astype(np.float64) / 10.0) / 2.0
        p[rows <= -299.0] = 0.0
        return p


def level_at(p, df, f, half=3):
    k = int(round(f / df))
    return 10.0 * math.log10(max(float(p[:, max(0, k - half):k + half + 1].max()) * 2.0, 1e-30))


def band_power_db(p, df, f1, f2, enbw):
    a, b = int(f1 / df), int(f2 / df)
    return 10.0 * math.log10(max(float(p[:, a:b].sum(axis=1).max()) / enbw * 2.0, 1e-30))


def run(rig, silent):
    fs = rig.fs
    print("spectrum: the engine against the reference code on the same frames")
    r = rig.spectrum(nfft=4096, window="blackmanharris7", count=8)
    hop = 2048
    check("segments in the complete average", r.segments, 8, 0)
    check("hop (frames)", r.hop, hop, 0)
    check("frames spanned, (N - 1) hop + nfft", r.end_index - r.first_index, 7 * hop + 4096, 0)
    x = copy_range(rig.s, int(r.first_index), int(r.end_index))
    check("frames still in the ring (1 = yes)", float(x is not None), 1.0, 0)
    if x is not None:
        py = Spectrum(fs, x.shape[1])
        py.configure(nfft=4096, window_kind="blackmanharris7", overlap=0.5, mode="linear", length_by="count", count=8)
        py.feed(int(r.first_index), x, [(int(r.first_index), len(x), True)])
        p_py = py.power()
        db_py = 10.0 * np.log10(np.maximum(2.0 * p_py, 1e-300))
        db_e = r.values.astype(np.float64)
        mask = db_e > -250.0
        check("largest difference of the dB values over the bins above -250 dBFS (dB)",
              float(np.max(np.abs(db_e[mask] - db_py[mask]))), 0.0, 1e-3)
        check("equivalent noise bandwidth (bins)", r.enbw_bins, py.enbw_bins, 1e-9)
    print("cross-spectrum row against the reference")
    rig.cmd(L.CMD_SPECTRUM_SET, args=(0.5, 0.0), iargs=(4096, L.WINDOW_CODES["hann"], 0, 8))
    rig.cmd(L.CMD_SPECTRUM_CROSS, iargs=(L.CROSS_CODES["real"], 0, 1))
    rig.fresh("spectrum")
    r = rig.wait("spectrum", lambda r: r.flag_set & L.RESF_COMPLETE and not r.flag_set & L.RESF_BREAK, 30)
    check("cross row flagged (1 = yes)", float(bool(r.flag_set & L.RESF_CROSS)), 1.0, 0)
    check("rows: two channels and the cross row", r.channels, 3, 0)
    x = copy_range(rig.s, int(r.first_index), int(r.end_index))
    if x is not None:
        py = Spectrum(fs, 2)
        py.configure(nfft=4096, window_kind="hann", overlap=0.5, mode="linear", length_by="count", count=8,
                     cross="real", pair=(0, 1))
        py.feed(int(r.first_index), x, [(int(r.first_index), len(x), True)])
        g = py.cross_power()
        db_py = 10.0 * np.log10(np.maximum(2.0 * g.real, 1e-300))
        db_e = r.values[2].astype(np.float64)
        mask = (db_e > -250.0) & (g.real > 0)
        check("cross row: largest difference over the positive bins (dB)",
              float(np.max(np.abs(db_e[mask] - db_py[mask]))), 0.0, 1e-3)
    rig.cmd(L.CMD_SPECTRUM_CROSS, iargs=(0, 0, 1))

    print("scope: values against the ring")
    code = L.TRIGGER_TYPES["edge"] + 65536 * L.TRIGGER_MODES["free"]
    rig.cmd(L.CMD_SCOPE_SET, args=(0.01, 0.1, 0.0, 0.0, 0.0, 0.25, 0.0, 0.0), iargs=(code, 0, 1000, 0))
    rig.fresh("scope")
    r = rig.wait("scope")
    check("frames of the span (10 ms, no pairs)", r.trace_frames, 480, 0)
    # the frames beyond each end of the span (RESF_MARGIN, plan Section 155.11): 20, none only next to a break
    m = (r.points - r.trace_frames) // 2 if r.flag_set & L.RESF_MARGIN else 0
    check(f"frames beyond each end of the span, 20 or, next to a break, none ({m}) (1 = yes)", float(m in (0, 20)), 1.0, 0)
    check("values per channel: the span and the frames beyond its ends", r.points, 480 + 2 * m, 0)
    x = copy_range(rig.s, int(r.first_index) - m, int(r.first_index) + 480 + m)
    if x is not None:
        check("largest difference from the ring's frames, those beyond the span included",
              float(np.max(np.abs(r.values - x.T))), 0.0, 0.0)
    rig.cmd(L.CMD_SCOPE_SET, args=(1.0, 0.1, 0.0, 0.0, 0.0, 0.25, 0.0, 0.0), iargs=(code, 0, 2000, 0))
    rig.fresh("scope")
    r = rig.wait("scope", timeout=5)
    check("1 s span: minimum-maximum pairs (1 = yes)", float(bool(r.flag_set & L.RESF_MINMAX)), 1.0, 0)
    x = copy_range(rig.s, int(r.first_index), int(r.end_index))
    if x is not None:
        check("1 s span: largest pair value equals the largest frame",
              float(r.values[0].max()), float(x[:, 0].max()), 0.0)

    if silent:
        return
    print("tone, edge trigger and generator trigger")
    rig.cmd(L.CMD_TONE_SET, target=0, args=(TONE_HZ, 0.1 * GAIN), iargs=(L.EVERY_OUTPUT,))
    time.sleep(0.5)
    rig.cmd(L.CMD_SCOPE_SET, args=(0.005, 0.1, 0.0, 0.0, 0.0, 0.25, 0.0, 0.0), iargs=(code, 0, 1000, 0))
    rig.fresh("scope")
    r = rig.wait("scope")
    amp = 0.5 * float(r.span()[0].max() - r.span()[0].min())
    print(f"  received tone: about {amp:.4f} FS peak on channel 1")
    edge = L.TRIGGER_TYPES["edge"] + 256 * L.TRIGGER_SLOPES["rising"] + 65536 * L.TRIGGER_MODES["normal"]
    rig.cmd(L.CMD_SCOPE_SET, args=(0.005, 0.1, 0.0, 0.2 * amp, 0.0, 0.25, 0.0, 0.0), iargs=(edge, 0, 1000, 0))
    rig.fresh("scope")
    vals = []
    for _ in range(8):
        r = rig.wait("scope")
        y = r.span()[0]  # x0 is the span's first frame's time
        t = r.x0 + np.arange(y.size) * r.dx
        vals.append(float(np.interp(0.0, t, y)))
    check("edge trigger: largest value at the trigger time, relative to the amplitude", max(abs(v) for v in vals) / amp,
          0.0, 0.15)
    gen = L.TRIGGER_TYPES["generator"] + 65536 * L.TRIGGER_MODES["normal"]
    rig.cmd(L.CMD_SCOPE_SET, args=(0.005, 0.1, 0.0, 0.0, 0.0, 0.25, 0.0, 0.0), iargs=(gen, 0, 1000, 0 + 256 * 0))
    rig.fresh("scope")
    traces = [rig.wait("scope").span()[0].astype(np.float64) for _ in range(6)]
    cors = [float(np.corrcoef(traces[i], traces[i + 1])[0, 1]) for i in range(len(traces) - 1)]
    check_at_least("generator trigger: correlation of successive traces (the trace stands still)", min(cors), 0.9)
    r = rig.wait("scope")
    check("generator trigger: traces flagged as triggered (1 = yes)", float(bool(r.flag_set & L.RESF_TRIGGERED)), 1.0, 0)
    x = copy_range(rig.s, int(r.first_index), int(r.end_index))
    r = rig.spectrum()
    p = rig.power(r)
    m = measure.spectrum(p[0], fs, int(r.nfft), float(r.enbw_bins), measure.LOBE_BY_CODE[int(r.window)])
    check("spectrum measurement: fundamental of the received tone (Hz)", m["f1_hz"], TONE_HZ, 0.5)
    if x is not None:
        # As the gateway does: the spectrum's fundamental tells the waveform's frequency which line to follow, so
        # the room's slow disturbances do not move the crossings (notes/framework/interfaces.md, Section 18).
        w = measure.waveform(x, fs, [m["f1_hz"] if m else None])[0]
        check("waveform measurement: frequency of the received tone (Hz)", w["freq_hz"] or 0.0, TONE_HZ, 5.0)
    rig.cmd(L.CMD_TONE_OFF, target=0)
    time.sleep(0.3)

    print("sources through the room")
    base = rig.spectrum()
    pb = rig.power(base)
    df = fs / 8192
    enbw = float(base.enbw_bins)

    def source(k, kind, sub=0, i2=0, i3=0, args=(), text=""):
        a = list(args) + [0.0] * (8 - len(args))
        return rig.cmd(L.CMD_SOURCE_SET, target=k, args=tuple(a), iargs=(L.SOURCE_KINDS[kind] + 256 * sub, L.EVERY_OUTPUT, i2, i3),
                       text=text)

    source(0, "wave", 0, args=(500.0, 0.1 * GAIN, 0.5))
    time.sleep(0.3)
    p = rig.power(rig.spectrum())
    check_at_least("square 500 Hz: rise at 500 Hz (dB)", level_at(p, df, 500) - level_at(pb, df, 500), 20.0)
    check_at_least("square 500 Hz: rise at its third harmonic, 1500 Hz (dB)",
                   level_at(p, df, 1500) - level_at(pb, df, 1500), 10.0)
    st = rig.cmd(L.CMD_SOURCE_STATUS)
    check("source status: source 0 plays (bit 0)", float(int(st["results"][0]) & 1), 1.0, 0)
    r = source(0, "multitone", 0, 65536, 2, text=f"700 {0.1 * GAIN:.6g} 2100 {0.1 * GAIN:.6g}")
    check_at_least("multitone: crest factor reported", r["results"][2], 1.0)
    time.sleep(0.3)
    p = rig.power(rig.spectrum())
    for f in (700.0, 2100.0):
        f_bin = round(f / (fs / 65536)) * fs / 65536  # moved to the nearest bin of the period
        check_at_least(f"multitone: rise at {f:.0f} Hz (dB)", level_at(p, df, f_bin) - level_at(pb, df, f_bin), 15.0)
    rise = level_at(p, df, 500) - level_at(pb, df, 500)
    check("multitone replaced the square: what is left at 500 Hz rises less than 10 dB (1 = yes)", float(rise < 10.0),
          1.0, 0)
    source(0, "pink", args=(0.0, 0.07 * GAIN), i2=3)
    time.sleep(0.3)
    p = rig.power(rig.spectrum())
    check_at_least("pink noise: rise of the power from 2 to 4 kHz (dB)",
                   band_power_db(p, df, 2000, 4000, enbw) - band_power_db(pb, df, 2000, 4000, enbw), 10.0)
    rig.cmd(L.CMD_SOURCE_OFF, target=0)
    source(1, "sweep", 0, args=(200.0, 0.1 * GAIN, 0.0, 5000.0, 0.5, 0.01, 0.0))
    time.sleep(0.2)
    playing = int(rig.cmd(L.CMD_SOURCE_STATUS)["results"][0])
    check("sweep once: source 1 plays (bit 1)", float(playing >> 1 & 1), 1.0, 0)
    time.sleep(0.8)
    playing = int(rig.cmd(L.CMD_SOURCE_STATUS)["results"][0])
    check("sweep once: source 1 has ended by itself", float(playing >> 1 & 1), 0.0, 0)
    source(2, "mls", i2=14, args=(0.0, 0.05 * GAIN))
    time.sleep(0.3)
    p = rig.power(rig.spectrum())
    check_at_least("maximum-length sequence: rise of the power from 2 to 4 kHz (dB)",
                   band_power_db(p, df, 2000, 4000, enbw) - band_power_db(pb, df, 2000, 4000, enbw), 10.0)
    rig.cmd(L.CMD_SOURCE_OFF, target=2)
    r = source(3, "wave", 9, args=(500.0, 0.1 * GAIN, 0.5))
    check("unknown wave shape refused (0 = refused)", float(r["result_code"] == 0), 0.0, 0)
    time.sleep(0.3)
    playing = int(rig.cmd(L.CMD_SOURCE_STATUS)["results"][0])
    check("all sources off at the end", float(playing), 0.0, 0)


def main():
    global GAIN
    silent = "--silent" in sys.argv[1:]
    if "--gain-db" in sys.argv[1:]:  # e.g. --gain-db 12: every level 12 dB louder (at most 0.45 FS per tone)
        GAIN = min(10 ** (float(sys.argv[sys.argv.index("--gain-db") + 1]) / 20), 4.5)
    bindir = engine_bin()
    logdir = Path(tempfile.mkdtemp(prefix="scm-results-"))
    print(f"engine {bindir / programs.ENGINE}; logs in {logdir}")
    elog = open(logdir / "engine.txt", "w")
    eargs = ["--capture-shared", "--no-render"] if silent else ["--capture-shared", "--render-shared"]
    eng = subprocess.Popen([str(bindir / programs.ENGINE)] + eargs, stdout=elog,
                           stderr=subprocess.STDOUT)
    e = None
    try:
        t0 = time.monotonic()
        while True:
            pid = None
            try:
                e = Engine("results-check").connect()
                pid = e.pid
            except EngineGone:
                e = None
            if pid == eng.pid:
                break
            if e is not None:
                e.close()
            if eng.poll() is not None or time.monotonic() - t0 > 10:
                raise RuntimeError(f"the engine did not start; see {logdir / 'engine.txt'}")
            time.sleep(0.2)
        st = e.state()
        name = bytes(st["results_mapping"]).split(b"\0", 1)[0].decode()
        res = ResultsMapping(name)
        slot = next(i for i in range(int(st["stream_count"])) if int(st["streams"][i]["direction"]) == 0)
        stream = StreamMapping(bytes(st["streams"][slot]["stream_mapping"]).split(b"\0", 1)[0].decode())
        run(Rig(e, res, stream), silent)
    finally:
        if e is not None:
            try:
                e.command(L.CMD_SHUTDOWN)
                e.close()
                eng.wait(10)
            except Exception:
                eng.terminate()
        else:
            eng.terminate()
        elog.close()
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}; logs in {logdir}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
