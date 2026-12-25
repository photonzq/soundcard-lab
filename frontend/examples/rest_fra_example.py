"""Measures a frequency response from a program over the sound-card instrument's REST routes (notes/framework/
interfaces.md, Sections 13 and 39): it starts a stepped-sine FRA run with one request that waits until the run has
ended, reads the run's reply, its end state and its result, prints the points and draws the gain and the phase.

    python rest_fra_example.py [--url http://127.0.0.1:8765] [--low 20] [--high 20000] [--points 31] [--dbfs -30]
                               [--output 1] [--response 1] [--reference 0] [--outputs MASK] [--settle-ms 50]
                               [--dwell-ms 100] [--timeout 600] [--save STEM] [--no-show]

The gateway must be running (start.ps1 or start.sh) with an input and an output stream open. Channels are numbered from
1, as on the pages. --output is the output the response is measured against and --response the input that receives
it. --reference 0 measures against the generator, --reference N against input N (H1 = response / reference). Each run
first plays a short pilot and finds it on the reference input (on the response input with the generator), to know
where the excitation begins, unless, for a run against the generator, a delay that the FRA page's Align delay kept
serves (interfaces.md, Section 13.5); a path through the air may be too weak for the pilot, and the run then ends
"failed", while a cable from the output to the input is not. --outputs is the mask of the outputs the excitation plays on (bit 0 = output 1); left out, it stays
as the gateway holds it, the FRA page's output boxes. The level --dbfs is the excitation's peak in dB re full
scale.

The run is one request: POST /api/v1/message?wait=S with {"type": "fra", "action": "start", ...} answers once the run
has ended (complete, cancelled or failed) or after S seconds (--timeout), with the FRA's reply among the answer's
messages. Ctrl-C cancels the run. The status and the result come from GET /api/v1/traces/fra_status and
/api/v1/traces/fra_result, which the program's page receives because it shows the view "fra" (an FRA start is taken
only from a page that shows it, interfaces.md, Section 8); at its end the example asks for no views again, also after
an error, since the views of a program's page last after the program has ended (interfaces.md, Section 39.1). Exit
code 0 for a complete run, 2 for a run that ended without a result, 1 for an error.

It needs Python 3.9 or later with NumPy and Matplotlib; the HTTP requests use the standard library alone."""
import argparse
import json
import sys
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
        """Sends one page message; returns the answer: done, waited_s, replies, messages and the sequence numbers."""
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
        JSON), or None when none came in that time."""
        query = f"?after={after}&wait={wait}"
        status, headers, data = self._open(urllib.request.Request(f"{self.url}/api/v1/traces/{name}{query}"),
                                           timeout=wait + 30)
        if status == 204:
            return None
        if status != 200:
            raise RuntimeError(json.loads(data).get("error"))
        return int(headers.get("Message-Sequence", "0")), json.loads(data)


# ---- the run -----------------------------------------------------------------------------------------------------------

# The rows of a stepped sine's result (interfaces.md, Section 13): each a list over the points, null where the engine
# has no value.
ROW_FREQ, ROW_GAIN, ROW_PHASE, ROW_SNR = 0, 1, 2, 10  # frequency (Hz), gain (dB), phase (degrees), SNR (dB)
END_STATES = ("complete", "cancelled", "failed")


# A views message that asks for nothing: the four views a page has by default named off, and the others, left out, off
# (interfaces.md, Section 8, the views row). The views of a program's page last until it changes them, after the program
# has ended (interfaces.md, Section 39.1), so the example sends this at its end, also after an error.
NO_VIEWS = dict(type="views", scope=False, spectrum=False, spectrogram=False, readout=False)


def views_off(gw):
    try:
        gw.message(**NO_VIEWS)
    except (OSError, RuntimeError):
        pass  # the gateway cannot be reached or refused it: there is nothing more the program can do


class RunEnded(Exception):
    """The run ended without a result (cancelled or failed)."""


def row(result, k):
    rows = result.get("rows") or []
    return np.array([np.nan if v is None else v for v in rows[k]], dtype=float) if k < len(rows) else None


def measure(gw, args):
    try:
        return measure_views_on(gw, args)
    finally:
        views_off(gw)


def measure_views_on(gw, args):
    state = gw.state()
    inp, out = state.get("input"), state.get("output")
    if inp is None or out is None:
        raise RuntimeError("the gateway needs an input and an output stream: open them from the pages' Settings")
    for name, ch, n in (("--output", args.output, out["channels"]), ("--response", args.response, inp["channels"]),
                        ("--reference", args.reference, inp["channels"])):
        if not (name == "--reference" and ch == 0) and not 1 <= ch <= n:
            raise RuntimeError(f"{name} {ch}: the stream has channels 1 to {n}")
    # the views this program asks for: "fra" brings the FRA's status and result; the others named off
    gw.message(type="views", fra=True, scope=False, spectrum=False, spectrogram=False, readout=False)
    start = dict(type="fra", action="start", method="stepped", low_hz=args.low, high_hz=args.high,
                 points=args.points, dbfs=args.dbfs, settle_ms=args.settle_ms, dwell_ms=args.dwell_ms,
                 output=args.output - 1, response=args.response - 1, reference=args.reference - 1)
    if args.outputs is not None:
        start["outputs"] = args.outputs
    print(f"measuring {args.points} points from {args.low:g} to {args.high:g} Hz at {args.dbfs:g} dBFS; "
          f"waiting up to {args.timeout:g} s")
    try:
        answer = gw.message(wait=args.timeout, **start)
    except KeyboardInterrupt:
        gw.message(type="fra", action="cancel")
        raise RunEnded("cancelled from the keyboard")
    replies = [m for m in answer["messages"] if m.get("type") == "fra_reply"]
    if not replies or not replies[0].get("ok"):
        why = replies[0].get("message") if replies else "; ".join(answer["replies"].values()) or "no reply"
        raise RuntimeError(f"the run was refused: {why}")
    reply = replies[0]
    if reply.get("warning"):
        print(f"warning: {reply['warning']}")
    if not answer["done"]:
        gw.message(type="fra", action="cancel")
        raise RuntimeError(f"run {reply['run']} had not ended after {answer['waited_s']:.0f} s: cancelled")
    _, status = gw.trace("fra_status")
    print(f"run {reply['run']}: {status.get('phase')} after {answer['waited_s']:.1f} s ({status.get('message')})")
    if status.get("run") != reply["run"] or status.get("phase") != "complete":
        raise RunEnded(f"the run ended {status.get('phase')}: {status.get('message')}")
    # the result: the final one of this run, not a partial result sent while it measured
    seq = 0
    for _ in range(10):
        got = gw.trace("fra_result", after=seq, wait=1.0)
        if got is not None:
            seq, result = got
            if result.get("run") == reply["run"] and not result.get("partial"):
                return state, result
    raise RuntimeError(f"no result of run {reply['run']}")


# ---- the plot (the project's plotting style) ----------------------------------------------------------------------------

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "warm_accent": "#9E403D", "text": "#272727", "axes": "#000000",
          "background": "#FFFFFF"}


def dwell_text(result):
    lo = result.get("dwell_ms", 0)
    hi = result.get("dwell_max_ms", lo)
    return f"Dwell: {lo:g} ms" if hi == lo else f"Dwell: {lo:g} to {hi:g} ms"


def plot(state, result, args):
    import matplotlib
    if args.no_show:
        matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import LogFormatterMathtext, LogFormatterSciNotation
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
    f, gain, phase = row(result, ROW_FREQ), row(result, ROW_GAIN), row(result, ROW_PHASE)
    snr = row(result, ROW_SNR)

    fig = plt.figure(figsize=(4.2 + 2.0, 2 * 2.6), constrained_layout=True)
    grid = fig.add_gridspec(2, 2, width_ratios=[4.2, 2.0])
    ax_g, ax_p = fig.add_subplot(grid[0, 0]), fig.add_subplot(grid[1, 0])
    notes = fig.add_subplot(grid[:, 1])
    notes.axis("off")
    # the points as measured, joined by lines; the phase as the engine gives it, wrapped to (-180, 180] degrees
    style = dict(color=COLORS["primary"], linewidth=1.5, marker="o", markersize=3)
    ax_g.plot(f, gain, label="Measured points", **style)
    ax_p.plot(f, phase, **style)
    for ax in (ax_g, ax_p):
        ax.set_xscale("log")
        ax.xaxis.set_major_formatter(LogFormatterMathtext())
        # within two decades some minor ticks labelled too (2 x 10^2, 5 x 10^2, ...), else a narrow band shows one label
        ax.xaxis.set_minor_formatter(LogFormatterSciNotation(labelOnlyBase=False, minor_thresholds=(2, 0.5)))
        ax.set_xlabel(r"Frequency, $f$ (Hz)")
    ax_g.set_ylabel(r"Gain, $|H|$ (dB)")
    ax_p.set_ylabel(r"Phase, $\arg H$ (°)")

    minus = lambda x: f"{x:g}".replace("-", "\u2212")  # a true minus, as on the axes
    reference = result.get("reference")
    ref = "the generator" if reference is None or reference < 0 else f"input {reference + 1}"
    lines = [f"Run {result.get('run')}, {len(f)} points",
             f"Level: {minus(result.get('level_dbfs', args.dbfs))} dBFS",
             f"Output {result.get('output', 0) + 1}, response input {result.get('response', 0) + 1}",
             f"Reference: {ref}",
             dwell_text(result),
             f"Input rate: {state['input']['rate'] / 1000:g} kHz"]
    if snr is not None and np.isfinite(snr).any():
        lo, hi = f"{np.nanmin(snr):.0f}", f"{np.nanmax(snr):.0f}"
        lines.append(f"SNR: {lo} dB" if lo == hi else f"SNR: {lo} to {hi} dB")
    if result.get("normalized"):
        lines.append("Gain relative to 1 kHz")
    legend = notes.legend(*ax_g.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                          borderaxespad=0.0, borderpad=0.0)
    notes.annotate("\n".join(lines), xy=(0.0, 0.0), xycoords=legend, xytext=(0, -10), textcoords="offset points",
                   ha="left", va="top", linespacing=1.5)
    if args.save:
        fig.savefig(args.save + ".png", dpi=600)
        fig.savefig(args.save + ".pdf")
        print(f"wrote {args.save}.png and {args.save}.pdf")
    if not args.no_show:
        plt.show()
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--url", default="http://127.0.0.1:8765", help="the gateway's address")
    ap.add_argument("--low", type=float, default=20.0, help="the lowest frequency, Hz")
    ap.add_argument("--high", type=float, default=20000.0, help="the highest frequency, Hz")
    ap.add_argument("--points", type=int, default=31, help="points, spaced logarithmically")
    ap.add_argument("--dbfs", type=float, default=-30.0, help="the excitation's peak level, dB re full scale")
    ap.add_argument("--output", type=int, default=1, help="the output measured against, from 1")
    ap.add_argument("--response", type=int, default=1, help="the input that receives the response, from 1")
    ap.add_argument("--reference", type=int, default=0, help="the reference input from 1; 0 the generator")
    ap.add_argument("--outputs", type=int, default=None, help="the mask of outputs the excitation plays on")
    ap.add_argument("--settle-ms", type=float, default=50.0, help="the settling time at each point, ms")
    ap.add_argument("--dwell-ms", type=float, default=100.0, help="the least measuring time at each point, ms")
    ap.add_argument("--timeout", type=float, default=600.0, help="the longest wait for the run, s")
    ap.add_argument("--save", default="", help="write STEM.png and STEM.pdf")
    ap.add_argument("--no-show", action="store_true", help="draw no window")
    args = ap.parse_args()
    gw = Gateway(args.url)
    try:
        state, result = measure(gw, args)
    except RunEnded as e:
        print(f"rest_fra_example: {e}", file=sys.stderr)
        sys.exit(2)
    except (OSError, RuntimeError) as e:
        print(f"rest_fra_example: {e}", file=sys.stderr)
        sys.exit(1)
    f, gain, phase, snr = (row(result, k) for k in (ROW_FREQ, ROW_GAIN, ROW_PHASE, ROW_SNR))
    print(f"{'f (Hz)':>10} {'gain (dB)':>10} {'phase (deg)':>12} {'SNR (dB)':>9}")
    for i in range(len(f)):
        print(f"{f[i]:10.2f} {gain[i]:10.2f} {phase[i]:12.1f} {snr[i] if snr is not None else np.nan:9.1f}")
    plot(state, result, args)


if __name__ == "__main__":
    main()
