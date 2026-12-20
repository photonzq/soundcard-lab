"""Slip test of an interface's output-to-input alignment (framework_plan.md, Section 70). It opens the interface's
streams again and again, plays one tone on the outputs given while recording the inputs given and the engine's output
ring, and finds in each opening the events that move the alignment: lasting phase steps of whole frames (a slip; the
E2x2 inserts whole USB packets of silence into its playback, Section 69.5), runs of exact zeros inside the signal
(where silence arrives as samples, as on a digital loop), and dips of the tone's amplitude. Each opening is appended as
one JSON line to a results file under a condition label, so that runs under different conditions (power supply, port,
cable, rate, host load) can be compared with --summary: per condition the share of openings that slipped with its 95 %
interval, the slips' times after the streams started and their sizes, and Fisher's exact test between each pair of
conditions.

    python frontend/checks/loopback_slip_test.py [--device E2x2] [--capture-device NAME] [--render-device NAME]
        [--rate 192000] [--openings 30] [--seconds 100] [--outputs 1,3] [--inputs 1,2,3] [--freq 1000] [--dbfs -10]
        [--label NAME] [--results FILE] [--pause 3]
    python frontend/checks/loopback_slip_test.py --summary FILE

It prints a line when each opening starts and one when it ends (its result and where it was appended), and between them
a status line with the seconds recorded, the tally so far and the time left in the series.

Wire the outputs given back to the inputs given (a cable, a digital loop of the interface, or both). The script plays
sound on those outputs only, starts the engine itself (SCM_ENGINE_BIN names another build, as for the other live
checks) in exclusive mode on the interface whose name contains --device, and refuses to start while another engine
runs. The tone's frequency must divide the rate (192 frames a cycle at 1 kHz and 192 kHz). The recording of an opening
begins about 1 s after the streams start, so a slip in the first second is not seen. On Linux the kernel's USB and
power messages during each opening are kept with it.

On Windows the E2x2's driver offers stereo devices only ('Analog 1/2', 'Loopback 1/2', 'Loopback 3/4' for capture,
'Playback 1/2', 'Playback 3/4', 'Playback 5/6' for render) and accepts exclusive mode only at the rate set in its
control panel, and the engine opens one capture device, so name the two devices, give that rate (or --shared) and
stay within two channels, for the analog loop for example (Section 70.5)
    --capture-device "Analog 1/2" --render-device "Playback 1/2" --rate 192000 --outputs 1 --inputs 1,2

With --asio NAME (Windows, an engine built with ENGINE_WITH_ASIO) the engine runs both streams on that ASIO driver
instead of WASAPI, with every channel of it, the driver's callback feeding both (framework_plan.md, Section 110.18);
--asio-size sets its buffer in frames per half (default: the driver's preferred size), and the device options and
--shared do not apply. Each opening then keeps the engine's console lines on the ASIO stream (`engine_asio_lines`:
callbacks longer than a half, jumps of the position, the driver's messages), and its end line names the last count.
On the E2x2, whose ASIO driver gives inputs 3 to 6 as the digital loop of outputs 3 to 6 (its preferred size at
192 kHz is 2048 frames, and it offers 32 to 8192):
    --asio "TOPPING Pro USB Audio Device" --asio-size 256 --rate 192000 --outputs 1,2,3 --inputs 1,2,3"""
import argparse
import json
import math
import platform
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from scm_client import layout as L  # noqa: E402
from scm_client import programs  # noqa: E402
from scm_client.engine import Engine, EngineGone  # noqa: E402
from scm_client.reader import copy_range  # noqa: E402

# One USB high-speed microframe, the interval of an isochronous packet with bInterval 1 (USB 2.0 specification,
# Section 9.6.6, Table 9-13; framework_plan.md, reference [U4]); a slip is reported also in these packets.
PACKET_S = 125e-6
STEP_RAD = 0.05  # a cycle whose phase moves by more than this from the previous one belongs to an event
DIP = 0.5  # a cycle whose amplitude falls below this share of the channel's median belongs to an event
WHOLE = 0.05  # a lasting step within this many frames of a whole, non-zero number of frames is a slip


def engine_running():
    try:
        e = Engine("slip-test-probe").connect()
        e.close()
        return True
    except (EngineGone, FileNotFoundError, ValueError, OSError):
        return False


def demod(x, rate, freq):
    """The tone's complex amplitude in each whole cycle (rate / freq frames)."""
    per = rate // freq
    n = (len(x) // per) * per
    k = np.arange(n)
    z = (x[:n].astype(np.float64) * np.exp(-2j * np.pi * freq * k / rate)).reshape(-1, per).mean(axis=1) * 2
    return z, per


def tone_events(x, rate, freq, t_first):
    """Dips and lasting phase steps of whole cycles: time after the streams started (s), cycles, the smallest
    amplitude relative to the median, and the lasting step in frames (positive: a longer delay)."""
    z, per = demod(x, rate, freq)
    if len(z) < 10:
        return [], 0.0
    a = np.abs(z)
    med = float(np.median(a))
    ph = np.unwrap(np.angle(z))
    dph = np.diff(ph, prepend=ph[0])
    bad = (a < DIP * med) | (np.abs(dph) > STEP_RAD)
    out = []
    i, m = 0, len(ph)
    while i < m:
        if not bad[i]:
            i += 1
            continue
        j = i
        while j + 1 < m and (bad[j + 1] or (j + 2 < m and bad[j + 2])):
            j += 1
        before = float(np.median(ph[max(0, i - 50):max(1, i - 2)])) if i > 3 else float(ph[0])
        after = float(np.median(ph[j + 3:j + 53])) if j + 53 < m else float(ph[-1])
        out.append({"t_s": round(t_first + i * per / rate, 4), "cycles": int(j - i + 1),
                    "min_amp_rel": round(float(a[i:j + 1].min() / med), 4),
                    "step_frames": round(-(after - before) * rate / (2 * math.pi * freq), 3)})
        i = j + 1
    return out, med


def zero_runs(x, rate, t_first):
    """Runs of 2 or more exact zeros with a non-zero sample on both sides."""
    z = x == 0
    edges = np.flatnonzero(np.diff(np.concatenate([[0], z.astype(np.int8), [0]])))
    out = []
    for a, b in zip(edges[::2], edges[1::2]):
        if b - a >= 2 and a > 0 and b < len(x):
            out.append({"t_s": round(t_first + a / rate, 4), "frames": int(b - a),
                        "packets": round((b - a) / (rate * PACKET_S), 3)})
    return out


def kernel_messages(since):
    """The kernel's USB and power messages since `since` (Linux, journalctl), or None where they cannot be read."""
    if platform.system() != "Linux":
        return None
    try:
        r = subprocess.run(["journalctl", "-k", "--since", since, "--no-pager", "-o", "short-precise"],
                           capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    keys = ("usb", "xhci", "power", "over-current", "overcurrent", "pcie", "thunderbolt", "snd", "audio")
    return [ln.split(" kernel: ", 1)[-1] for ln in r.stdout.splitlines() if any(k in ln.lower() for k in keys)
            and "Unlikely big volume" not in ln and "FU [" not in ln]


def one_opening(a, engine_path, report=None):
    rec = {"label": a.label, "started": datetime.now().isoformat(timespec="seconds"), "rate": a.rate, "freq": a.freq,
           "dbfs": a.dbfs, "seconds": a.seconds, "outputs": a.outputs, "inputs": a.inputs, "device": a.device,
           "capture_name": a.capture_device, "render_name": a.render_device, "shared": a.shared,
           "system": platform.system()}
    if a.asio:
        rec.update({"asio": a.asio, "asio_size": a.asio_size})
    since = time.strftime("%Y-%m-%d %H:%M:%S")
    elog = tempfile.TemporaryFile(mode="w+")
    if a.asio:  # both streams on the ASIO driver (framework_plan.md, Section 110.18)
        streams = ["--asio", a.asio, "--rate", str(a.rate)] + (["--asio-size", str(a.asio_size)] if a.asio_size else [])
    else:
        streams = (["--capture-device", a.capture_device, "--render-device", a.render_device, "--rate", str(a.rate)]
                   + (["--capture-shared", "--render-shared"] if a.shared else []))
    eng = subprocess.Popen([str(engine_path)] + streams, stdout=elog, stderr=subprocess.STDOUT)
    e = None
    try:
        t0 = time.monotonic()
        while time.monotonic() - t0 < 15 and e is None:
            try:
                c = Engine("slip-test").connect()
                if c.pid == eng.pid:
                    e = c
                else:
                    c.close()
            except (EngineGone, FileNotFoundError, ValueError, OSError):
                time.sleep(0.2)
        if e is None:
            code = eng.poll()
            elog.flush()
            elog.seek(0)
            said = " | ".join(ln.strip() for ln in elog.read().splitlines()[-6:] if ln.strip())
            rec["failed"] = ("the engine did not start" + (f" (it exited with {code})" if code is not None else "")
                             + (f"; it said: {said}" if said else ""))
            return rec
        slots = {}
        t0 = time.monotonic()
        while time.monotonic() - t0 < 10 and len(slots) < 2:
            st = e.state()
            slots = {("render" if int(s["direction"]) == 1 else "capture"): k for k, s in enumerate(st["streams"])
                     if int(s["in_use"]) and int(s["write_count"]) > 0}
            time.sleep(0.1)
        if len(slots) < 2:
            names = {nm: bytes(st["streams"][k]["device_name"]).rstrip(b"\x00").decode(errors="replace")
                     for nm, k in slots.items()}
            rec["failed"] = ("the engine did not open both streams (opened: "
                             + (", ".join(f"{nm} '{v}'" for nm, v in names.items()) or "none") + ")")
            return rec
        st = e.state()
        for name, k in slots.items():
            s = st["streams"][k]
            rec[f"{name}_device"] = bytes(s["device_name"]).rstrip(b"\x00").decode(errors="replace")
            rec[f"{name}_rate"] = int(s["sample_rate"])
        if rec["capture_rate"] != a.rate or rec["render_rate"] != a.rate:
            rec["failed"] = f"the streams run at {rec['capture_rate']} and {rec['render_rate']} Hz, not {a.rate}"
            return rec
        cap, ren = e.stream(slots["capture"]), e.stream(slots["render"])
        if max(a.inputs) > cap.channels or max(a.outputs) > ren.channels:
            rec["failed"] = (f"the capture device '{rec['capture_device']}' has {cap.channels} inputs and the "
                             f"render device '{rec['render_device']}' {ren.channels} outputs; choose --inputs and "
                             f"--outputs within them (on Windows the E2x2's driver offers stereo devices only)")
            return rec
        fields = ("gap_events", "gap_frames", "refused_packets", "discontinuities", "timestamp_errors",
                  "silent_packets", "repeated_packets", "position_corrections", "time_mismatches")
        c0 = {n: {f: int(e.state()["streams"][k][f]) for f in fields} for n, k in slots.items()}
        ev0 = e.event_count()
        mask = sum(1 << (o - 1) for o in a.outputs)
        r = e.command(L.CMD_TONE_SET, target=0, args=(float(a.freq), 10 ** (a.dbfs / 20.0)), iargs=(mask,))
        start_out = int(r["results"][0])
        time.sleep(0.3)
        n = int(a.seconds * a.rate)
        ci0 = cap.write_count()
        ri0 = max(ren.write_count(), start_out + int(0.3 * a.rate))
        cin = np.zeros((n, len(a.inputs)), dtype=np.float32)
        rout = np.zeros((n, len(a.outputs)), dtype=np.float32)
        got = {"capture": 0, "render": 0}
        lost = {"capture": 0, "render": 0}
        t_rec = time.monotonic()
        while min(got.values()) < n and time.monotonic() - t_rec < a.seconds + 10:
            for name, s, i0, buf, chans in (("capture", cap, ci0, cin, [c - 1 for c in a.inputs]),
                                            ("render", ren, ri0, rout, [o - 1 for o in a.outputs])):
                g = got[name]
                end = min(i0 + n, s.write_count())
                if end - (i0 + g) <= 0:
                    continue
                d = copy_range(s, i0 + g, end)
                if d is None:
                    lost[name] += end - (i0 + g)
                else:
                    buf[g:end - i0] = d[:, chans]
                got[name] = end - i0
            time.sleep(0.02)
            if report is not None:
                report(got["capture"] / a.rate)
        if report is not None:
            report(None)
        c1 = {n_: {f: int(e.state()["streams"][k][f]) for f in fields} for n_, k in slots.items()}
        events, _ = e.events(ev0)
        e.command(L.CMD_TONE_OFF, target=0)
        rec.update({"recorded_from_s": round(ci0 / a.rate, 4), "recorded_s": round(got["capture"] / a.rate, 3),
                    "frames_lost_reading": lost, "engine_events": len(events),
                    "counters": {nm: {f: c1[nm][f] - c0[nm][f] for f in fields} for nm in c1}})
        t_in = ci0 / a.rate
        rec["channels"] = {}
        for j, ch in enumerate(a.inputs):
            ev, med = tone_events(cin[:got["capture"], j], a.rate, a.freq, t_in)
            rec["channels"][f"input {ch}"] = {"median_dbfs": round(20 * math.log10(max(med, 1e-12)), 2),
                                              "events": ev, "zero_runs": zero_runs(cin[:got["capture"], j], a.rate,
                                                                                   t_in)}
        for j, ch in enumerate(a.outputs):
            ev, med = tone_events(rout[:got["render"], j], a.rate, a.freq, ri0 / a.rate)
            rec["channels"][f"output ring {ch}"] = {"median_dbfs": round(20 * math.log10(max(med, 1e-12)), 2),
                                                    "events": ev}
        rec["slips"] = slips_of(rec)
        return rec
    finally:
        if e is not None:
            try:
                e.command(L.CMD_SHUTDOWN)
                e.close()
            except Exception:
                pass
        try:
            eng.wait(10)
        except subprocess.TimeoutExpired:
            eng.kill()
        rec["kernel"] = kernel_messages(since)
        if a.asio:  # the engine's console lines on the ASIO stream: late callbacks, jumps, the driver's messages
            try:
                elog.flush()
                elog.seek(0)
                text = elog.read()
            except (OSError, UnicodeDecodeError):
                text = ""
            rec["engine_asio_lines"] = [ln.strip() for ln in text.splitlines() if "ASIO" in ln]


def slips_of(rec):
    """Lasting steps of a whole, non-zero number of frames on the inputs, merged across inputs within 0.1 s."""
    found = []
    for name, c in rec["channels"].items():
        if not name.startswith("input"):
            continue
        for ev in c["events"]:
            s = ev["step_frames"]
            if abs(s - round(s)) <= WHOLE and round(s) != 0:
                found.append((ev["t_s"], int(round(s)), name))
    found.sort()
    merged = []
    for t, s, name in found:
        if merged and abs(t - merged[-1]["t_s"]) <= 0.1 and merged[-1]["frames"] == s:
            if name not in merged[-1]["inputs"]:  # an input with two events in the 0.1 s is listed once
                merged[-1]["inputs"].append(name)
        else:
            merged.append({"t_s": t, "frames": s, "packets": round(s / (rec["rate"] * PACKET_S), 3), "inputs": [name]})
    for m in merged:
        z = [zr["frames"] for c in rec["channels"].values() for zr in c.get("zero_runs", [])
             if abs(zr["t_s"] - m["t_s"]) <= 0.01]
        m["zero_frames"] = max(z) if z else 0
    return merged


def clopper_pearson(k, n, conf=0.95):
    try:
        from scipy.stats import beta
    except ImportError:  # Wilson's interval instead
        z = 1.959963984540054
        p = k / n
        c = (p + z * z / (2 * n)) / (1 + z * z / n)
        h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
        return max(0.0, c - h), min(1.0, c + h)
    lo = 0.0 if k == 0 else float(beta.ppf((1 - conf) / 2, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(1 - (1 - conf) / 2, k + 1, n - k))
    return lo, hi


def fisher_exact(k1, n1, k2, n2):
    """Two-sided p of Fisher's exact test for k1 of n1 against k2 of n2."""
    total, kt = n1 + n2, k1 + k2

    def p_of(x):
        return math.comb(n1, x) * math.comb(n2, kt - x) / math.comb(total, kt)
    p0 = p_of(k1)
    lo, hi = max(0, kt - n2), min(n1, kt)
    return min(1.0, sum(p_of(x) for x in range(lo, hi + 1) if p_of(x) <= p0 * (1 + 1e-9)))


def summary(path):
    rows = [json.loads(ln) for ln in Path(path).read_text(encoding="utf-8").splitlines() if ln.strip()]
    groups = {}
    for r in rows:
        groups.setdefault(r.get("label", ""), []).append(r)
    stats = {}
    for label, rs in groups.items():
        ok = [r for r in rs if "failed" not in r]
        n = len(ok)
        slipped = [r for r in ok if r.get("slips")]
        k = len(slipped)
        slips = [s for r in ok for s in r.get("slips", [])]
        times = sorted(s["t_s"] for s in slips)
        sizes = {}
        for s in slips:
            sizes[s["packets"]] = sizes.get(s["packets"], 0) + 1
        zr = sum(len(c.get("zero_runs", [])) for r in ok for c in r["channels"].values())
        ring = sum(len(c["events"]) for r in ok for nm, c in r["channels"].items() if nm.startswith("output ring"))
        counters = sum(v for r in ok for c in r.get("counters", {}).values() for v in c.values())
        print(f"\n{label or '(no label)'}: {n} openings ({len(rs) - n} failed), rates {sorted({r['rate'] for r in ok})} Hz, "
              f"each recorded {min((r['recorded_s'] for r in ok), default=0):.0f} s from about "
              f"{np.median([r['recorded_from_s'] for r in ok]) if ok else 0:.1f} s after the streams started")
        if n:
            lo, hi = clopper_pearson(k, n)
            print(f"  openings with a slip: {k} of {n} = {100 * k / n:.0f} % (95 % interval {100 * lo:.0f} to "
                  f"{100 * hi:.0f} %); slips in all: {len(slips)}; openings with more than one: "
                  f"{sum(1 for r in slipped if len(r['slips']) > 1)}")
        if times:
            print(f"  slip times after the streams started (s): " + ", ".join(f"{t:.2f}" for t in times))
            print(f"  median {np.median(times):.2f} s, from {times[0]:.2f} to {times[-1]:.2f} s")
            print(f"  sizes (USB packets of 125 us: count): " + ", ".join(f"{p:g}: {c}" for p, c in sorted(sizes.items())))
            print(f"  slips with a run of zeros on an input at the same time: "
                  f"{sum(1 for s in slips if s['zero_frames'])} of {len(slips)}")
        print(f"  runs of exact zeros in the inputs: {zr}; events in the engine's output ring: {ring}; "
              f"engine counter increments: {counters}")
        stats[label] = (k, n)
    labels = [lb for lb in stats if stats[lb][1]]
    if len(labels) > 1:
        print("\nFisher's exact test of the share of openings with a slip, each pair of conditions:")
        for i in range(len(labels)):
            for j in range(i + 1, len(labels)):
                (k1, n1), (k2, n2) = stats[labels[i]], stats[labels[j]]
                print(f"  {labels[i]} ({k1}/{n1}) against {labels[j]} ({k2}/{n2}): p = "
                      f"{fisher_exact(k1, n1, k2, n2):.3f}")


def duration(seconds):
    """A duration as minutes and seconds."""
    s = int(round(seconds))
    return f"{s // 60} min {s % 60:02d} s" if s >= 60 else f"{s} s"


class Progress:
    """The status of a series: a line when each opening starts and one when it ends; between them a status line with
    the seconds recorded, the tally so far and the time left, rewritten every second in a terminal and printed every
    10 s when the output goes to a file."""

    def __init__(self, total, seconds):
        self.tty = sys.stdout.isatty()
        self.total, self.seconds = total, seconds
        self.t0 = self.t_open = time.monotonic()
        self.done = self.slipped = self.slips = 0
        self.k = 0
        self.last = -1e9
        self.width = 0

    def left(self):
        now = time.monotonic()
        per = (self.t_open - self.t0) / self.done if self.done else self.seconds + 15.0
        return max(0.0, per * (self.total - self.done) - (now - self.t_open))

    def tally(self):
        return f"so far {self.slipped} of {self.done} openings slipped ({self.slips} slips)"

    def _status(self, text):
        if self.tty:
            self.width = max(self.width, len(text))
            sys.stdout.write("\r" + text.ljust(self.width))
            sys.stdout.flush()
        else:
            print(text, flush=True)

    def _clear(self):
        if self.tty and self.width:
            sys.stdout.write("\r" + " " * self.width + "\r")
            sys.stdout.flush()
        self.width = 0

    def begin(self, k):
        self.k = k
        self.t_open = time.monotonic()
        self.last = -1e9
        print(f"opening {k}/{self.total} started at {time.strftime('%H:%M:%S')}", flush=True)

    def recording(self, recorded_s):
        """Called while an opening records (seconds recorded so far), and with None when its analysis begins."""
        now = time.monotonic()
        if recorded_s is None:
            self._status(f"  opening {self.k}/{self.total}: recorded {self.seconds:g} s, analysing; {self.tally()}")
            return
        if now - self.last < (1.0 if self.tty else 10.0):
            return
        self.last = now
        self._status(f"  opening {self.k}/{self.total}: recorded {recorded_s:.0f} of {self.seconds:g} s; "
                     f"{self.tally()}; about {duration(self.left())} left in the series")

    def end(self, text, slipped, slips):
        self.done += 1
        self.slipped += int(slipped)
        self.slips += slips
        self._clear()
        print(text, flush=True)


def channel_list(text):
    return [int(v) for v in text.split(",") if v.strip()]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--device", default="E2x2", help="a word of the interface's name")
    ap.add_argument("--capture-device", help="part of the input device's name, if it differs from --device "
                    "(on Windows the E2x2's driver names them 'Analog 1/2', 'Loopback 1/2', ...)")
    ap.add_argument("--render-device", help="part of the output device's name, if it differs from --device "
                    "(on Windows 'Playback 1/2', ...)")
    ap.add_argument("--rate", type=int, default=192000)
    ap.add_argument("--shared", action="store_true", help="open both streams in shared mode, for drivers that "
                    "refuse exclusive mode; the streams then run at the rate the device runs at")
    ap.add_argument("--asio", metavar="NAME", help="run both streams on this ASIO driver instead of WASAPI (Windows, "
                    "an engine built with ENGINE_WITH_ASIO); the device options and --shared do not apply")
    ap.add_argument("--asio-size", type=int, default=0, help="with --asio: frames per half of the driver's buffer "
                    "(default: the driver's preferred size)")
    ap.add_argument("--openings", type=int, default=30)
    ap.add_argument("--seconds", type=float, default=100.0, help="recording per opening")
    ap.add_argument("--outputs", type=channel_list, default=[1, 3], help="outputs that play the tone, from 1")
    ap.add_argument("--inputs", type=channel_list, default=[1, 2, 3], help="inputs recorded, from 1")
    ap.add_argument("--freq", type=int, default=1000)
    ap.add_argument("--dbfs", type=float, default=-10.0, help="the tone's peak level")
    ap.add_argument("--label", default="", help="the condition, such as the power supply used")
    ap.add_argument("--results", default="slip_results.jsonl", help="file the openings are appended to")
    ap.add_argument("--pause", type=float, default=3.0, help="seconds between openings")
    ap.add_argument("--summary", metavar="FILE", help="summarise a results file instead of measuring")
    a = ap.parse_args()
    a.capture_device = a.capture_device or a.device
    a.render_device = a.render_device or a.device
    if a.summary:
        summary(a.summary)
        return 0
    if a.rate % a.freq:
        print(f"the tone's frequency {a.freq} Hz does not divide the rate {a.rate} Hz")
        return 2
    if a.asio and a.shared:
        print("--shared does not apply with --asio: the ASIO driver is the only client of the device")
        return 2
    if engine_running():
        print("an engine already runs; stop it first (only one engine can use the device)")
        return 2
    engine_path = programs.engine_dir() / programs.ENGINE
    results = Path(a.results).resolve()
    held = sum(1 for ln in results.read_text(encoding="utf-8").splitlines() if ln.strip()) if results.exists() else 0
    where_dev = (f"'{a.device}'" if a.capture_device == a.render_device == a.device else
                 f"capture '{a.capture_device}' and render '{a.render_device}'")
    if a.asio:
        where_dev = (f"the ASIO driver '{a.asio}'"
                     + (f" with buffers of {a.asio_size} frames" if a.asio_size else " at its preferred buffer size"))
    print(f"Slip test: {a.openings} openings of {a.seconds:g} s each at {a.rate} Hz on {where_dev}, {a.freq} Hz at "
          f"{a.dbfs:g} dBFS on outputs {a.outputs}, recording inputs {a.inputs}", flush=True)
    print(f"  engine:  {engine_path}", flush=True)
    print(f"  label:   '{a.label}'", flush=True)
    print(f"  results: appended to {results} ({held} openings in it before this run)", flush=True)
    prog = Progress(a.openings, a.seconds)
    for k in range(1, a.openings + 1):
        prog.begin(k)
        rec = one_opening(a, engine_path, prog.recording)
        rec["opening"] = k
        with open(results, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
        held += 1
        where = f"appended as opening {held} of {results}"
        ended = time.strftime("%H:%M:%S")
        if "failed" in rec:
            prog.end(f"opening {k}/{a.openings} ended at {ended}: FAILED: {rec['failed']}; {where}", False, 0)
            if k == 1:
                return 1
        else:
            ring = sum(len(c["events"]) for nm, c in rec["channels"].items() if nm.startswith("output ring"))
            result = "; ".join(
                f"SLIP of {s['frames']} frames ({s['packets']:g} packets) at {s['t_s']:.2f} s on "
                f"{', '.join(s['inputs'])}" + (f", {s['zero_frames']} zero frames" if s['zero_frames'] else "")
                for s in rec["slips"]) or "no slip"
            asio = [ln.split("] ", 2)[-1] for ln in rec.get("engine_asio_lines", []) if "since the start" in ln]
            prog.end(f"opening {k}/{a.openings} ended at {ended}: {result}"
                     + (f"; output ring events {ring}" if ring else "") + (f"; {asio[-1]}" if asio else "")
                     + f"; {where}", bool(rec["slips"]), len(rec["slips"]))
        if k < a.openings:
            time.sleep(a.pause)
    print(f"\nseries done: {prog.slipped} of {prog.done} openings slipped ({prog.slips} slips); all openings of "
          f"{results}:", flush=True)
    summary(results)
    return 0


if __name__ == "__main__":
    sys.exit(main())
