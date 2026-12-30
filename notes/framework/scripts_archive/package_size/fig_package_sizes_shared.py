"""Figure 520 of plan Section 178.6, framework_package_sizes_shared: the programs of the Windows and the Linux package
before and after the FFT layer became one shared library (scmfft) and fft_wisdom was dropped, as stacked horizontal
bars by file, with the archive's size at each bar's end (Table 408). The PNG to ../../figures/, the PDF to
../../research_records/package_size/local/.

The sizes, MB = 10^6 bytes, are those that package_file_sizes.py printed for each archive:
  - Windows before: soundcardlab-1972-3e8ceef9-windows-x64.zip, the package of Table 406;
  - Windows after: soundcardlab-1984-8115e4ef-windows-x64.zip, branch fft-library;
  - Linux before: soundcardlab-1972-3e8ceef9-linux-x86_64.tar.gz (stripped programs, as CPack writes them);
  - Linux after: soundcardlab-1985-48a6166e-linux-x86_64.tar.gz, branch fft-library.
No program's source changed between 1972+3e8ceef9 and the branch's start (1149c2a8), so the two differ by this change.

    python fig_package_sizes_shared.py
"""
from pathlib import Path

import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "package_size" / "local"

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "annotation": "#767676", "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}
# each file's colour, and its name in the legend
FILES = [("engine", "engine", COLORS["primary"]), ("gateway", "gateway", COLORS["neutral"]),
         ("fft_wisdom", "fft_wisdom (before)", COLORS["warm_accent"]),
         ("scmfft", "the FFT library, scmfft (after)", COLORS["cool_accent"]),
         ("recorder", "recorder", "#B5B5B5"), ("launcher", "the launcher, soundcardlab", COLORS["annotation"])]
# MB per file, and the archive's size, from package_file_sizes.py (the module's docstring names the archives)
PACKAGES = [
    ("Windows, before", {"engine": 3.361, "gateway": 9.404, "fft_wisdom": 2.448, "recorder": 0.793,
                         "launcher": 0.296}, "zip 8.17 MB"),
    ("Windows, after", {"engine": 1.032, "gateway": 7.207, "scmfft": 2.547, "recorder": 0.793, "launcher": 0.309},
     "zip 6.42 MB"),
    ("Linux, before", {"engine": 3.346, "gateway": 11.943, "fft_wisdom": 2.399, "recorder": 0.556,
                       "launcher": 0.183}, ".tar.gz 9.47 MB"),
    ("Linux, after", {"engine": 0.986, "gateway": 9.715, "scmfft": 2.518, "recorder": 0.556, "launcher": 0.195},
     ".tar.gz 7.45 MB"),
]


def configure_plot_style():
    plt.rcParams.update({
        "figure.facecolor": COLORS["background"], "axes.facecolor": COLORS["background"],
        "axes.edgecolor": COLORS["axes"], "axes.labelcolor": COLORS["text"], "text.color": COLORS["text"],
        "xtick.color": COLORS["axes"], "ytick.color": COLORS["axes"], "font.family": "sans-serif",
        "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": FONT_SIZE,
        "axes.labelsize": FONT_SIZE, "axes.titlesize": FONT_SIZE, "xtick.labelsize": FONT_SIZE,
        "ytick.labelsize": FONT_SIZE, "legend.fontsize": FONT_SIZE, "axes.linewidth": 0.8,
        "axes.spines.top": True, "axes.spines.right": True, "xtick.top": True, "ytick.right": False,
        "xtick.direction": "in", "ytick.direction": "in", "legend.frameon": False, "axes.grid": False,
        "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white", "savefig.bbox": "tight",
    })


def main():
    configure_plot_style()
    width, height, panel = 4.4, 1.9, 2.0
    fig = plt.figure(figsize=(width + panel, height), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[width, panel])
    notes_ax.axis("off")
    rows = list(reversed(PACKAGES))  # the first package on top
    seen = set()
    for i, (name, sizes, archive) in enumerate(rows):
        left = 0.0
        for key, label, col in FILES:
            v = sizes.get(key, 0.0)
            if v == 0.0:
                continue
            ax.barh(i, v, left=left, color=col, height=0.6, label=label if key not in seen else "_nolegend_")
            seen.add(key)
            left += v
        ax.text(left + 0.2, i, f"{left:.2f} MB; {archive}", va="center", ha="left")
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([r[0] for r in rows])
    ax.set_xlim(0, 32)
    ax.set_xlabel("The programs' size in the package (MB)")
    handles, labels = ax.get_legend_handles_labels()
    order = [labels.index(lbl) for _, lbl, _ in FILES]
    notes_ax.legend([handles[k] for k in order], [labels[k] for k in order], loc="upper left",
                    bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0, borderpad=0.0)
    LOCAL.mkdir(parents=True, exist_ok=True)
    name = "framework_package_sizes_shared"
    fig.savefig(FIG / (name + ".png"), dpi=600)
    fig.savefig(LOCAL / (name + ".pdf"))
    plt.close(fig)
    for name_, sizes, archive in PACKAGES:
        print(f"{name_:16s} {sum(sizes.values()):7.3f} MB  {archive}")
    print("wrote", name)


if __name__ == "__main__":
    main()
