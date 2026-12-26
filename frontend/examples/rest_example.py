"""Controls the sound-card instrument from a program over its REST routes (notes/framework/interfaces.md, Section 39;
framework_plan.md, Section 50.9): it plays a tone, restarts the spectrum's average, waits for a fresh spectrum, reads
the scope trace and the spectrum as the binary frames the pages get, and plots them.

    python rest_example.py [--url http://127.0.0.1:8765] [--freq 1000] [--dbfs -30] [--save STEM] [--no-show]
                           [--keep-tone]

The gateway must be running (start.ps1 or start.sh) with an input stream open. The tone is tone 1 of the tone
generator, at --freq and at --dbfs (peak, dB re full scale), until the example ends, unless --keep-tone leaves it on.
The message names no outputs and no bin lock, which therefore stay as the gateway holds them (fields left out keep
their value): outputs 1 and 2 by default, or what the Generator page set last. --save writes STEM.png (600 dpi) and
STEM.pdf; --no-show draws no window. At its end the example asks for no views, also after an error, since the views
of a program's page last after the program has ended (interfaces.md, Section 39.1).

It needs Python 3.9 or later with NumPy and Matplotlib; the HTTP requests use the standard library alone. The three
routes it uses:

    POST /api/v1/message?wait=S   one page message (interfaces.md, Section 8), handled as the program's page
    GET  /api/v1/state?field=P    the state message, or one field of it
    GET  /api/v1/traces/{name}?after=N&wait=S   the newest message kept under a name, after sequence number N"""
import argparse
import json
import struct
import sys
import time
import urllib.error
import urllib.request

import numpy as np

# ---- the REST routes -------------------------------------------------------------------------------------------------


class Gateway:
    """The gateway's REST routes at one address."""

    def __init__(self, url):
        self.url = url.rstrip("/")

    def _open(self, request, timeout):
        try:
            with urllib.request.urlopen(request, timeout=timeout) as r:
                return r.status, r.headers, r.read()  # headers looked up by name in any case
        except urllib.error.HTTPError as e:  # 400, 404, ...: the body says why
            return e.code, e.headers, e.read()

    def message(self, wait=0.0, **fields):
        """Sends one page message; returns the answer: its replies, its messages and the sequence numbers."""
        body = json.dumps(fields).encode()
        request = urllib.request.Request(f"{self.url}/api/v1/message?wait={wait}", data=body, method="POST",
                                         headers={"Content-Type": "application/json"})
        status, _, data = self._open(request, timeout=wait + 30)
        answer = json.loads(data)
        if status != 200:
            raise RuntimeError(f"{fields.get('type')}: {answer.get('error')}")
        return answer

    def state(self, field=""):
        query = f"?field={field}" if field else ""
        status, _, data = self._open(urllib.request.Request(f"{self.url}/api/v1/state{query}"), timeout=30)
        if status != 200:
            raise RuntimeError(json.loads(data).get("error"))
        return json.loads(data)

    def trace(self, name, after=0, wait=0.0):
        """The newest message under a name after sequence number `after`, waiting up to `wait` s: (sequence number,
        headers, bytes or JSON), or None when none came in that time."""
        query = f"?after={after}&wait={wait}"
        status, headers, data = self._open(urllib.request.Request(f"{self.url}/api/v1/traces/{name}{query}"),
                                           timeout=wait + 30)
        if status == 204:
            return None
        if status != 200:
            raise RuntimeError(json.loads(data).get("error"))
        seq = int(headers.get("Message-Sequence", "0"))
        body = json.loads(data) if headers.get("Content-Type", "").startswith("application/json") else data
        return seq, headers, body


# ---- the binary frames (interfaces.md, Section 8) ----------------------------------------------------------------------

HEADER = struct.Struct("<IIIIdd")  # kind, channels, points, flags, x0, dx: 32 bytes, little-endian


def decode(frame):
    """A scope trace (kind 1) or a spectrum (kind 2): the header's fields and the values as channels x points. A scope
    trace with flag bit 20 holds m frames before and after its span, m in bits 24 to 31, for the page's reconstruction
    near the span's ends (interfaces.md, Section 8): they are dropped here, x0 being the span's first frame's."""
    kind, channels, points, flags, x0, dx = HEADER.unpack_from(frame, 0)
    values = np.frombuffer(frame, dtype="<f4", count=channels * points, offset=HEADER.size).reshape(channels, points)
    if kind == 1 and flags & (1 << 20):
        m = (flags >> 24) & 0xFF
        values = values[:, m:points - m]
    return {"kind": kind, "flags": flags, "x0": x0, "dx": dx, "values": values}


# ---- the run -----------------------------------------------------------------------------------------------------------

# A views message that asks for nothing: the four views a page has by default named off, and the others, left out, off
# (interfaces.md, Section 8, the views row). The views of a program's page last until it changes them, after the program
# has ended (interfaces.md, Section 39.1), so the example sends this at its end, also after an error.
NO_VIEWS = dict(type="views", scope=False, spectrum=False, spectrogram=False, readout=False)


def views_off(gw):
    try:
        gw.message(**NO_VIEWS)
    except (OSError, RuntimeError):
        pass  # the gateway cannot be reached or refused it: there is nothing more the program can do


def refused(answer):
    """The replies of the answer that say the gateway or the engine refused (interfaces.md, Section 8.3)."""
    return [text for text in answer["replies"].values() if "refused" in text.lower()]


def measure(gw, freq, dbfs, keep_tone):
    try:
        return measure_views_on(gw, freq, dbfs, keep_tone)
    finally:
        views_off(gw)


def measure_views_on(gw, freq, dbfs, keep_tone):
    state = gw.state()
    if state.get("input") is None:
        raise RuntimeError("the gateway has no input stream open: open one from the pages' Settings")
    rate = float(state["input"]["rate"])
    # the views this program asks for; every view a page has is named, so that none stays on by default
    gw.message(type="views", scope=True, spectrum=True, spectrogram=False, readout=True)
    answer = gw.message(type="tone", freq_hz=freq, dbfs=dbfs, on=True)
    if refused(answer):
        raise RuntimeError("the tone was refused: " + "; ".join(refused(answer)))
    try:
        # restart the spectrum's average, then wait for the readout to count the average complete (or, for an
        # unbounded average, one segment): the spectrum after that is measured after the tone was set
        answer = gw.message(type="spectrum", action="restart")
        seq = answer["sequences"].get("readout", 0)
        deadline = time.monotonic() + 60
        segments = 0
        while time.monotonic() < deadline:
            got = gw.trace("readout", after=seq, wait=5)
            if got is None:
                continue
            seq, _, readout = got
            segments, target = readout.get("segments", 0), readout.get("target", 0)
            if segments >= max(target, 1):
                break
        else:
            raise RuntimeError("no fresh spectrum within 60 s")
        _, headers, frame = gw.trace("spectrum", wait=5)
        spectrum = decode(frame)
        spectrum["span"] = (int(headers.get("Message-First-Index", -1)), int(headers.get("Message-End-Index", -1)))
        spectrum["segments"] = segments
        _, _, frame = gw.trace("scope", wait=5)
        scope = decode(frame)
    finally:
        if not keep_tone:
            gw.message(type="tone", on=False)
    return rate, scope, spectrum


# ---- the plot (the project's plotting style) ----------------------------------------------------------------------------

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "warm_accent": "#9E403D", "cool_accent": "#477A57", "text": "#272727",
          "axes": "#000000", "background": "#FFFFFF"}


def plot(rate, scope, spectrum, freq, dbfs, save, show):
    import matplotlib
    if not show:
        matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": FONT_SIZE,
        "axes.labelsize": FONT_SIZE, "xtick.labelsize": FONT_SIZE, "ytick.labelsize": FONT_SIZE,
        "legend.fontsize": FONT_SIZE, "axes.linewidth": 0.8, "xtick.top": True, "ytick.right": True,
        "xtick.direction": "in", "ytick.direction": "in", "legend.frameon": False, "axes.grid": False,
        "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight"})
    colors = [COLORS["primary"], COLORS["warm_accent"], COLORS["cool_accent"]]

    fig = plt.figure(figsize=(4.2 + 2.0, 2 * 2.6), constrained_layout=True)
    grid = fig.add_gridspec(2, 2, width_ratios=[4.2, 2.0])
    ax_t, ax_f = fig.add_subplot(grid[0, 0]), fig.add_subplot(grid[1, 0])
    notes = fig.add_subplot(grid[:, 1])
    notes.axis("off")

    # the scope: one row per input channel; minimum-maximum pairs (flag bit 0) drawn as their band, pair k at x0 + k dx
    v = scope["values"]
    for ch in range(v.shape[0]):
        c = colors[ch % len(colors)]
        if scope["flags"] & 1:
            lo, hi = v[ch, 0::2], v[ch, 1::2]
            t = (scope["x0"] + scope["dx"] * np.arange(lo.size)) * 1e3
            ax_t.fill_between(t, lo, hi, color=c, linewidth=0, alpha=0.8, label=f"Input {ch + 1}")
        else:
            t = (scope["x0"] + scope["dx"] * np.arange(v.shape[1])) * 1e3
            ax_t.plot(t, v[ch], color=c, linewidth=1.5, label=f"Input {ch + 1}")
    ax_t.set_xlabel(r"Time from the trigger, $t$ (ms)")
    ax_t.set_ylabel(r"Sample, $x$ (FS)")

    # the spectrum: dB re full scale per bin, bin k at x0 + k dx; the cross row (flag bit 1) left out
    s = spectrum["values"]
    rows = s.shape[0] - (1 if spectrum["flags"] & 2 else 0)
    f = spectrum["x0"] + spectrum["dx"] * np.arange(s.shape[1])
    for ch in range(rows):
        ax_f.plot(f[1:], s[ch, 1:], color=colors[ch % len(colors)], linewidth=1.5, label=f"Input {ch + 1}")
    ax_f.set_xscale("log")
    ax_f.set_xlabel(r"Frequency, $f$ (Hz)")
    ax_f.set_ylabel(r"Level, $L$ (dBFS)")

    first, end = spectrum["span"]
    minus = lambda x: f"{x:g}".replace("-", "\u2212")  # a true minus, as on the axes
    lines = [rf"Tone: {freq:g} Hz at {minus(dbfs)} dBFS",
             rf"Input rate: {rate / 1000:g} kHz",
             rf"Bin width: {spectrum['dx']:.3g} Hz",
             rf"Segments averaged: {spectrum['segments']}"]
    if first >= 0 and end > first:
        lines.append(rf"Spectrum's input: {(end - first) / rate:.3g} s")
    legend = notes.legend(*ax_t.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                          borderaxespad=0.0, borderpad=0.0)
    notes.annotate("\n".join(lines), xy=(0.0, 0.0), xycoords=legend, xytext=(0, -10), textcoords="offset points",
                   ha="left", va="top", linespacing=1.5)
    if save:
        fig.savefig(save + ".png", dpi=600)
        fig.savefig(save + ".pdf")
        print(f"wrote {save}.png and {save}.pdf")
    if show:
        plt.show()
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--url", default="http://127.0.0.1:8765", help="the gateway's address")
    ap.add_argument("--freq", type=float, default=1000.0, help="the tone's frequency, Hz")
    ap.add_argument("--dbfs", type=float, default=-30.0, help="the tone's peak level, dB re full scale")
    ap.add_argument("--save", default="", help="write STEM.png and STEM.pdf")
    ap.add_argument("--no-show", action="store_true", help="draw no window")
    ap.add_argument("--keep-tone", action="store_true", help="leave the tone on at the end")
    args = ap.parse_args()
    gw = Gateway(args.url)
    try:
        rate, scope, spectrum = measure(gw, args.freq, args.dbfs, args.keep_tone)
    except (OSError, RuntimeError) as e:
        print(f"rest_example: {e}", file=sys.stderr)
        sys.exit(1)
    s = spectrum["values"][0]
    k = int(np.argmax(s[1:])) + 1
    print(f"strongest bin of input 1: {spectrum['x0'] + k * spectrum['dx']:.2f} Hz at {s[k]:.1f} dBFS")
    plot(rate, scope, spectrum, args.freq, args.dbfs, args.save, not args.no_show)


if __name__ == "__main__":
    main()
