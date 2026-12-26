"""Takes the scope's persistence picture from the sound-card instrument over its REST routes (notes/framework/
interfaces.md, Sections 24.5 and 39; framework_plan.md, Section 50.13) and draws it with axes: it plays a tone, reads
the scope's traces of half a second to choose the level range, switches the persistence on at a size of its own, lets
the engine count traces for a few seconds, takes the newest picture of its settings, decodes it and plots it.

    python rest_persist_example.py [--url http://127.0.0.1:8765] [--freq 1000] [--dbfs -30] [--no-tone]
                                   [--length 32] [--count record] [--seconds 2] [--width 800] [--height 400]
                                   [--range FS] [--read-only] [--save STEM] [--no-show]

The gateway must be running (start.ps1 or start.sh) with an input stream open, and the scope running (Run on the main
page). The tone is tone 1 of the tone generator, at --freq and at --dbfs (peak, dB re full scale), on the outputs the
gateway holds, until the example ends; --no-tone plays none and pictures whatever comes in. The scope's span, trigger
and mode stay as they are set (on the main page, or by a "scope" message): the picture is of the traces they give.

The persistence (interfaces.md, Section 24): the engine draws every trace into a picture of --width by --height pixels
per input channel (16 to 1600 by 16 to 800), counting the hits of each pixel once per trace (--count record) or for
every sample (--count sample), and sends each pixel as a byte b = 255 sqrt(h / h_max), h_max being the brightest
pixel's hits. --length is the traces the picture holds (a number), a time ("2s"), or "inf" for every trace since the
picture was started. --range is the level range in full scale, the same for every channel, from -FS to +FS; left out,
it is 1.25 times the largest sample of the scope's traces of half a second, rounded up to 1, 2 or 5 times a power of
ten. The picture is drawn as the main page draws it in its channel colours: each channel's colour over a white
background with the opacity b / 255, channel after channel. Each pixel's time and level, and where the level range
comes from (not the picture: the state's persist record, or the program's own message): interfaces.md, Section 24.7.

The persistence's settings are the instrument's, not the program's: while they are in force, a main page that is open
draws no persistence until it sends its own again (on a change of its plot's size or range, or Clear persistence).
At its end, also after an error, the example switches the tone and the persistence off and asks for no views, since
the views of a program's page last after the program has ended (interfaces.md, Section 39.1) and the engine would go
on counting traces. --save writes STEM.png (600 dpi) and STEM.pdf; --no-show draws no window.

--read-only reads the persistence that a page (or another program) has set, and changes nothing: it plays no tone and
sends no persistence settings, takes the settings in force with their level ranges from the state's persist record
(GET /api/v1/state?field=persist; interfaces.md, Section 24.5), and reads only the pictures that carry that record's
seq; a picture with another seq means new settings, and the record is read again. Each channel is drawn over its own
range, which differs between channels when the main page shows them in units of their own. At its end it asks for no
views and leaves the persistence as it found it. --freq, --dbfs, --length, --count, --width, --height and --range do
not apply to it.

It needs Python 3.9 or later with NumPy and Matplotlib; the HTTP requests and the inflating use the standard library
alone. The three routes it uses:

    POST /api/v1/message?wait=S   one page message (interfaces.md, Section 8), handled as the program's page
    GET  /api/v1/state?field=P    the state message, or one field of it
    GET  /api/v1/traces/{name}?after=N&wait=S   the newest message kept under a name, after sequence number N

The X-Y window's picture (kind 9, interfaces.md, Section 33.5, under the name xy_persist) has the same layout, and
decode_picture reads it as well."""
import argparse
import json
import math
import random
import struct
import sys
import time
import urllib.error
import urllib.request
import zlib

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


# ---- the binary frames (interfaces.md, Sections 8 and 24.5) ------------------------------------------------------------

HEADER = struct.Struct("<IIIIdd")  # kind, channels, points, flags, x0, dx: 32 bytes, little-endian
KIND_SCOPE, KIND_PERSIST, KIND_XY_PERSIST = 1, 7, 9
ZERO_RUNS = 1 << 16    # the picture's bytes are zero-run coded
FADE_ROWS = 1 << 17    # 24 bytes of fields follow: the fade, its rate, the first and the end row touched
DEFLATED = 1 << 18     # the bytes after the fields are deflated in the zlib format (RFC 1950)
FRAMES_HELD = 1 << 19  # 8 bytes follow: what the picture holds (traces, or the X-Y picture's frames)


def decode_scope(frame):
    """A scope trace (kind 1): the values as channels x points, the frames beyond the span's ends (flag bit 20, their
    count in bits 24 to 31) dropped."""
    kind, channels, points, flags, x0, dx = HEADER.unpack_from(frame, 0)
    values = np.frombuffer(frame, dtype="<f4", count=channels * points, offset=HEADER.size).reshape(channels, points)
    if kind == KIND_SCOPE and flags & (1 << 20):
        m = (flags >> 24) & 0xFF
        values = values[:, m:points - m]
    return values


def leb128(src, i):
    """An unsigned LEB128 number at src[i]: 7 bits a byte, the least significant first, the high bit set on every byte
    but the last. Returns the number and the index after it."""
    value = shift = 0
    while True:
        if i >= len(src):
            raise ValueError("persistence picture: the zero-run coding is cut short")
        byte = src[i]
        i += 1
        value |= (byte & 0x7F) << shift
        shift += 7
        if not byte & 0x80:
            return value, i


def zero_runs_decode(src, n):
    """The n bytes of a zero-run coded picture (gateway/src/zero_runs.h): tokens of the number of zero bytes and the
    number of literal bytes that follow, then the literal bytes (which may hold zeros), until the bytes are filled."""
    out = bytearray(n)  # zeros: a run of zeros only moves the place
    i = o = 0
    while i < len(src):
        zeros, i = leb128(src, i)
        literal, i = leb128(src, i)
        o += zeros
        if o + literal > n or i + literal > len(src):
            raise ValueError("persistence picture: the zero-run coding runs past the picture")
        out[o:o + literal] = src[i:i + literal]
        o += literal
        i += literal
    return bytes(out)


def decode_picture(frame):
    """A persistence picture (kind 7) or an X-Y picture (kind 9) as the remote page keeps it (interfaces.md,
    Section 24.5): after the 32-byte header, the width, the height, the generation and the flags of the settings as
    32-bit unsigned integers, the traces counted and the page's number (seq) as 64-bit floats; then, with flag bit 17,
    the fade F, its rate lambda per second and the rows touched, and with bit 19 what the picture holds; then the
    bytes, deflated with bit 18 and zero-run coded with bit 16. The bytes are those of fade 1: the picture as published
    shows byte b as round(b sqrt(F)). Returns the fields and the pictures as channels x height x width bytes, row 0
    at the top of the level range."""
    kind, channels, points, flags, x0, dx = HEADER.unpack_from(frame, 0)
    if kind not in (KIND_PERSIST, KIND_XY_PERSIST):
        raise ValueError(f"not a picture: kind {kind}")
    width, height, generation, settings = struct.unpack_from("<IIII", frame, 32)
    counted, seq = struct.unpack_from("<dd", frame, 48)
    at = 64
    fade, rate, first_row, end_row = 1.0, 0.0, 0, height
    if flags & FADE_ROWS:
        fade, rate = struct.unpack_from("<dd", frame, 64)
        first_row, end_row = struct.unpack_from("<II", frame, 80)
        at = 88
    held = None
    if flags & FRAMES_HELD:
        (held,) = struct.unpack_from("<d", frame, at)
        at += 8
    body = bytes(frame[at:])
    if flags & DEFLATED:
        body = zlib.decompress(body)
    n = channels * width * height
    pixels = zero_runs_decode(body, n) if flags & ZERO_RUNS else body[:n]
    if len(pixels) != n:
        raise ValueError(f"persistence picture: {len(pixels)} bytes for {n}")
    return {"kind": kind, "channels": channels, "flags": flags, "x0": x0, "dx": dx, "width": width,
            "height": height, "generation": generation, "settings": settings, "counted": counted, "seq": seq,
            "fade": fade, "rate": rate, "rows": (first_row, end_row), "held": held,
            "pictures": np.frombuffer(pixels, dtype=np.uint8).reshape(channels, height, width)}


# ---- the run -----------------------------------------------------------------------------------------------------------

# A views message that asks for nothing: the four views a page has by default named off, and the others, left out, off
# (interfaces.md, Section 8, the views row). The views of a program's page last until it changes them, after the program
# has ended (interfaces.md, Section 39.1), so the example sends this at its end, also after an error.
NO_VIEWS = dict(type="views", scope=False, spectrum=False, spectrogram=False, readout=False)

# The level range is 1.25 times the largest sample of the scope's traces in this time from the first trace after the
# tone was set: one trace alone can miss the swing of a signal that wanders (hum and noise without a tone).
RANGE_S = 0.5


def quietly(gw, **fields):
    """A message at the end, also after an error: a gateway that cannot be reached or refuses it leaves nothing more
    for the program to do."""
    try:
        gw.message(**fields)
    except (OSError, RuntimeError):
        pass


def refused(answer):
    """The replies of the answer that say the gateway or the engine refused (interfaces.md, Section 8.3), or that the
    gateway has no engine to ask ("persistence needs the engine")."""
    return [text for text in answer["replies"].values()
            if "refused" in text.lower() or "needs the engine" in text.lower()]


def nice_ceil(x):
    """The smallest of 1, 2 and 5 times a power of ten that is at least x > 0."""
    p = 10.0 ** math.floor(math.log10(x))
    for m in (1, 2, 5, 10):
        if m * p >= x * (1 - 1e-12):
            return m * p
    return 10 * p


def length_fields(text):
    """--length as the persist message has it: a number of traces, a time in seconds ("2s"), or "inf"."""
    t = text.strip().lower()
    if t in ("inf", "infinite"):
        return {"length_by": "infinite"}
    if t.endswith("s"):
        return {"length_by": "seconds", "length": float(t[:-1])}
    return {"length_by": "records", "length": float(t)}


def measure(gw, args):
    """(picture, ranges, settings, scope): the decoded picture, each channel's level range (lo, hi) in FS, the
    persistence's settings it was made with (count, length_by, length) and the scope's settings."""
    try:
        return read_views_on(gw, args) if args.read_only else measure_views_on(gw, args)
    finally:
        # the persistence off (unless it is a page's, read only), then the views: the engine stops counting, the
        # gateway stops sending
        if not args.read_only:
            quietly(gw, type="persist", on=False)
        quietly(gw, **NO_VIEWS)


def read_views_on(gw, args):
    """--read-only: the persistence as a page set it, with the level ranges from the state's persist record, read
    against the pictures' seq (interfaces.md, Sections 24.5 and 24.7)."""
    state = gw.state()
    if state.get("input") is None:
        raise RuntimeError("the gateway has no input stream open: open one from the pages' Settings")
    scope = state.get("scope", {})
    gw.message(type="views", persist=True, scope=False, spectrum=False, spectrogram=False, readout=False)
    record = gw.state("persist")
    if not record.get("on"):
        raise RuntimeError("the persistence is off: switch it on on the main page (Persistence, beside the scope), "
                           "or run without --read-only")
    if not record.get("ranges"):
        raise RuntimeError("the gateway reports no level ranges for the persistence (persist.ranges): a gateway "
                           "from before they were reported, or settings sent without ranges")
    newest = None
    after = 0
    deadline = time.monotonic() + args.seconds
    while True:
        left = deadline - time.monotonic()
        got = gw.trace("persist", after=after, wait=max(0.0, min(1.0, left)))
        if got is not None:
            after, _, frame = got
            seq = struct.unpack_from("<d", frame, 56)[0] if len(frame) >= 64 else None
            if seq is not None and seq != record.get("seq"):
                record = gw.state("persist")  # new settings since the record was read: read it again
            if seq is not None and seq == record.get("seq") and record.get("on"):
                newest = frame
        if left <= 0:
            break
    picture = decode_picture(newest) if newest is not None else None
    if picture is None:
        raise RuntimeError(f"no persistence picture of the settings in force within {args.seconds:g} s: is the scope "
                           "running (Run on the main page)?")
    ranges = [(float(lo), float(hi)) for lo, hi in record["ranges"][:picture["channels"]]]
    if len(ranges) < picture["channels"]:
        print(f"rest_persist_example: the record gives ranges for {len(ranges)} of the picture's "
              f"{picture['channels']} channels; the others are left out", file=sys.stderr)
    settings = {"count": record.get("count", "record"), "length_by": record.get("length_by", "records"),
                "length": float(record.get("length", 0.0))}
    return picture, ranges, settings, scope


def measure_views_on(gw, args):
    state = gw.state()
    if state.get("input") is None:
        raise RuntimeError("the gateway has no input stream open: open one from the pages' Settings")
    channels = min(8, int(state["input"]["channels"]))
    scope = state.get("scope", {})
    # the views this program asks for; every view a page has by default is named, so that none stays on by default
    answer = gw.message(type="views", scope=True, persist=True, spectrum=False, spectrogram=False, readout=False)
    if not args.no_tone:
        answer = gw.message(type="tone", freq_hz=args.freq, dbfs=args.dbfs, on=True)
        if refused(answer):
            raise RuntimeError("the tone was refused: " + "; ".join(refused(answer)))
    try:
        # the level range: given, or from the scope's traces of the first RANGE_S seconds after the tone was set
        if args.range:
            full = args.range
        else:
            after, peak, traces = answer["sequences"].get("scope", 0), 0.0, 0
            first_by, until = time.monotonic() + 10, None
            while True:
                now = time.monotonic()
                if until is not None and now >= until:
                    break
                got = gw.trace("scope", after=after, wait=max(0.0, (until or first_by) - now))
                if got is None:
                    if until is None:
                        raise RuntimeError("no scope trace within 10 s: is the scope running (Run on the main page)?")
                    break
                after = got[0]
                peak = max(peak, float(np.max(np.abs(decode_scope(got[2])[:channels]))))
                traces += 1
                if until is None:
                    until = time.monotonic() + RANGE_S
            if not peak > 0:
                raise RuntimeError(f"the input is silent: every sample of {traces} scope traces is 0; give --range")
            full = nice_ceil(1.25 * peak)
        # the persistence's settings, numbered by a seq of the program's own, which no page's count reaches
        seq = float(random.randrange(1 << 30, 1 << 31))
        answer = gw.message(type="persist", on=True, count=args.count, width=args.width, height=args.height,
                            ranges=[[-full, full]] * channels, seq=seq, **length_fields(args.length))
        if refused(answer):
            raise RuntimeError("the persistence was refused: " + "; ".join(refused(answer)))
        # the traces counted for --seconds; the newest picture of these settings at the end, decoded once
        after = answer["sequences"].get("persist", 0)
        newest = None
        deadline = time.monotonic() + args.seconds
        while True:
            left = deadline - time.monotonic()
            got = gw.trace("persist", after=after, wait=max(0.0, min(1.0, left)))
            if got is not None:
                after, _, frame = got
                # the settings' number at byte 56: a picture of other settings carries another
                if len(frame) >= 64 and struct.unpack_from("<d", frame, 56)[0] == seq:
                    newest = frame
            if left <= 0:
                break
        picture = decode_picture(newest) if newest is not None else None
        if picture is None or picture["counted"] == 0:
            raise RuntimeError(f"no persistence picture with traces within {args.seconds:g} s: is the scope running "
                               "and triggered (Run on the main page)?")
    finally:
        if not args.no_tone:
            quietly(gw, type="tone", on=False)
    settings = dict(count=args.count, **length_fields(args.length))
    return picture, [(-full, full)] * picture["channels"], settings, scope


# ---- the plot (the project's plotting style) ----------------------------------------------------------------------------

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "warm_accent": "#9E403D", "cool_accent": "#477A57", "purple_accent": "#6B5B95",
          "teal_accent": "#3F7F82", "brown_accent": "#7D5C46", "grey_accent": "#6F6F6F", "text": "#272727",
          "axes": "#000000", "background": "#FFFFFF"}
CHANNEL_COLORS = [COLORS[k] for k in ("primary", "warm_accent", "cool_accent", "purple_accent", "teal_accent",
                                      "brown_accent", "grey_accent")]


def rgb(hex_colour):
    return np.array([int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5)])


def layer(picture, ch):
    """Channel ch as the main page draws it in channel colours: the channel's colour with the opacity v / 255,
    v = round(b sqrt(F)) the byte at the picture's fade F, as an RGBA image. Drawn over the white axes channel after
    channel, the layers are composited source-over as the page composites its channels."""
    g = math.sqrt(min(1.0, max(0.0, picture["fade"])))
    v = np.round(picture["pictures"][ch].astype(float) * g)
    image = np.empty((picture["height"], picture["width"], 4))
    image[:, :, :3] = rgb(CHANNEL_COLORS[ch % len(CHANNEL_COLORS)])
    image[:, :, 3] = v / 255.0
    return image


def ranges_text(ranges):
    """The level ranges for the printed line: +-X FS when every channel has the same symmetric range."""
    if len(set(ranges)) == 1 and ranges[0][0] == -ranges[0][1]:
        return f"+-{ranges[0][1]:g} FS"
    return ", ".join(f"input {ch + 1} {lo:g} to {hi:g} FS" for ch, (lo, hi) in enumerate(ranges))


def plot(picture, ranges, settings, scope, args, save, show):
    import matplotlib
    if not show:
        matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch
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

    fig = plt.figure(figsize=(4.2 + 2.0, 3.24), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[4.2, 2.0])
    notes.axis("off")

    # the picture's columns span the traces' time from x0 = -p / fs, dx = S / (W fs) seconds each, the trigger at
    # t = 0; channel c's rows its level range lo to hi, sent by this program or read from the state's persist record
    # (the picture does not carry it), H rows of (hi - lo) / H FS, row 0 at the top (interfaces.md, Section 24.7)
    t0 = picture["x0"] * 1e3
    t1 = (picture["x0"] + picture["width"] * picture["dx"]) * 1e3
    for ch, (lo, hi) in enumerate(ranges):
        ax.imshow(layer(picture, ch), extent=(t0, t1, lo, hi), origin="upper", aspect="auto",
                  interpolation="nearest")
    ax.set_xlim(t0, t1)
    ax.set_ylim(min(lo for lo, _ in ranges), max(hi for _, hi in ranges))
    ax.set_xlabel(r"Time from the trigger, $t$ (ms)")
    ax.set_ylabel(r"Sample, $x$ (FS)")

    minus = lambda x: f"{x:g}".replace("-", "\u2212")  # a true minus, as on the axes
    held = picture["held"] if picture["held"] is not None else picture["counted"]
    by = settings
    length = ("every trace" if by["length_by"] == "infinite" else
              f"{by['length']:g} s" if by["length_by"] == "seconds" else f"{by['length']:g} traces")
    lines = [f"Persistence of {held:g} traces",
             f"Length: {length}",
             "Counts: " + ("once per trace" if by["count"] == "record" else "every sample"),
             rf"Picture: {picture['width']} $\times$ {picture['height']} pixels",
             r"Opacity: $\sqrt{h/h_\mathrm{max}}$ of the hits $h$"]
    if scope:
        lines.append(f"Scope: {float(scope.get('span', 0)) * 1e3:g} ms, mode {scope.get('mode', '?')}")
    if args.read_only:
        lines.append("Settings: a page's, read only")
    else:
        lines.append("Tone: none" if args.no_tone else rf"Tone: {args.freq:g} Hz at {minus(args.dbfs)} dBFS")
    handles = [Patch(color=CHANNEL_COLORS[ch % len(CHANNEL_COLORS)], label=f"Input {ch + 1}")
               for ch in range(len(ranges))]
    legend = notes.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0,
                          borderpad=0.0)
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
    ap.add_argument("--no-tone", action="store_true", help="play no tone: picture what comes in")
    ap.add_argument("--length", default="32", help='the traces the picture holds: a number, a time ("2s") or "inf"')
    ap.add_argument("--count", choices=("record", "sample"), default="record",
                    help="count a pixel once per trace, or for every sample")
    ap.add_argument("--seconds", type=float, default=2.0, help="how long the engine counts traces, s")
    ap.add_argument("--width", type=int, default=800, help="the picture's columns, 16 to 1600")
    ap.add_argument("--height", type=int, default=400, help="the picture's rows, 16 to 800")
    ap.add_argument("--range", type=float, default=0.0, help="the level range, -FS to +FS (default: from a trace)")
    ap.add_argument("--read-only", action="store_true",
                    help="read the persistence a page has set, with its ranges from the state; change nothing")
    ap.add_argument("--save", default="", help="write STEM.png and STEM.pdf")
    ap.add_argument("--no-show", action="store_true", help="draw no window")
    args = ap.parse_args()
    try:
        length_fields(args.length)
    except ValueError:
        ap.error(f'--length {args.length}: a number of traces, a time such as "2s", or "inf"')
    gw = Gateway(args.url)
    try:
        picture, ranges, settings, scope = measure(gw, args)
    except (OSError, RuntimeError, ValueError, zlib.error) as e:
        print(f"rest_persist_example: {e}", file=sys.stderr)
        sys.exit(1)
    lit = np.count_nonzero(picture["pictures"].max(axis=0)) / (picture["width"] * picture["height"])
    held = picture["held"] if picture["held"] is not None else picture["counted"]
    print(f"persistence of {held:g} traces ({picture['counted']:g} counted), {picture['width']} x "
          f"{picture['height']} pixels over {ranges_text(ranges)}, {100 * lit:.1f} % of the pixels lit")
    plot(picture, ranges, settings, scope, args, args.save, not args.no_show)


if __name__ == "__main__":
    main()
