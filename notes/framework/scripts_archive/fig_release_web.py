"""Figure of the section on optimising the release package (framework_plan.md): for each page, the bytes it loads
(its HTML, its scripts and style sheets) as they are, gzip-compressed, with the scripts' comments and indentation
taken out, and both; from web_release_numbers.py's tokenizer. In the style of the plotting guide: Arial 8 pt, the
legend outside the axes, 600 dpi PNG and PDF with editable text.

    python fig_release_web.py <repository root>"""
import pathlib
import re
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import flow_style  # noqa: E402
from flow_style import COLORS  # noqa: E402
from web_release_numbers import gz, strip_js  # noqa: E402

ROOT = pathlib.Path(sys.argv[1])
WEB = ROOT / "frontend" / "web"
FIG = HERE.parent / "figures"


def page_sizes():
    stripped = {js.name: strip_js(js.read_text(encoding="utf-8")).encode("utf-8") for js in WEB.glob("*.js")}
    rows = []
    for html in sorted(WEB.glob("*.html")):
        text = html.read_text(encoding="utf-8")
        names = re.findall(r'<script[^>]+src="/static/([^"]+)"', text) + \
            re.findall(r'<link[^>]+href="/static/([^"]+\.css)"', text)
        v = np.zeros(4)
        for name in [None] + names:
            b = html.read_bytes() if name is None else (WEB / name).read_bytes() if (WEB / name).exists() else b""
            s = stripped.get(name, b) if name else b
            v += [len(b), gz(b), len(s), gz(s)]
        rows.append((html.stem, v / 1024))
    return rows


def main():
    flow_style.configure()
    rows = page_sizes()
    rows.sort(key=lambda r: -r[1][0])
    names = [r[0] for r in rows]
    vals = np.array([r[1] for r in rows])
    fig = plt.figure(figsize=(5.2 + 1.9, 3.0), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[5.2, 1.9])
    notes.axis("off")
    x = np.arange(len(names))
    w = 0.2
    styles = [("As they are", COLORS["neutral"]), ("gzip", COLORS["primary"]),
              ("Comments out", COLORS["brown_accent"]), ("Comments out, gzip", COLORS["warm_accent"])]
    for k, (label, col) in enumerate(styles):
        ax.bar(x + (k - 1.5) * w, vals[:, k], w, color=col, label=label)
    ax.set_xticks(x)
    ax.set_xticklabels(names, rotation=45, ha="right")
    ax.set_ylabel("Bytes a page loads (KiB)")
    leg = notes.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0,
                       borderpad=0.0)
    lines = ["Fonts (51 KiB) come once", "and are cached a day.", "",
             "The live stream of the", "main page: about 1 MB/s."]
    notes.annotate("\n".join(lines), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                   ha="left", va="top", linespacing=1.5)
    stem = FIG / "framework_release_web"
    fig.savefig(stem.with_suffix(".png"), dpi=600)
    fig.savefig(stem.with_suffix(".pdf"))
    plt.close(fig)
    for n, v in zip(names, vals):
        print(f"{n}: " + ", ".join(f"{a:.1f}" for a in v))


if __name__ == "__main__":
    main()
