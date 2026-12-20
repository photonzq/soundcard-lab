"""Live check of the generator's modulation through a sound interface's loops (notes/framework/interfaces.md, Section
42; framework_plan.md, Section 105). It starts its own engine on the interface (both streams in exclusive mode at
--rate, or with --shared both through the system's mixer) and a gateway on its own port, sets the tones and their
modulation over the REST route as a program does (interfaces.md, Section 39), and reads what the engine sends to the
interface (its output ring) and what comes back (its input ring).

The loops are those of the Topping E2x2 (notes/framework/research_records/e2x2_loopback): the interface returns its
USB output channels 3 to 6 to input channels 3 to 6 digitally, sample for sample, and a cable takes analog output 1 to
input 1. Every frequency is a whole multiple of u = fs / 480 (100 Hz at 48 kHz), and every window holds 48000 frames,
100 periods of u (1 s at 48 kHz), so that each line falls on a bin and a rectangular window measures it without
leakage. Tone 1 (the row tone0) is the carrier, 10 u at --dbfs on output --carrier-loop and on output --analog-loop;
tone 2 (the row tone1) is a modulating row, u at 0.5 FS on output --modulator-loop, whose input returns it for the
input case. The cases, about two seconds each:

  1. The carrier alone.
  2. AM by the row's own sine, m = 0.5 at u, its phase 30 degrees at output frame 0, and code 77's reference of it.
  3. AM with the carrier suppressed, m = 0.8.
  4. PM by the own sine, beta = 1 rad, phase 45 degrees: the lines J_k(1), and code 77's reference.
  5. FM by the own sine, delta f = 2 u at u: the lines J_k(2).
  6. AM by the own square of 10 u, m = 0.5, on a carrier of 120 u: the square's Fourier series cut at the band
     0.45 fs - fc, 96 u, so its harmonics 1 to 9.
  7. AM by another row: tone 2, m = 0.6 per FS.
  8. FM by another row: 4 u per FS, so delta f = 2 u: the lines J_k(2), and the corrected integrator's delay of 15
     frames (framework_plan.md, Eq. 425) from the first two lines' phases.
  9. AM by an input: the modulator loop's input (tone 2 returned), raw ring, m = 1 per FS.
 10. The band rule: FM by the own sine with an index of 15 at 10 u, warned of and played.
 11. A loop refused: tone 2 modulated by tone 1 while tone 1 takes tone 2.
 12. Off: the carrier alone again.

Each case checks what applies of these:
- the output ring against the closed form of the modulation, sample by sample, with the phases at output frame 0 (the
  row's own oscillator, and AM by a row), or its lines;
- the digital loop's input against the output ring's frames at the lag found modulo the signals' period of 480 frames,
  to two steps of a 24-bit capture, and its lines against the theory;
- the analog loop's input in the cases at 10 u: each line over the carrier's line of case 1 against the theory;
- the gateway's state: the setting in the engine, its warning and its highest line at or above -140 dBc.

Each check prints its value, the reference, the error and the tolerance. At the end the tones are switched off, the
gateway is stopped and the engine is stopped with SHUTDOWN.

    python frontend/checks/genmod_live_check.py [--device E2x2] [--rate 48000] [--shared] [--port 8794]
        [--carrier-loop 3] [--modulator-loop 4] [--analog-loop 1] [--dbfs -20] [--settle 0.5] [--save FILE]

The engine is the one scm_client.programs finds (SCM_ENGINE_BIN, or the preset build), the gateway the one
gateway_cmd.py finds (SCM_GATEWAY_BIN, or the preset build). The check refuses to start while another engine runs."""
import argparse
import json
import math
import subprocess
import sys
import tempfile
import time
import traceback
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np
from scipy import special

FRONTEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FRONTEND))
from scm_client import programs  # noqa: E402
from scm_client import layout as L  # noqa: E402
from scm_client.engine import Engine, EngineGone, StreamMapping  # noqa: E402
from scm_client.reader import copy_range  # noqa: E402
from gateway_cmd import gateway_command, gateway_name  # noqa: E402

FAILED = []
UNIT = 480  # every frequency is a whole multiple of u = fs / UNIT, and every signal repeats after UNIT frames
N = 100 * UNIT  # the window: 100 periods of u, so that the line k u is bin 100 k
GUARD_S = 0.25  # s after a change before the output window: the queue's ramp (--ramp-ms, 10 ms by default, engine
#                 main's options) and FM's fade over a period of its own oscillator (interfaces.md, Section 42.1)
LSB24 = 2.0 ** -23  # FS: a step of a 24-bit sample; the E2x2's streams carry 24 or 32 bits in 4-byte slots
#                     (research_records/e2x2_link/usb_descriptors/e2x2_lsusb_v.txt, bBitResolution)
TOL_MODEL = 1e-7  # FS: the output ring holds float32, which rounds a sample below 0.25 FS by at most 2^-27 (7.5e-9),
#                   and the tone's level in float32 adds 6e-9 at 0.1 FS; 1e-7 FS is -140 dBFS
TOL_LOOP = 2 * LSB24  # FS: the loop returns each sample cut to 24 bits (one step), and a sample one period of the
#                       signal away may round to the next float32 and cross a step (a second)
TOL_LINE = 1e-6  # FS: the 24-bit steps give a line an error near LSB24 / sqrt(12) * sqrt(2 / N) = 2e-10 FS; 1e-6 FS
#                  is 100 dB below the carrier at -20 dBFS
TOL_ANALOG = 1e-3  # of the carrier: the analog loop's THD of -89 dB and noise of -106 dBFS rms at a gain of -20 dB
#                    (research_records/e2x2_loopback/loopback_48k.log) put a line's error near 1e-5; 1e-3 leaves room
FLOOR = 1e-7  # the band rule's floor, -140 dBc (framework_plan.md, Table 235; interfaces.md, Section 42.3)
PASS_MEASURE_S = 1.0  # s the pass-through measures before an input modulates (engine/src/passthrough.h,
#                       kPassMeasureSeconds)
A1 = 0.5  # FS: tone 2's level, the modulating row's
DELAY = 15.0  # frames: the corrected integrator's delay, L/2 - 1 for its 32 taps (framework_plan.md, Eq. 425)


def check(name, value, reference, tolerance):
    err = abs(value - reference)
    ok = err <= tolerance
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value:.6g}, reference {reference:.6g}, error {err:.3g}, "
          f"tolerance {tolerance:.3g}")


def check_text(name, value, reference):
    ok = value == reference
    if not ok:
        FAILED.append(name)
    print(f"  {'ok  ' if ok else 'FAIL'} {name}: value {value!r}, reference {reference!r}")


def check_yes(name, cond, detail=""):
    if not cond:
        FAILED.append(name)
    print(f"  {'ok  ' if cond else 'FAIL'} {name}{': ' + str(detail) if detail != '' else ''}")


def kmax(beta):
    """The highest order k of the lines J_k(beta) at or above the floor: an angle part's highest line by a sine."""
    k = np.arange(0, 1000)
    return int(k[np.abs(special.jv(k, beta)) >= FLOOR].max())


class Rest:
    """Two of the REST routes, as a program uses them (interfaces.md, Sections 39.2 and 39.3)."""

    def __init__(self, url):
        self.url = url
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # this computer: no proxy

    def message(self, **fields):
        req = urllib.request.Request(f"{self.url}/api/v1/message", data=json.dumps(fields).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        with self.opener.open(req, timeout=30) as r:
            return json.loads(r.read())

    def state(self, field=""):
        q = f"?field={field}" if field else ""
        try:
            with self.opener.open(f"{self.url}/api/v1/state{q}", timeout=30) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            raise


class Take:
    """One measurement: N + UNIT frames of the output ring from the output index n0, and N frames of the inputs."""

    def __init__(self, n0, xo, xi):
        self.n0, self.xo, self.xi = n0, xo, xi

    def theta(self, k, phase=0.0):
        """2 pi k n / UNIT + phase over the output window's indices n, exact modulo 2 pi."""
        n = self.n0 + np.arange(N, dtype=np.int64)
        return 2.0 * np.pi * ((k * n) % UNIT) / UNIT + phase


class Rig:
    def __init__(self, args, rest, eng, sm_in, sm_out):
        self.args, self.rest, self.eng, self.sm_in, self.sm_out = args, rest, eng, sm_in, sm_out
        self.fs = sm_out.rate
        self.u = self.fs / UNIT
        self.A = 10.0 ** (args.dbfs / 20.0)
        self.co = args.carrier_loop - 1
        self.mo = args.modulator_loop - 1
        self.an = args.analog_loop - 1 if args.analog_loop > 0 else None
        self.carrier_mask = (1 << self.co) | (1 << self.an if self.an is not None else 0)
        self.gain = None  # the analog loop's gain at 10 u, from case 1
        self.record = []  # the lines measured, for --save

    # ---- settings ----
    def tone(self, index, k, dbfs, mask, on=True):
        msg = dict(type="tone", index=index, on=on, freq_hz=k * self.u, dbfs=dbfs, channels=mask, phase_deg=0.0)
        if index == 0:
            msg["lock_fft_bin"] = False
        return self.rest.message(**msg)

    def genmod(self, slot, am=None, angle=None):
        msg = {"type": "genmod", "slot": slot}
        if am:
            msg["am"] = am
        if angle:
            msg["angle"] = angle
        self.rest.message(**msg)
        return self.rest.state(f"generator.modulation_messages.{slot}")

    def own(self, kind, shape, depth, k, phase_deg=0.0):
        return {"type": kind, "source": "own", "shape": shape, "depth": depth, "freq": k * self.u,
                "phase_deg": phase_deg}

    # ---- the gateway's state ----
    def setting(self, name, slot, top_hz, warning=""):
        t0 = time.monotonic()
        while True:
            e = (self.rest.state("generator.modulation") or {}).get(slot)
            if (e and e.get("in_engine")) or time.monotonic() - t0 > 3.0:
                break
            time.sleep(0.05)
        inside = bool(e and e.get("in_engine"))
        check_yes(f"{name}: the gateway's state has {slot}'s setting in the engine", inside,
                  "" if inside else json.dumps(e))
        if not e:
            return
        if warning:
            check_yes(f"{name}: the warning begins '{warning}'", e["warning"].startswith(warning), repr(e["warning"]))
        else:
            check_text(f"{name}: no warning", e["warning"], "")
        if top_hz is None:
            check_yes(f"{name}: no highest line, which the gateway cannot find for a row or an input",
                      e["top_hz"] is None, e["top_hz"])
        else:
            got = float(e["top_hz"]) if e["top_hz"] is not None else float("nan")
            check(f"{name}: the highest line at or above -140 dBc (Hz)", got, top_hz, 1e-6 * top_hz)

    def reference(self, name, row, part, phase_deg, k):
        r = self.eng.command(L.CMD_GEN_REFERENCE, iargs=(3, row, part))
        if int(r["result_code"]) != 0:
            check_yes(f"{name}: code 77 gives the modulator's reference", False, r["reply"])
            return
        res = r["results"]
        p0 = (int(res[1]) << 32) | int(res[2])
        check(f"{name}: code 77, the modulator's phase at output frame 0 (degrees)", p0 / 2.0 ** 64 * 360.0,
              phase_deg, 1e-9)
        check(f"{name}: code 77, the modulator's step per frame as a frequency (Hz)",
              float(res[3]) / 2.0 ** 64 * self.fs, k * self.u, 1e-9)

    # ---- measuring ----
    def read(self, sm, start, n):
        t0 = time.monotonic()
        while sm.write_count() < start + n:
            if time.monotonic() - t0 > 10.0 + n / self.fs:
                raise RuntimeError(f"{sm.name}: the frames up to {start + n} did not come (write count "
                                   f"{sm.write_count()})")
            time.sleep(0.02)
        x = copy_range(sm, start, start + n)
        if x is None:
            raise RuntimeError(f"{sm.name}: frames {start} to {start + n} could not be read")
        return x.astype(np.float64)

    def take(self, extra_s=0.0):
        o0, i0 = self.sm_out.write_count(), self.sm_in.write_count()
        no = o0 + round((GUARD_S + extra_s) * self.fs)
        ni = i0 + round((GUARD_S + self.args.settle + extra_s) * self.fs)
        xo = self.read(self.sm_out, no, N + UNIT)
        xi = self.read(self.sm_in, ni, N)
        return Take(no, xo, xi)

    def model(self, t, name, x):
        err = float(np.max(np.abs(t.xo[:N, self.co] - x)))
        check(f"{name}: output {self.co + 1} against the closed form at the output index, largest difference (FS)",
              err, 0.0, TOL_MODEL)

    def loop(self, t, name):
        xo, xi = t.xo[:, self.co], t.xi[:, self.co]
        seg = xi[:2000]
        lag = int(np.argmin([np.max(np.abs(seg - xo[g:g + len(seg)])) for g in range(UNIT)]))
        err = float(np.max(np.abs(xi - xo[lag:lag + N])))
        check(f"{name}: input {self.co + 1} against output {self.co + 1} at the best lag modulo {UNIT} frames "
              f"({lag}), largest difference (FS)", err, 0.0, TOL_LOOP)

    def out_lines(self, t, ks):
        """Complex amplitudes c of the output's lines k u, x = Im(i c e^{i w n}) at the output index n."""
        X = np.fft.rfft(t.xo[:N, self.co])
        return {k: 2.0 * X[100 * k] / N * np.exp(-2j * np.pi * ((100 * k * t.n0) % N) / N) for k in ks}

    def lines(self, t, name, expect, analog=True, ch=None):
        """expect: {k: amplitude of the line k u over the carrier's level A}."""
        ch = self.co if ch is None else ch
        X = np.fft.rfft(t.xi[:, ch])
        rows, worst, rec = [], 0.0, []
        for k, rel in sorted(expect.items()):
            a = 2.0 * abs(X[100 * k]) / N
            worst = max(worst, abs(a - self.A * rel))
            rows.append(f"{k * self.u:g} Hz {a:.7f}/{self.A * rel:.7f}")
            rec.append({"hz": k * self.u, "expected_fs": self.A * rel, "measured_fs": a})
        print(f"    input {ch + 1}, measured/expected (FS): " + ", ".join(rows))
        check(f"{name}: input {ch + 1}'s lines against the theory, largest difference (FS)", worst, 0.0, TOL_LINE)
        self.record.append({"case": name, "input": ch + 1, "kind": "digital", "lines": rec})
        if not analog or self.an is None or not self.gain:
            return
        xa = t.xi[:, self.an]
        peak = float(np.max(np.abs(xa)))
        if peak > 0.98:
            check_yes(f"{name}: input {self.an + 1} (the analog loop) not clipped", False, f"peak {peak:.3f} FS")
            return
        Xa = np.fft.rfft(xa)
        got = {k: 2.0 * abs(Xa[100 * k]) / N / (self.gain * self.A) for k in expect}
        worst = max(abs(got[k] - rel) for k, rel in expect.items())
        check(f"{name}: input {self.an + 1} (the analog loop), each line over case 1's carrier against the theory, "
              f"largest difference", worst, 0.0, TOL_ANALOG)
        self.record.append({"case": name, "input": self.an + 1, "kind": "analog", "gain": self.gain,
                            "lines": [{"hz": k * self.u, "expected_rel": rel, "measured_rel": got[k]}
                                      for k, rel in sorted(expect.items())]})


CASES = []


def case(fn):
    CASES.append(fn)
    return fn


@case
def carrier_alone(rig):
    """the carrier alone"""
    rig.tone(0, 10, rig.args.dbfs, rig.carrier_mask)
    rig.tone(1, 1, 20.0 * math.log10(A1), 1 << rig.mo, on=False)
    st = rig.rest.state("tone")
    check("tone 1 plays the frequency asked for, not a bin of the spectrum (Hz)", float(st["freq_hz"]), 10 * rig.u,
          1e-9)
    t = rig.take()
    rig.model(t, "carrier", rig.A * np.sin(t.theta(10)))
    rig.loop(t, "carrier")
    if rig.an is None:
        print("    no analog loop asked for (--analog-loop 0)")
    else:
        sent = 2.0 * abs(np.fft.rfft(t.xo[:N, rig.an])[1000]) / N
        heard = 2.0 * abs(np.fft.rfft(t.xi[:, rig.an])[1000]) / N
        g = heard / rig.A
        print(f"    analog loop at {10 * rig.u:g} Hz: output {rig.an + 1} sends "
              f"{20 * math.log10(max(sent, 1e-12)):.2f} dBFS (the output ring), input {rig.an + 1} hears "
              f"{20 * math.log10(max(heard, 1e-12)):.2f} dBFS: gain {20 * math.log10(max(g, 1e-12)):.2f} dB")
        if g < 1e-4:
            print(f"    no signal on input {rig.an + 1} from output {rig.an + 1} (is the cable in?): the analog checks "
                  f"are left out")
        else:
            rig.gain = g
    rig.lines(t, "carrier", {10: 1.0, 9: 0.0, 11: 0.0}, analog=False)


@case
def am_sine(rig):
    """AM by the row's own sine, m = 0.5 at u, phase 30 degrees"""
    m, ph = 0.5, 30.0
    check_text("AM: the reply", rig.genmod("tone0", am=rig.own("am", "sine", m, 1, ph)), "set")
    rig.setting("AM", "tone0", 11 * rig.u)
    rig.reference("AM", 0, 0, ph, 1)
    t = rig.take()
    rig.model(t, "AM", rig.A * (1.0 + m * np.sin(t.theta(1, math.radians(ph)))) * np.sin(t.theta(10)))
    rig.loop(t, "AM")
    rig.lines(t, "AM", {10: 1.0, 9: m / 2, 11: m / 2, 8: 0.0, 12: 0.0})


@case
def am_suppressed(rig):
    """AM with the carrier suppressed, m = 0.8"""
    m = 0.8
    check_text("AM-SC: the reply", rig.genmod("tone0", am=rig.own("dsb", "sine", m, 1)), "set")
    rig.setting("AM-SC", "tone0", 11 * rig.u)
    t = rig.take()
    rig.model(t, "AM-SC", rig.A * m * np.sin(t.theta(1)) * np.sin(t.theta(10)))
    rig.loop(t, "AM-SC")
    rig.lines(t, "AM-SC", {10: 0.0, 9: m / 2, 11: m / 2})


@case
def pm_sine(rig):
    """PM by the own sine, beta = 1 rad, phase 45 degrees"""
    beta, ph = 1.0, 45.0
    check_text("PM: the reply", rig.genmod("tone0", angle=rig.own("pm", "sine", beta, 1, ph)), "set")
    rig.setting("PM", "tone0", (10 + kmax(beta)) * rig.u)
    rig.reference("PM", 0, 1, ph, 1)
    t = rig.take()
    rig.model(t, "PM", rig.A * np.sin(t.theta(10) + beta * np.sin(t.theta(1, math.radians(ph)))))
    rig.loop(t, "PM")
    rig.lines(t, "PM", {10 + k: abs(special.jv(k, beta)) for k in range(-5, 6)})


@case
def fm_sine(rig):
    """FM by the own sine, delta f = 2 u at u"""
    dk = 2  # delta f in units of u
    check_text("FM: the reply", rig.genmod("tone0", angle=rig.own("fm", "sine", dk * rig.u, 1)), "set")
    rig.setting("FM", "tone0", (10 + kmax(dk)) * rig.u)
    t = rig.take()
    # the integral with zero mean of 2 pi delta f sin: -(delta f / f_m) cos (interfaces.md, Section 42.1)
    rig.model(t, "FM", rig.A * np.sin(t.theta(10) - dk * np.cos(t.theta(1))))
    rig.loop(t, "FM")
    rig.lines(t, "FM", {10 + k: abs(special.jv(k, dk)) for k in range(-7, 8)})


@case
def am_square(rig):
    """AM by the own square of 10 u on a carrier of 120 u"""
    m, fc, fm = 0.5, 120, 10
    rig.tone(0, fc, rig.args.dbfs, rig.carrier_mask)
    check_text("AM by a square: the reply", rig.genmod("tone0", am=rig.own("am", "square", m, fm)), "set")
    K = int((216 - fc) // fm)  # the band 0.45 fs - fc = (216 - 120) u over 10 u: harmonics 1 to 9 kept
    rig.setting("AM by a square", "tone0", (fc + K * fm) * rig.u)
    t = rig.take()
    s = sum(4.0 / (math.pi * k) * np.sin(t.theta(k * fm)) for k in range(1, K + 1, 2))
    rig.model(t, "AM by a square", rig.A * (1.0 + m * s) * np.sin(t.theta(fc)))
    rig.loop(t, "AM by a square")
    expect = {fc: 1.0}
    for k in range(1, K + 3):
        b = 4.0 / (math.pi * k) if k % 2 == 1 and k <= K else 0.0
        expect[fc - k * fm] = expect[fc + k * fm] = b * m / 2
    rig.lines(t, "AM by a square", expect, analog=False)
    rig.tone(0, 10, rig.args.dbfs, rig.carrier_mask)


@case
def am_row(rig):
    """AM by another row: tone 2, m = 0.6 per FS"""
    m = 0.6
    rig.tone(1, 1, 20.0 * math.log10(A1), 1 << rig.mo)
    reply = rig.genmod("tone0", am={"type": "am", "source": "row", "row": "tone1", "depth": m})
    check_text("AM by a row: the reply", reply, "set")
    rig.setting("AM by a row", "tone0", None)
    t = rig.take()
    rig.model(t, "AM by a row", rig.A * (1.0 + m * A1 * np.sin(t.theta(1))) * np.sin(t.theta(10)))
    rig.loop(t, "AM by a row")
    rig.lines(t, "AM by a row", {10: 1.0, 9: m * A1 / 2, 11: m * A1 / 2, 8: 0.0, 12: 0.0})
    rig.lines(t, "the modulating row returned", {1: A1 / rig.A}, analog=False, ch=rig.mo)


@case
def fm_row(rig):
    """FM by another row: 4 u per FS"""
    dk = 4  # delta f per FS in units of u; times A1 = 0.5 FS gives 2 u
    reply = rig.genmod("tone0", angle={"type": "fm", "source": "row", "row": "tone1", "depth": dk * rig.u})
    check_text("FM by a row: the reply", reply, "set")
    rig.setting("FM by a row", "tone0", None)
    t = rig.take()
    beta = dk * A1
    c = rig.out_lines(t, range(10 - 7, 10 + 8))
    worst = max(abs(abs(c[10 + k]) - rig.A * abs(special.jv(k, beta))) for k in range(-7, 8))
    check("FM by a row: output lines against A |J_k(2)|, largest difference (FS)", worst, 0.0, TOL_LINE)
    # c_{+1} / c_{-1} = exp(2 i (phi - w D)) for Phi = -beta cos(w (n - D) + phi), with tone 2's phase phi = 0
    d = -np.angle(c[11] / c[9]) / (2.0 * 2.0 * np.pi / UNIT)
    check("FM by a row: the integrator's delay from the first lines' phases (frames)", float(d), DELAY, 0.01)
    rig.loop(t, "FM by a row")
    rig.lines(t, "FM by a row", {10 + k: abs(special.jv(k, beta)) for k in range(-7, 8)})


@case
def am_input(rig):
    """AM by an input: the modulator loop's input, raw ring, m = 1 per FS"""
    m = 1.0
    reply = rig.genmod("tone0", am={"type": "am", "source": "input", "input": rig.mo + 1, "ring": "raw",
                                    "depth": m})
    check_text("AM by an input: the reply", reply, "set")
    rig.setting("AM by an input", "tone0", None)
    t = rig.take(PASS_MEASURE_S + 0.5)
    c = rig.out_lines(t, [8, 9, 10, 11, 12])
    expect = {10: 1.0, 9: m * A1 / 2, 11: m * A1 / 2, 8: 0.0, 12: 0.0}
    worst = max(abs(abs(c[k]) - rig.A * rel) for k, rel in expect.items())
    check("AM by an input: output lines against A and A m a / 2, largest difference (FS)", worst, 0.0, TOL_LINE)
    rig.loop(t, "AM by an input")
    rig.lines(t, "AM by an input", expect)


@case
def band_rule(rig):
    """the band rule: FM by the own sine with an index of 15 at 10 u"""
    beta, fm = 15, 10
    check_text("index 15: the reply", rig.genmod("tone0", angle=rig.own("fm", "sine", beta * fm * rig.u, fm)), "set")
    rig.setting("index 15", "tone0", (10 + kmax(beta) * fm) * rig.u, warning="lines above -140 dBc reach")
    t = rig.take()
    rig.model(t, "index 15, played though warned of", rig.A * np.sin(t.theta(10) - beta * np.cos(t.theta(fm))))
    rig.loop(t, "index 15")


@case
def loop_refused(rig):
    """a loop refused"""
    rig.genmod("tone0", am={"type": "am", "source": "row", "row": "tone1", "depth": 0.6})
    reply = rig.genmod("tone1", am={"type": "am", "source": "row", "row": "tone0", "depth": 0.5})
    check_yes("tone 2 modulated by tone 1 while tone 1 takes tone 2: refused", str(reply).startswith("refused"),
              repr(reply))
    mod = rig.rest.state("generator.modulation") or {}
    check_yes("after the refusal: tone1 has no setting", "tone1" not in mod, json.dumps(mod.get("tone1")))
    check_yes("after the refusal: tone0's setting is in the engine", bool(mod.get("tone0", {}).get("in_engine")))


@case
def switched_off(rig):
    """off: the carrier alone again"""
    rig.rest.message(type="genmod", slot="tone0", action="off")
    check_text("off: the reply", rig.rest.state("generator.modulation_messages.tone0"), "off")
    mod = rig.rest.state("generator.modulation") or {}
    check_yes("off: tone0 has no setting", "tone0" not in mod, json.dumps(mod.get("tone0")))
    t = rig.take()
    rig.model(t, "off", rig.A * np.sin(t.theta(10)))
    rig.loop(t, "off")
    rig.lines(t, "off", {10: 1.0, 9: 0.0, 11: 0.0, 8: 0.0, 12: 0.0})


# ---- the engine and the gateway -------------------------------------------------------------------------------------

def running_streams(eng):
    """{direction: (mapping name, device, channels, rate)} of the streams that run (0 input, 1 output)."""
    st = eng.state()
    found = {}
    for i in range(int(st["stream_count"])):
        s = st["streams"][i]
        if int(s["in_use"]) and int(s["stream_state"]) == 2:
            found.setdefault(int(s["direction"]), (bytes(s["stream_mapping"]).split(b"\0", 1)[0].decode(),
                                                   bytes(s["device_name"]).split(b"\0", 1)[0].decode(errors="replace"),
                                                   int(s["channels"]), int(s["sample_rate"])))
    return found


def stop_engine(proc, eng):
    try:
        if eng is None:
            eng = Engine("genmod-live-stop").connect()
        r = eng.command(L.CMD_SHUTDOWN)
        print(f"engine: {r['reply']}")
        eng.close()
        proc.wait(10)
    except Exception as ex:
        print(f"the engine did not stop by command ({ex}); terminating it")
        proc.terminate()
        try:
            proc.wait(5)
        except subprocess.TimeoutExpired:
            proc.kill()


def start_engine(args, logdir):
    """The engine on the interface, both streams running; three tries, since a mixer may hold an idle device for a few
    seconds after another program closed it."""
    cmd = [str(programs.engine_dir() / programs.ENGINE), "--capture-device", args.device, "--render-device",
           args.device, "--rate", str(args.rate)] + (["--capture-shared", "--render-shared"] if args.shared else [])
    print("engine: " + " ".join(cmd))
    why = ""
    for attempt in (1, 2, 3):
        log = logdir / f"engine_{attempt}.txt"
        f = open(log, "w")
        proc = subprocess.Popen(cmd, stdout=f, stderr=subprocess.STDOUT)
        eng = None
        t0 = time.monotonic()
        while eng is None and proc.poll() is None and time.monotonic() - t0 < 10:
            try:
                e = Engine("genmod-live-check").connect()
                if e.pid == proc.pid:
                    eng = e
                else:
                    e.close()
            except EngineGone:
                pass
            time.sleep(0.2)
        if eng is not None:
            while time.monotonic() - t0 < 12:
                found = running_streams(eng)
                if 0 in found and 1 in found:
                    return proc, f, eng, found
                time.sleep(0.2)
            why = f"the engine did not run both streams on '{args.device}' within 12 s"
            stop_engine(proc, eng)
        elif proc.poll() is not None:
            why = f"the engine ended with exit code {proc.returncode}"
        else:
            why = "the engine did not appear in its directory within 10 s"
            stop_engine(proc, None)
        f.close()
        print(f"  try {attempt}: {why}; its output is in {log}")
        time.sleep(3)
    raise RuntimeError(f"{why}: the interface '{args.device}' may be missing, or held by another program (in exclusive "
                       f"mode; a mixer such as PipeWire lets an idle device go after a few seconds), or not open to "
                       f"{args.rate} Hz")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--device", default="E2x2", help="a word of the interface's name or identifier, for both streams")
    ap.add_argument("--rate", type=int, default=48000)
    ap.add_argument("--shared", action="store_true", help="both streams in shared mode, through the system's mixer")
    ap.add_argument("--port", type=int, default=8794)
    ap.add_argument("--carrier-loop", type=int, default=3,
                    help="an output that the interface returns to the input of the same number sample for sample")
    ap.add_argument("--modulator-loop", type=int, default=4, help="a second such output, for the modulating row")
    ap.add_argument("--analog-loop", type=int, default=1,
                    help="an output cabled to the input of the same number; 0: no analog checks")
    ap.add_argument("--dbfs", type=float, default=-20.0, help="the carrier's peak level, dB re full scale")
    ap.add_argument("--settle", type=float, default=0.5,
                    help="seconds for a change at the output ring to reach the inputs, at least")
    ap.add_argument("--save", help="a JSON file for the lines measured on the inputs, per case")
    args = ap.parse_args()
    loops = [args.carrier_loop, args.modulator_loop] + ([args.analog_loop] if args.analog_loop > 0 else [])
    if len(set(loops)) != len(loops) or min(loops) < 1:
        print(f"the loops must be different outputs from 1: {loops}")
        return 2
    if programs.engines_running():
        print("an engine runs already: this check starts its own on the interface, and a gateway attaches to any "
              "engine; stop it first")
        return 2
    logdir = Path(tempfile.mkdtemp(prefix="scm-genmod-live-"))
    print(f"logs in {logdir}; gateway {gateway_name()}")
    proc, elog, eng, found = start_engine(args, logdir)
    gw, glog, sm_in, sm_out = None, None, None, None
    try:
        for d, what in ((0, "input"), (1, "output")):
            name, device, channels, rate = found[d]
            print(f"  {what}: {device}, {channels} channels, {rate} Hz")
        need = max(loops)
        if found[0][2] < need or found[1][2] < need:
            raise RuntimeError(f"the loops need {need} channels each way; the streams have {found[0][2]} in and "
                               f"{found[1][2]} out")
        sm_in, sm_out = StreamMapping(found[0][0]), StreamMapping(found[1][0])
        if sm_in.rate != sm_out.rate:
            raise RuntimeError(f"the input runs at {sm_in.rate} Hz and the output at {sm_out.rate} Hz")
        glog = open(logdir / "gateway.txt", "w")
        gw = subprocess.Popen(gateway_command() + ["--port", str(args.port)], stdout=glog, stderr=subprocess.STDOUT)
        rest = Rest(f"http://127.0.0.1:{args.port}")
        t0 = time.monotonic()
        while True:
            try:
                out = rest.state("output")
                if isinstance(out, dict) and int(out.get("channels") or 0) >= need:
                    break
            except (urllib.error.URLError, ConnectionError, OSError):
                pass
            if gw.poll() is not None or time.monotonic() - t0 > 15:
                raise RuntimeError(f"the gateway did not answer with the output on port {args.port}; see "
                                   f"{logdir / 'gateway.txt'}")
            time.sleep(0.2)
        rig = Rig(args, rest, eng, sm_in, sm_out)
        print(f"u = fs / {UNIT} = {rig.u:g} Hz; windows of {N} frames; carrier {10 * rig.u:g} Hz at {args.dbfs:g} "
              f"dBFS on outputs {args.carrier_loop}{' and ' + str(args.analog_loop) if rig.an is not None else ''}")
        for i, fn in enumerate(CASES, 1):
            print(f"{i}. {fn.__doc__}")
            try:
                fn(rig)
            except Exception as e:  # a case that stops early fails; the next case still runs
                FAILED.append(f"case {i} stopped: {e!r}")
                print(f"  FAIL case {i} stopped early: {e!r}")
                traceback.print_exc()
        try:
            rest.message(type="genmod", slot="tone0", action="off")
            rig.tone(1, 1, 20.0 * math.log10(A1), 1 << rig.mo, on=False)
            rig.tone(0, 10, args.dbfs, rig.carrier_mask, on=False)
        except Exception as e:
            print(f"  the tones could not be switched off: {e!r}")
        if args.save:
            Path(args.save).write_text(json.dumps(
                {"rate": rig.fs, "u_hz": rig.u, "carrier_dbfs": args.dbfs, "inputs": found[0][1],
                 "outputs": found[1][1], "cases": rig.record}, indent=1))
            print(f"lines saved in {args.save}")
    finally:
        if gw is not None:
            gw.terminate()
            try:
                gw.wait(5)
            except subprocess.TimeoutExpired:
                gw.kill()
        for sm in (sm_in, sm_out):
            if sm is not None:
                sm.close()
        stop_engine(proc, eng)
        elog.close()
        if glog is not None:
            glog.close()
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}; logs in {logdir}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
