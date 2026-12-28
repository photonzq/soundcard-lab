"""Figure 495 of plan Section 171, framework_safari_features: each web feature the pages use, placed at the release date
of the first Safari that has it, and marked by what the pages lose without it (Table 396). The versions are those of
MDN's browser-compat-data (BCD) as printed by bcd_versions.py; the release dates are read from BCD's
browsers/safari.json in the folder bcd_versions.py fills. The PNG to ../../figures/, the PDF to
../../research_records/waterfall_webgl/local/ (ignored, as Sections 169 and 170's figures).

usage: python -I fig_safari_features.py BCD_FOLDER
"""
import json
import sys
from datetime import date
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "waterfall_webgl" / "local"

# The plotting guide's style (python_plotting_guide_to_AI.md, "Standard style").
FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "purple_accent": "#6B5B95", "grey_accent": "#6F6F6F", "highlight": "#EED671", "annotation": "#767676",
          "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}
HIGHLIGHT_ALPHA = 0.24

# What the pages lose where the feature is missing (Table 396's last column), as a marker style.
KINDS = {
    "stop": ("Without it the pages do not run", COLORS["warm_accent"], "s"),
    "fn": ("Without it one function fails or is hidden", COLORS["purple_accent"], "D"),
    "fallback": ("Without it the pages' own fallback is used", COLORS["primary"], "o"),
    "look": ("Without it the pages look slightly different", COLORS["grey_accent"], "^"),
}

# (label, first Safari version, kind), newest first, as Table 396. Each version is BCD's safari version_added for the
# key bcd_versions.py names beside the same label; "16" for overscroll-behavior is a partial implementation, "26.2"
# for accent-color the full one after a partial one from 15.4.
FEATURES = [
    ("user-select without the prefix", "27.3", "look"),
    ("@font-face metric overrides", "27.3", "look"),
    ("accent-color, fully", "26.2", "look"),
    ("scrollbar-gutter", "18.2", "look"),
    ("checkVisibility() with its options", "17.4", "fallback"),
    ("Popover API", "17", "fn"),
    ("@font-face size-adjust", "17", "look"),
    ("DecompressionStream", "16.4", "fn"),
    ("color-mix()", "16.2", "look"),
    ("Container queries", "16", "look"),
    ("overscroll-behavior, partly", "16", "look"),
    ("Array at(), Object.hasOwn()", "15.4", "stop"),
    ("<dialog> show()", "15.4", "fn"),
    ("BroadcastChannel", "15.4", "fallback"),
    (":has(), :focus-visible, contain", "15.4", "look"),
    ("WebGL2", "15", "fallback"),
    ("Blob.stream()", "14.1", "fn"),
    ("Flex gap, inset", "14.1", "look"),
    ("??= and ||=", "14", "stop"),
    ("Clipboard write(), ClipboardItem", "13.1", "fn"),
]
FLOOR = "17"      # the first Safari in which every function of the pages works (Section 171.1)
CURRENT = "27.3"  # BCD's "current" Safari release on the day of the reading (browsers/safari.json, status)


def style():
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": FONT_SIZE,
        "axes.labelsize": FONT_SIZE, "axes.titlesize": FONT_SIZE, "xtick.labelsize": FONT_SIZE,
        "ytick.labelsize": FONT_SIZE, "legend.fontsize": FONT_SIZE, "axes.linewidth": 0.8,
        "axes.spines.top": True, "axes.spines.right": True, "xtick.top": True, "ytick.right": True,
        "xtick.direction": "in", "ytick.direction": "in", "legend.frameon": False, "axes.grid": False,
        "text.usetex": False, "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight",
    })


def release_dates(bcd):
    rel = json.loads((Path(bcd) / "browsers__safari.json").read_text(encoding="utf-8"))
    rel = rel["browsers"]["safari"]["releases"]
    return {v: date.fromisoformat(r["release_date"]) for v, r in rel.items() if r.get("release_date")}


def main():
    dates = release_dates(sys.argv[1])
    style()
    width, height, panel = 4.6, 3.7, 0.8
    fig = plt.figure(figsize=(width, height + panel), constrained_layout=True)
    ax, notes = fig.subplots(2, 1, height_ratios=[height, panel])
    notes.axis("off")

    n = len(FEATURES)
    lo, hi = date(2020, 1, 1), date(2028, 1, 1)
    ax.axvspan(dates[FLOOR], hi, color=COLORS["highlight"], alpha=HIGHLIGHT_ALPHA, linewidth=0,
               label="_nolegend_", zorder=0)
    ax.axvline(dates[CURRENT], color=COLORS["neutral"], linestyle=(0, (5, 2)), linewidth=1.0, zorder=1)
    # the labels in the lower right, where no feature's row has a marker
    ax.text(dates[CURRENT], 3.0, f"Safari {CURRENT},\nthe current one ", ha="right", va="center",
            color=COLORS["annotation"])
    ax.text(dates[FLOOR], 0.6, f" From Safari {FLOOR}:\n every function works", ha="left", va="center",
            color=COLORS["annotation"])

    seen = set()
    for i, (label, version, kind) in enumerate(FEATURES):
        y = n - 1 - i
        name, colour, marker = KINDS[kind]
        ax.plot([dates[version]], [y], marker=marker, markersize=5, color=colour, linestyle="none",
                label=name if kind not in seen else "_nolegend_", zorder=3)
        seen.add(kind)
        ax.annotate(version, (dates[version], y), xytext=(6, 0), textcoords="offset points", va="center",
                    color=COLORS["text"])

    ax.set_yticks(range(n))
    ax.set_yticklabels([f[0] for f in reversed(FEATURES)])
    ax.set_ylim(-0.7, n - 0.3)
    ax.set_xlim(lo, hi)
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    ax.set_xlabel("Release of the first Safari with the feature")

    handles, labels = ax.get_legend_handles_labels()
    order = [labels.index(KINDS[k][0]) for k in ("stop", "fn", "fallback", "look")]
    notes.legend([handles[i] for i in order], [labels[i] for i in order], loc="upper left",
                 bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0, borderpad=0.0, ncol=1)

    FIG.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    name = "framework_safari_features"
    fig.savefig(FIG / f"{name}.png", dpi=600)
    fig.savefig(LOCAL / f"{name}.pdf")
    plt.close(fig)
    print("wrote", FIG / f"{name}.png")


main()
