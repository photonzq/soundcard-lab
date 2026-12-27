"""Figures 481 to 486 of framework_plan.md, Section 163: a Bluetooth audio device under Windows.

  framework_bt_bands         Figure 481: the highest frequency each documented Bluetooth format can carry, half its
                             sampling rate, from Microsoft's pages [W26, W27] (Table 385); A2DP's rates are not on
                             Microsoft's page and are left out.
  framework_bt_a2dp          Figure 482: the engine's output to a Bluetooth device by A2DP and back through a wired
                             interface (limited).
  framework_bt_hfp           Figure 483: opening the device's microphone switches the whole device to HFP (bad for
                             measuring the output).
  framework_bt_le_audio      Figure 484: the same over LE Audio (limited).
  framework_bt_measurements  Figure 485: what each of the program's measurements gives through a Bluetooth output and
                             a Bluetooth microphone (Table 386).
  framework_bt_mark          Figure 486: the design of case 2, a mark for Bluetooth endpoints (open).

The diagrams use ../flow_style.py, whose layout check must pass before a file is written; the two data figures use the
plotting guide's style (Arial 8 pt, the palette, legends and notes outside the box, 600 dpi PNG and PDF with editable
text). No image carries a section, equation or figure number. The PNGs go to ../../figures/, the PDFs to
../../research_records/bluetooth/local/, which .gitignore keeps out of the repository; --preview DIR writes
quarter-size copies of the PNGs for viewing.

    python fig_bluetooth.py [--preview DIR]"""
import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

plt = flow_style.plt
FW = HERE.parents[1]
FIG = FW / "figures"
LOCAL = FW / "research_records" / "bluetooth" / "local"
FONT_SIZE = 8.0

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "prog": ("Measurement program", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "api": ("Windows audio engine and endpoints", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "kernel": ("Windows Bluetooth audio driver", COLORS["grey_accent"], _tint(COLORS["grey_accent"], 0.86), "-"),
    "radio": ("Bluetooth radio link", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "hw": ("Device on its own clock", COLORS["neutral"], "#FFFFFF", "-"),
    "limit": ("The step that limits the route", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
    "new": ("New code in the engine or the pages", COLORS["brown_accent"], _tint(COLORS["brown_accent"], 0.86), "--"),
    "ui": ("Pages in a browser", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
})
flow_style.LINES["data"] = ("Samples",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Settings, choices or status",) + flow_style.LINES["control"][1:]

ROW = dict(cell_w=1.12, cell_h=0.92, gap_x=0.30, gap_y=0.46, legend_ncol=2, top_extra=0.06)


def grid(entries, **kw):
    """The grid with room for a legend of two columns holding `entries` roles and line kinds."""
    return dict(ROW, legend_rows=(entries + 1) // 2, **kw)


def a2dp():
    d = Diagram(cols=5, rows=2, verdict="Limited: plays in shared mode; the loop gains a delay outside the reported "
                "latency, a second clock and a lossy codec", verdict_kind="limited", **grid(7))
    d.block("prog", 0, 0, "Engine", ["shared mode,", "a tone or", "a sweep"], role="prog")
    d.block("win", 1, 0, "Windows audio", ["mix format,", "resampler, effects", "unless raw"], role="api")
    d.block("drv", 2, 0, "A2DP driver", ["codec: aptX", "Adaptive, AAC,", "aptX or SBC"], role="kernel")
    d.block("radio", 3, 0, "Radio link", ["delay outside", "the reported", "latency"], role="limit")
    d.block("dev", 4, 0, "Bluetooth device", ["own clock,", "own volume"], role="hw")
    d.block("mic", 4, 1, "Microphone", ["or a cable"], role="hw")
    d.block("card", 2, 1, "Wired interface", ["the input, on", "another clock"], role="hw")
    for a, b in (("prog", "win"), ("win", "drv"), ("drv", "radio"), ("radio", "dev")):
        d.link(a, b)
    d.link("dev", "mic", sa="b", sb="t")
    d.link("mic", "card", sa="l", sb="r")
    pb = d.blocks["prog"].side("b")
    d.link("card", "prog", sa="l", sb="b", via=[(pb[0], d.blocks["card"].side("l")[1])])
    return d


def hfp():
    d = Diagram(cols=4, rows=1, verdict="Bad for measuring the output: opening the device's microphone switches it "
                "to HFP, mono at 8 or 16 kHz", verdict_kind="bad", **grid(6))
    d.block("prog", 0, 0, "Engine", ["opens the", "device's", "microphone"], role="prog")
    d.block("win", 1, 0, "Windows audio", ["chooses HFP,", "resamples every", "stream to it"], role="api")
    d.block("drv", 2, 0, "HFP driver", ["mono each way,", "8 or 16 kHz"], role="limit")
    d.block("dev", 3, 0, "Bluetooth device", ["speaker and", "microphone"], role="hw")
    for a, b in (("prog", "win"), ("win", "drv"), ("drv", "dev")):
        d.link(a, b, both=True)
    return d


def le_audio():
    d = Diagram(cols=5, rows=1, verdict="Limited: stereo at 48 kHz through LC3 and a microphone at up to 32 kHz "
                "mono; no raw mode", verdict_kind="limited", **grid(6))
    d.block("prog", 0, 0, "Engine", ["shared mode"], role="prog")
    d.block("win", 1, 0, "Windows audio", ["no raw mode,", "default", "processing"], role="api")
    d.block("drv", 2, 0, "LE Audio driver", ["LC3 in frames", "of 7.5 or 10 ms"], role="kernel")
    d.block("radio", 3, 0, "Radio link", ["isochronous", "channels"], role="radio")
    d.block("dev", 4, 0, "Bluetooth device", ["own clock,", "own volume"], role="hw")
    for a, b in (("prog", "win"), ("win", "drv"), ("drv", "radio"), ("radio", "dev")):
        d.link(a, b, both=True)
    return d


def mark():
    d = Diagram(cols=4, rows=2, verdict="Open: a mark for Bluetooth endpoints, once a property that identifies them "
                "is confirmed on a device", verdict_kind="open", **grid(5))
    d.block("ep", 0, 0, "Endpoint", ["its device", "properties"], role="api")
    d.block("eng", 1, 0, "Engine", ["marks the stream", "as Bluetooth"], role="new")
    d.block("status", 2, 0, "Stream status", ["the mark beside", "rate and mode"], role="new")
    d.block("pages", 3, 0, "Pages", ["a note: delay,", "clock, codec"], role="ui")
    d.block("fra", 1, 1, "FRA", ["the pilot's", "search widened"], role="new")
    d.block("excl", 2, 1, "Refusal message", ["exclusive mode:", "names Bluetooth"], role="new")
    d.link("ep", "eng", kind="control")
    d.link("eng", "status", kind="control")
    d.link("status", "pages", kind="control")
    d.link("eng", "fra", sa="b", sb="t", kind="control")
    ex = d.blocks["excl"].side("t")
    d.link("eng", "excl", sa="b", sb="t", kind="control", fa=0.8,
           via=[(d.blocks["eng"].side("b", 0.8)[0], ex[1] + 0.2), (ex[0], ex[1] + 0.2)])
    return d


DIAGRAMS = {"framework_bt_a2dp": a2dp, "framework_bt_hfp": hfp, "framework_bt_le_audio": le_audio,
            "framework_bt_mark": mark}

# ---- Table 385: the documented formats, as (label, sampling rate in kHz, group, LC3 bit rate in kbps or None) -------
# [W26] Bluetooth Classic audio: HFP wideband 16 kHz (mSBC), narrowband 8 kHz. [W27] LE Audio: the unicast tables,
# media (stereo device) 48_1..48_4 at 80 or 96 kbps, 32_1/32_2 at 64, 24_1/24_2 at 48; voice render and capture
# 32 kHz 64 kbps, 24 kHz 48 kbps, 16 kHz 32 kbps (mono).
FORMATS = [
    ("HFP, narrowband", 8, "hfp", None),
    ("HFP, wideband", 16, "hfp", None),
    ("LE Audio voice, 16 kHz", 16, "le_voice", "32"),
    ("LE Audio voice, 24 kHz", 24, "le_voice", "48"),
    ("LE Audio voice, 32 kHz", 32, "le_voice", "64"),
    ("LE Audio media, 24 kHz", 24, "le_media", "48"),
    ("LE Audio media, 32 kHz", 32, "le_media", "64"),
    ("LE Audio media, 48 kHz", 48, "le_media", "80 or 96"),
]
GROUPS = {"hfp": ("HFP (Bluetooth Classic), mono each way", COLORS["warm_accent"]),
          "le_voice": ("LE Audio voice, mono, microphone and speaker", COLORS["teal_accent"]),
          "le_media": ("LE Audio media, stereo output", COLORS["primary"])}


def configure_plot_style():
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": FONT_SIZE,
        "axes.labelsize": FONT_SIZE, "axes.titlesize": FONT_SIZE, "xtick.labelsize": FONT_SIZE,
        "ytick.labelsize": FONT_SIZE, "legend.fontsize": FONT_SIZE, "axes.linewidth": 0.8,
        "axes.spines.top": True, "axes.spines.right": True, "xtick.top": True, "ytick.right": True,
        "xtick.direction": "in", "ytick.direction": "in", "legend.frameon": False, "axes.grid": False,
        "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True, "pdf.fonttype": 42,
        "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight"})


def bands():
    configure_plot_style()
    from matplotlib.patches import Patch
    width, height, panel = 4.2, 3.24, 2.3
    fig = plt.figure(figsize=(width + panel, height), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[width, panel])
    notes.axis("off")
    ys = list(range(len(FORMATS)))[::-1]
    for y, (label, fs, group, kbps) in zip(ys, FORMATS):
        top = fs / 2.0
        ax.barh(y, top, height=0.6, color=_tint(GROUPS[group][1], 0.35), edgecolor=GROUPS[group][1], linewidth=0.8)
        ax.text(top + 0.4, y, f"{top:g} kHz" + (f", LC3 {kbps} kbps" if kbps else ""), va="center", ha="left",
                zorder=3, bbox=dict(boxstyle="square,pad=0.1", facecolor="white", edgecolor="none"))
    ax.axvline(20.0, color=COLORS["annotation"], linestyle=(0, (5, 2)), linewidth=1.5, zorder=1)
    ax.set_yticks(ys)
    ax.set_yticklabels([f[0] for f in FORMATS])
    ax.set_xlim(0, 36)
    ax.set_ylim(-0.7, len(FORMATS) - 0.3)
    ax.set_xlabel(r"Highest frequency carried, $f_s/2$ (kHz)")
    handles = [Patch(facecolor=_tint(c, 0.35), edgecolor=c, linewidth=0.8, label=n) for n, c in GROUPS.values()]
    handles.append(plt.Line2D([0], [0], color=COLORS["annotation"], linestyle=(0, (5, 2)), linewidth=1.5,
                              label="20 kHz"))
    leg = notes.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0,
                       borderpad=0.0)
    notes.annotate("\n".join(["Half the sampling rate of each", "format in Microsoft's pages; a",
                              "lossy codec may cut lower.", "A2DP's rates are not given",
                              "there and are left out."]),
                   xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points", ha="left", va="top",
                   linespacing=1.5)
    return fig


# ---- Table 386: what each measurement gives, (row label, through a Bluetooth output, through its microphone) -------
VERDICT_STYLE = {"caveat": ("With caveats", COLORS["highlight"]),
                 "no": ("Not meaningful", COLORS["warm_accent"]), "open": ("Not documented", COLORS["grey_accent"])}
MEASUREMENTS = [
    ("Levels, meters, spectrum", ("caveat", "device volume, codec"), ("caveat", "HFP or voice band")),
    ("Stepped-sine response", ("caveat", "widen the pilot search"), ("caveat", "within the band")),
    ("Lock-in amplitude", ("caveat", "device volume"), ("caveat", "within the band")),
    ("Lock-in phase", ("caveat", "delay, drift"), ("caveat", "delay, drift")),
    ("Distortion and noise", ("caveat", "the codec's"), ("caveat", "the codec's")),
    ("Impulse method, sweep", ("caveat", "period holds the delay"), ("caveat", "within the band")),
    ("Slip test, alignment", ("no", "no fixed delay"), ("no", "no fixed delay")),
    ("Exclusive mode, duplex", ("open", "driver's choice"), ("open", "driver's choice")),
]


def measurements():
    configure_plot_style()
    from matplotlib.patches import Patch, Rectangle
    width, height, panel = 4.6, 3.24, 1.6
    fig = plt.figure(figsize=(width + panel, height), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[width, panel])
    notes.axis("off")
    n = len(MEASUREMENTS)
    for i, (label, out, mic) in enumerate(MEASUREMENTS):
        y = n - 1 - i
        for x, (kind, word) in enumerate((out, mic)):
            color = VERDICT_STYLE[kind][1]
            ax.add_patch(Rectangle((x, y), 1, 1, facecolor=_tint(color, 0.55), edgecolor="white", linewidth=1.5))
            ax.text(x + 0.5, y + 0.5, word, ha="center", va="center")
    ax.set_xlim(0, 2)
    ax.set_ylim(0, n)
    ax.set_xticks([0.5, 1.5])
    ax.set_xticklabels(["Bluetooth output,\nwired input", "Bluetooth\nmicrophone"])
    ax.xaxis.set_ticks_position("top")
    ax.xaxis.set_label_position("top")
    ax.tick_params(axis="x", top=True, bottom=False, length=0)
    ax.set_yticks([n - 0.5 - i for i in range(n)])
    ax.set_yticklabels([m[0] for m in MEASUREMENTS])
    ax.tick_params(axis="y", length=0, right=False)
    handles = [Patch(facecolor=_tint(c, 0.55), edgecolor="white", label=name) for name, c in VERDICT_STYLE.values()]
    notes.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0, borderpad=0.0)
    return fig


DATA = {"framework_bt_bands": bands, "framework_bt_measurements": measurements}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--preview", type=Path, help="folder for quarter-size copies of the PNGs")
    args = ap.parse_args()
    FIG.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    failed = 0
    for name, make in {**DIAGRAMS, **DATA}.items():
        if name in DIAGRAMS:
            d = make()
            d.legend()
            problems = d.check()
            for p in problems:
                print(f"   PROBLEM in {name}: {p}")
            if problems:
                failed += 1
                plt.close(d.fig)
                continue
            fig = d.fig
        else:
            fig = make()
        png = FIG / f"{name}.png"
        fig.savefig(png, dpi=600)
        fig.savefig(LOCAL / f"{name}.pdf")
        plt.close(fig)
        print("wrote", png.name, "and its PDF")
        if args.preview:
            args.preview.mkdir(parents=True, exist_ok=True)
            flow_style.preview(png, args.preview / f"{name}_q.png", scale=0.25)
    if failed:
        raise SystemExit(f"{failed} diagram(s) failed the layout check; nothing written for them")


if __name__ == "__main__":
    main()
