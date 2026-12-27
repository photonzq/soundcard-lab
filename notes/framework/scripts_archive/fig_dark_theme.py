"""Figures of framework_plan.md, Section 165, what a dark theme of the pages would take.
  framework_dark_contrast: the contrast of each colour role against its background in the light theme the pages use
      now and in WinUI's dark theme (dark_theme/dark_theme_numbers.py), with the thresholds of WCAG 2.2, 3:1 for
      graphical objects and large text and 4.5:1 for text.
  framework_dark_system: the pages follow the system's light or dark setting through the browser (design A).
  framework_dark_browser: design A and a choice of System, Light or Dark kept by each browser (design B).
  framework_dark_gateway: design A and one choice kept by the gateway for every browser (design C).
The diagrams use flow_style.py (the layout check must pass) and carry no numbers. The chart follows the plotting note
(Arial, the palette, a 600 dpi PNG and a PDF).
Run:  python fig_dark_theme.py
"""
import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"
sys.path.insert(0, str(HERE / "dark_theme"))
import dark_theme_numbers as nums  # noqa: E402

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "sys": ("System or browser", COLORS["grey_accent"], _tint(COLORS["grey_accent"], 0.86), "-"),
    "gw": ("Gateway", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "page": ("Pages", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "new": ("What the design adds", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "-"),
})
flow_style.LINES["data"] = ("Colours", ) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("The choice", ) + flow_style.LINES["control"][1:]

GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=2, legend_ncol=3, top_extra=0.06)


def system():
    d = Diagram(cols=4, rows=2, verdict="Suggested first: the pages follow Windows' own light or dark setting",
                verdict_kind="good", **GRID)
    d.block("mode", 0, 0, "Windows", ["app mode,", "light or dark"], role="sys")
    d.block("browser", 1, 0, "Browser", ["the system's", "colour scheme"], role="sys")
    d.block("css", 2, 0, "style.css", ["dark values", "under a media", "query"], role="new")
    d.block("pages", 3, 0, "Pages", ["plots drawn", "again on a", "change"], role="page")
    d.block("accent", 0, 1, "Windows", ["the user's", "accent and", "its shades"], role="sys")
    d.block("gw", 1, 1, "Gateway", ["reads the", "light shades", "as well"], role="gw")
    d.block("theme", 2, 1, "theme.css", ["dark and light", "accent shades"], role="new")
    d.link("mode", "browser", kind="control")
    d.link("browser", "css", kind="control")
    d.link("css", "pages")
    d.link("accent", "gw")
    d.link("gw", "theme")
    d.link("theme", "pages", sa="r", sb="b")
    return d


def browser():
    d = Diagram(cols=4, rows=2, verdict="Possible addition: each browser keeps its own choice",
                verdict_kind="open", **GRID)
    d.block("gear", 0, 0, "Gear", ["System, Light", "or Dark"], role="new")
    d.block("store", 1, 0, "Browser", ["keeps the", "choice with the", "display settings"], role="sys")
    d.block("head", 2, 0, "Page head", ["sets the theme", "before the", "first paint"], role="new")
    d.block("pages", 3, 0, "Pages", ["style.css by", "the choice or", "by the system"], role="page")
    d.block("mode", 0, 1, "Windows", ["app mode,", "light or dark"], role="sys")
    d.block("scheme", 1, 1, "Browser", ["the system's", "colour scheme"], role="sys")
    d.link("gear", "store", kind="control")
    d.link("store", "head", kind="control")
    d.link("head", "pages", kind="control")
    d.link("mode", "scheme", kind="control")
    d.link("scheme", "pages", sa="r", sb="b", kind="control")
    return d


def gateway():
    d = Diagram(cols=4, rows=2, verdict="Not suggested: one choice for every browser, remote ones included",
                verdict_kind="bad", **GRID)
    d.block("gear", 0, 0, "Gear", ["System, Light", "or Dark"], role="new")
    d.block("gw", 1, 0, "Gateway", ["one setting,", "kept with the", "presets"], role="gw")
    d.block("theme", 2, 0, "theme.css", ["the choice", "for every", "page"], role="new")
    d.block("pages", 3, 0, "Pages", ["load the", "stylesheet", "again"], role="page")
    d.block("mode", 0, 1, "Windows", ["app mode,", "light or dark"], role="sys")
    d.block("scheme", 1, 1, "Browser", ["the system's", "colour scheme"], role="sys")
    d.link("gear", "gw", kind="control")
    d.link("gw", "theme", kind="control")
    d.link("theme", "pages", kind="control")
    d.link("mode", "scheme", kind="control")
    d.link("scheme", "pages", sa="r", sb="b", kind="control")
    return d


DIAGRAMS = {"framework_dark_system": system, "framework_dark_browser": browser, "framework_dark_gateway": gateway}

C = {"primary": "#385C9E", "light": "#7891B8", "neutral": "#4D4D4D", "annotation": "#767676", "text": "#272727",
     "axes": "#000000", "background": "#FFFFFF"}


def configure_plot_style():
    plt.rcParams.update({
        "figure.facecolor": C["background"], "axes.facecolor": C["background"], "axes.edgecolor": C["axes"],
        "axes.labelcolor": C["text"], "text.color": C["text"], "xtick.color": C["axes"], "ytick.color": C["axes"],
        "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": 8.0,
        "axes.labelsize": 8.0, "axes.titlesize": 8.0, "xtick.labelsize": 8.0, "ytick.labelsize": 8.0,
        "legend.fontsize": 8.0, "axes.linewidth": 0.8, "axes.spines.top": True, "axes.spines.right": True,
        "xtick.top": True, "ytick.right": True, "xtick.direction": "in", "ytick.direction": "in",
        "legend.frameon": False, "axes.grid": False, "text.usetex": False, "mathtext.fontset": "cm",
        "axes.formatter.use_mathtext": True, "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white",
        "savefig.bbox": "tight"})


def contrast_figure():
    """Grouped horizontal bars, light and dark theme per role, the roles top to bottom as in Table 389."""
    configure_plot_style()
    rows = nums.table()
    names = [r[0] for r in rows]
    light = np.array([r[4] for r in rows])
    dark = np.array([r[5] for r in rows])
    y = np.arange(len(rows))[::-1].astype(float)
    h = 0.38
    fig, ax = plt.subplots(figsize=(5.2, 4.4), constrained_layout=True)
    ax.barh(y + h / 2, light, height=h, color=C["light"], label="Light theme (today)")
    ax.barh(y - h / 2, dark, height=h, color=C["neutral"], label="Dark theme (WinUI)")
    ax.axvline(3.0, color=C["annotation"], linewidth=0.8, linestyle=(0, (5, 2)), zorder=0)
    ax.axvline(4.5, color=C["annotation"], linewidth=0.8, linestyle=(0, (1, 2)), zorder=0)
    ax.text(3.0, len(rows) - 0.35, "3:1", ha="center", va="bottom", color=C["text"])
    ax.text(4.5, len(rows) - 0.35, "4.5:1", ha="center", va="bottom", color=C["text"])
    ax.set_yticks(y)
    ax.set_yticklabels(names)
    ax.set_ylim(-0.7, len(rows) + 0.2)
    ax.set_xlim(0, 17)
    ax.set_xlabel("Contrast ratio against the background (WCAG 2.2)")
    ax.legend(loc="lower right")
    out = FIG / "framework_dark_contrast"
    fig.savefig(out.with_suffix(".png"), dpi=600)
    fig.savefig(out.with_suffix(".pdf"))
    plt.close(fig)
    print("saved", out.name)


if __name__ == "__main__":
    total = 0
    for name, build in DIAGRAMS.items():
        problems = build().save(FIG / name)
        total += len(problems)
        print("saved", name, "problems:", len(problems))
        for p_ in problems:
            print("  ", p_)
    contrast_figure()
    raise SystemExit(1 if total else 0)
