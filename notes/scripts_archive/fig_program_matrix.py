"""Figure: the five surveyed programs against the audio interfaces they use and the capabilities they offer.

A filled circle means yes, a half-filled circle means partly, indirectly or only in a paid tier, and a short grey dash
means no. Every entry follows the research records in research_records/ (one per program); the comments beside each
row give the record sections the marks rest on. The note's Table 1 and Sections 3 to 7 give the same facts in words.

draw_matrix() is shared with fig_library_matrix.py.

Writes figures/program_matrix.png (600 dpi) and .pdf.  Run:  python fig_program_matrix.py
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "figures" / "program_matrix"

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "grey_accent": "#6F6F6F", "annotation": "#767676", "text": "#272727",
          "axes": "#000000"}

GROUPS = [
    ("Audio interfaces", ["MME", "DirectSound", "WASAPI shared", "WASAPI exclusive", "ASIO", "macOS or Linux native"]),
    ("Capabilities", ["24-bit input", "Reference channel", "Log-sweep impulse response", "THD and IMD", "Impedance",
                      "Pulse-height spectrum", "Automation interface", "Source code published"]),
]

# Y = yes, P = partly / indirectly / paid tier, N = no
ROWS = [
    # Visual Analyser 27.06: va_findings D1, D4, D6, E, F, B
    ("Visual Analyser", "Y N Y Y Y N  Y Y Y Y Y N N N"),
    # ARTA 1.9.8 with STEPS and LIMP: arta_findings D, E, F, B
    ("ARTA", "Y N N N Y N  Y Y Y Y Y N N N"),
    # Daqarta 12.0.0: daqarta_findings D1-D9, E9-E18, F1-F2, B3; reference channel only as a loopback timing aid
    ("Daqarta", "Y N N N N N  N P N Y Y N Y N"),
    # REW 5.31.3 / 5.40 beta: rew_findings D.1 (JavaSound = DirectSound on Windows), E, F (sweeps via API need Pro)
    ("REW", "N Y N Y Y Y  Y Y Y Y Y N P N"),
    # Theremino MCA 7.4 (code of 6.2): theremino_findings D, E, F (shared-memory output only), B
    ("Theremino MCA", "Y N N N N N  N N N N N Y P Y"),
]


def configure():
    plt.rcParams.update({
        "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"],
        "font.size": FONT_SIZE, "text.color": COLORS["text"], "pdf.fonttype": 42, "ps.fonttype": 42,
        "savefig.facecolor": "white", "savefig.bbox": "tight", "mathtext.fontset": "cm", "text.usetex": False,
    })


def mark(ax, x, y, code):
    if code == "Y":
        ax.plot(x, y, "o", ms=7, mfc=COLORS["primary"], mec=COLORS["primary"], mew=1.0)
    elif code == "P":
        ax.plot(x, y, "o", ms=7, fillstyle="left", mfc=COLORS["primary"], mfcalt="white", mec=COLORS["primary"],
                mew=1.0)
    else:
        ax.plot([x - 0.12, x + 0.12], [y, y], color=COLORS["grey_accent"], lw=1.0)


def draw_matrix(groups, rows, out, figsize=(7.0, 3.3), partial_label="Partly, indirectly or in a paid tier"):
    """Dot matrix: one row per item, columns grouped with a label under each group, legend at the bottom."""
    configure()
    columns = [c for _, cols in groups for c in cols]
    gap = 0.6
    xs, x = [], 0.0
    for _, cols in groups:
        for _ in cols:
            xs.append(x)
            x += 1.0
        x += gap
    fig, ax = plt.subplots(figsize=figsize)
    for r, (name, codes) in enumerate(rows):
        y = len(rows) - 1 - r
        codes = codes.split()
        if len(codes) != len(columns):
            raise ValueError(f"{name}: {len(codes)} marks for {len(columns)} columns")
        for xi, c in zip(xs, codes):
            mark(ax, xi, y, c)
        ax.text(-0.7, y, name, ha="right", va="center")
    for xi, label in zip(xs, columns):
        ax.text(xi, len(rows) - 0.45, label, rotation=45, ha="left", va="bottom", rotation_mode="anchor")
    start = 0
    for title, cols in groups:
        x0, x1 = xs[start], xs[start + len(cols) - 1]
        ax.plot([x0 - 0.3, x1 + 0.3], [-0.75, -0.75], color=COLORS["annotation"], lw=0.8)
        ax.text((x0 + x1) / 2, -0.95, title, ha="center", va="top", color=COLORS["annotation"])
        start += len(cols)
    start = 0
    for _, cols in groups[:-1]:
        start += len(cols)
        ax.axvline((xs[start - 1] + xs[start]) / 2, color=COLORS["annotation"], lw=0.6, linestyle=(0, (2, 2)))
    for y in range(len(rows)):
        ax.axhline(y, color="#E6E6E6", lw=0.5, zorder=0)
    ax.set_xlim(-0.6, xs[-1] + 0.6)
    ax.set_ylim(-1.6, len(rows) - 0.5)
    ax.axis("off")
    handles = [
        Line2D([0], [0], marker="o", ls="", ms=7, mfc=COLORS["primary"], mec=COLORS["primary"], label="Yes"),
        Line2D([0], [0], marker="o", ls="", ms=7, fillstyle="left", mfc=COLORS["primary"], mfcalt="white",
               mec=COLORS["primary"], label=partial_label),
        Line2D([0], [0], color=COLORS["grey_accent"], lw=1.0, label="No"),
    ]
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.02), ncol=3, frameon=False,
              handlelength=1.6)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out.with_suffix(".png"), dpi=600)
    fig.savefig(out.with_suffix(".pdf"))
    plt.close(fig)
    print("saved", out.with_suffix(".png"))


if __name__ == "__main__":
    draw_matrix(GROUPS, ROWS, OUT)
