"""Measures a frequency response from a program over the sound-card instrument's REST routes (notes/framework/
interfaces.md, Sections 13 and 39): it starts a stepped-sine FRA run with one request that waits until the run has
ended, reads the run's reply, its end state and its result, prints the points, draws the gain and the phase, and with
--save writes every row of the result to a CSV file.

    python rest_fra_example.py [--url http://127.0.0.1:8765] [--low 20] [--high 20000] [--points 31] [--dbfs -30]
                               [--response 1] [--reference 0] [--outputs MASK] [--settle-ms 50] [--dwell-ms 100]
                               [--timeout 600] [--save STEM] [--no-show]

The gateway must be running (start.ps1 or start.sh) with an input and an output stream open. Channels are numbered from
1, as on the pages. --response is the input that receives the response. --reference 0 measures against the
generator, --reference N against input N (H1 = response / reference). Each run
first plays a short pilot and finds it on the reference input (on the response input with the generator), to know
where the excitation begins, unless, for a run against the generator, a delay that the FRA page's Align delay kept
serves (interfaces.md, Section 13.5); a path through the air may be too weak for the pilot, and the run then ends
"failed", while a cable from the output to the input is not. --outputs is the mask of the outputs the excitation
plays on (bit 0 = output 1), which the FRA page's output boxes then show; left out, it stays as the gateway holds it,
the FRA page's boxes. The run is measured against the lowest output of that mask, which the example names when it
starts (the gateway takes a start's `output` as that output, whatever is sent). With none ticked there the example
refuses to start, since the gateway would then run the FRA's external mode, averaging the inputs with nothing played
until stopped (interfaces.md, Section 13.14). The level
--dbfs is the excitation's peak in dB re full scale.

The run is one request: POST /api/v1/message?wait=S with {"type": "fra", "action": "start", ...} answers once the run
has ended (complete, cancelled or failed) or after S seconds (--timeout), with the FRA's reply among the answer's
messages. Ctrl-C cancels the run. The status and the result come from GET /api/v1/traces/fra_status and
/api/v1/traces/fra_result, which the program's page receives because it shows the view "fra" (an FRA start is taken
only from a page that shows it, interfaces.md, Section 8); at its end the example asks for no views again, also after
an error, since the views of a program's page last after the program has ended (interfaces.md, Section 39.1). Exit
code 0 for a complete run, 2 for a run that ended without a result, 1 for an error. rest_fra_progress_example.py,
beside this file, measures the same way but shows each point while the run measures.

--save STEM writes STEM.png and STEM.pdf, the plot, and STEM.csv, every row of the result (interfaces.md, Section 13)
as a column, named as the FRA page's Export CSV names them, one line per point, empty where the engine has no value.

It needs Python 3.9 or later with NumPy and Matplotlib; the HTTP requests use the standard library alone."""
import argparse
import csv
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


def prepare(gw, args):
    """Checks that the streams and the channels asked for are there and asks for the view "fra"; returns the state and
    the answer to the views message, whose `sequences` give the newest sequence number of each name the program's page
    keeps."""
    state = gw.state()
    inp, out = state.get("input"), state.get("output")
    if inp is None or out is None:
        raise RuntimeError("the gateway needs an input and an output stream: open them from the pages' Settings")
    for name, ch, n in (("--response", args.response, inp["channels"]),
                        ("--reference", args.reference, inp["channels"])):
        if not (name == "--reference" and ch == 0) and not 1 <= ch <= n:
            raise RuntimeError(f"{name} {ch}: the stream has channels 1 to {n}")
    # The outputs the excitation plays on: --outputs, or else (also for --outputs 0) the mask the pages share, the FRA
    # page's output boxes, state field fra_out.outputs (interfaces.md, Section 8.5). With that mask 0 the gateway runs a
    # stepped sine free, averaging the two inputs with nothing played (the external mode, Section 13.14), which has no
    # end: the example refuses to start it, and asks for an output instead.
    shared = (state.get("fra_out") or {}).get("outputs")
    if not args.outputs and shared == 0:
        raise RuntimeError("no output is ticked on the FRA page, so the run would play nothing and average the inputs "
                           "until stopped (the FRA's external mode): tick an output there, or give --outputs")
    if args.outputs and (args.outputs < 0 or args.outputs >> out["channels"]):
        raise RuntimeError(f"--outputs {args.outputs}: the stream has outputs 1 to {out['channels']} "
                           f"(bits 0 to {out['channels'] - 1})")
    # The run is measured against the lowest output of the mask in force (gateway/src/fra.cpp, the start): the start's
    # `output` names it, and the gateway requires that field but takes the mask's lowest output whatever it says.
    mask = args.outputs or shared or 0
    args.measured_output = (mask & -mask).bit_length() - 1 if mask else None  # from 0; None: the gateway holds it
    # the views this program asks for: "fra" brings the FRA's status and result; the others named off
    answer = gw.message(type="views", fra=True, scope=False, spectrum=False, spectrogram=False, readout=False)
    return state, answer


def start_message(args):
    """The FRA start: a stepped sine over the band, channels from 0 as the messages number them."""
    start = dict(type="fra", action="start", method="stepped", low_hz=args.low, high_hz=args.high,
                 points=args.points, dbfs=args.dbfs, settle_ms=args.settle_ms, dwell_ms=args.dwell_ms,
                 output=args.measured_output or 0, response=args.response - 1, reference=args.reference - 1)
    if args.outputs is not None:
        start["outputs"] = args.outputs
    return start


def on_output(args):
    """The words that name the output the run is measured against."""
    if args.measured_output is None:
        return "on the outputs ticked on the FRA page"
    return f"against output {args.measured_output + 1}"


def fra_reply(answer):
    """The FRA's reply to a start among the answer's messages; a refusal raises with its reason."""
    replies = [m for m in answer["messages"] if m.get("type") == "fra_reply"]
    if not replies or not replies[0].get("ok"):
        why = replies[0].get("message") if replies else "; ".join(answer["replies"].values()) or "no reply"
        raise RuntimeError(f"the run was refused: {why}")
    if replies[0].get("warning"):
        print(f"warning: {replies[0]['warning']}")
    return replies[0]


def not_external(result):
    """A result of the external mode (interfaces.md, Section 13.14: an `external` object, `output` -1, no level), which
    a run of this example becomes only if the FRA page's outputs were all unticked between the check and the start,
    ends the example: it is an average of the inputs, not a stepped sine's points."""
    if result.get("external") is not None:
        raise RunEnded(f"run {result.get('run')} ran in the FRA's external mode, with no output ticked: its average "
                       "of the inputs is not reported here")
    return result


def measure(gw, args):
    try:
        return measure_views_on(gw, args)
    finally:
        views_off(gw)


def measure_views_on(gw, args):
    state, _ = prepare(gw, args)
    print(f"measuring {args.points} points from {args.low:g} to {args.high:g} Hz at {args.dbfs:g} dBFS "
          f"{on_output(args)}; waiting up to {args.timeout:g} s")
    try:
        answer = gw.message(wait=args.timeout, **start_message(args))
    except KeyboardInterrupt:
        gw.message(type="fra", action="cancel")
        raise RunEnded("cancelled from the keyboard")
    reply = fra_reply(answer)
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
                return state, not_external(result)
    raise RuntimeError(f"no result of run {reply['run']}")


# ---- every row to a CSV file ------------------------------------------------------------------------------------------

# The result's columns, named as the FRA page's Export CSV and the gateway's export of the trace name them (fra_columns in
# gateway/src/files.cpp; interfaces.md, Section 13): H1 and H2 with the coherence where a reference input is named, the
# gain relative to 1 kHz when the result is normalized, the plain gain otherwise; the distortion, the SNR, the drive
# and the automatic level's mark; and since results layout version 17 H_r's gain and phase, "unused" without a
# reference input. A row beyond these, from a newer layout, is named row_<k>.
def columns(result):
    reference = result.get("reference")
    dual = isinstance(reference, (int, float)) and reference >= 0
    if dual:
        head = ["frequency_hz", "h1_db", "h1_phase_deg", "h2_db", "h2_phase_deg", "coherence"]
    elif result.get("normalized"):
        head = ["frequency_hz", "relative_gain_db", "phase_deg", "unused_db", "unused_deg", "unused"]
    else:
        head = ["frequency_hz", "gain_db", "phase_deg", "unused_db", "unused_deg", "unused"]
    head += ["thd_dbc", "hd2_dbc", "hd3_dbc", "hd4_dbc", "snr_db", "drive_dbfs", "auto_level_mark"]
    head += ["hr_db", "hr_phase_deg"] if dual else ["unused_hr_db", "unused_hr_phase_deg"]
    n = len(result.get("rows") or [])
    return head[:n] + [f"row_{k}" for k in range(len(head), n)]


def save_csv(result, path):
    """Every row of the result as a column, one line per point, a value as the gateway sent it, empty for null."""
    rows = result.get("rows") or []
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(columns(result))
        for i in range(len(rows[0]) if rows else 0):
            w.writerow(["" if r[i] is None else repr(r[i]) for r in rows])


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
    level = result.get("level_dbfs")
    lines = [f"Run {result.get('run')}, {len(f)} points",
             f"Level: {minus(level if level is not None else args.dbfs)} dBFS",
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


# ---- the program ---------------------------------------------------------------------------------------------------------


def arguments(description):
    ap = argparse.ArgumentParser(description=description)
    ap.add_argument("--url", default="http://127.0.0.1:8765", help="the gateway's address")
    ap.add_argument("--low", type=float, default=20.0, help="the lowest frequency, Hz")
    ap.add_argument("--high", type=float, default=20000.0, help="the highest frequency, Hz")
    ap.add_argument("--points", type=int, default=31, help="points, spaced logarithmically")
    ap.add_argument("--dbfs", type=float, default=-30.0, help="the excitation's peak level, dB re full scale")
    ap.add_argument("--response", type=int, default=1, help="the input that receives the response, from 1")
    ap.add_argument("--reference", type=int, default=0, help="the reference input from 1; 0 the generator")
    ap.add_argument("--outputs", type=int, default=None, help="the mask of outputs the excitation plays on")
    ap.add_argument("--settle-ms", type=float, default=50.0, help="the settling time at each point, ms")
    ap.add_argument("--dwell-ms", type=float, default=100.0, help="the least measuring time at each point, ms")
    ap.add_argument("--timeout", type=float, default=600.0, help="the longest wait for the run, s")
    ap.add_argument("--save", default="", help="write STEM.png, STEM.pdf and STEM.csv")
    ap.add_argument("--no-show", action="store_true", help="draw no window")
    return ap.parse_args()


def report(state, result, args):
    """The points printed, every row to STEM.csv with --save, and the plot."""
    f, gain, phase, snr = (row(result, k) for k in (ROW_FREQ, ROW_GAIN, ROW_PHASE, ROW_SNR))
    print(f"{'f (Hz)':>10} {'gain (dB)':>10} {'phase (deg)':>12} {'SNR (dB)':>9}")
    for i in range(len(f)):
        print(f"{f[i]:10.2f} {gain[i]:10.2f} {phase[i]:12.1f} {snr[i] if snr is not None else np.nan:9.1f}")
    if args.save:
        save_csv(result, args.save + ".csv")
        print(f"wrote {args.save}.csv, {len(result.get('rows') or [])} columns")
    plot(state, result, args)


def run(measure_fn, name, description):
    """Runs a measurement and reports it, with the exit codes of the docstring."""
    args = arguments(description)
    gw = Gateway(args.url)
    try:
        state, result = measure_fn(gw, args)
    except RunEnded as e:
        print(f"{name}: {e}", file=sys.stderr)
        sys.exit(2)
    except (OSError, RuntimeError) as e:
        print(f"{name}: {e}", file=sys.stderr)
        sys.exit(1)
    report(state, result, args)


if __name__ == "__main__":
    run(measure, "rest_fra_example", __doc__.split("\n\n")[0])
