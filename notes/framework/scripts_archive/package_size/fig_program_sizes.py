"""Figure 519 of plan Section 178, framework_program_sizes: what each of the Windows package's three programs that link
FFTW carries, in MB, as stacked horizontal bars by library group (FFTW, HDF5, the program's own code, the C and C++
runtime, the rest), from the linker maps of relink_with_map.ps1 counted by size_by_library.py (Table 406). The PNG to
../../figures/, the PDF to ../../research_records/package_size/local/.

    python fig_program_sizes.py <folder with engine.map, fft_wisdom.map, gateway.map and the .exe files>
"""
import collections
import sys
from pathlib import Path

import matplotlib.pyplot as plt

import size_by_library as sb

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "package_size" / "local"

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "annotation": "#767676", "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}
PARTS = [("FFTW", "FFTW", COLORS["warm_accent"]), ("HDF5", "HDF5", COLORS["primary"]),
         ("own", "The program's own code", COLORS["cool_accent"]),
         ("C and C++ runtime", "The C and C++ runtime", COLORS["neutral"]),
         ("rest", "The rest: JSON, web server, zlib,\nunwind tables, headers", "#B5B5B5")]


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


def groups(folder, name):
    libs, unattributed = sb.sizes(folder / f"{name}.map")
    exe = (folder / f"{name}.exe").stat().st_size
    g = collections.Counter()
    for lib, n in libs.items():
        k = sb.group_of(lib, "own")
        if k in ("own", "The program's own libraries"):
            k = "own"
        elif k not in ("FFTW", "HDF5", "C and C++ runtime"):
            k = "rest"
        g[k] += n
    g["rest"] += exe - sum(g.values())  # headers, relocations and unwind tables without symbols
    return g


def main():
    folder = Path(sys.argv[1])
    configure_plot_style()
    names = ["gateway", "engine", "fft_wisdom"]
    data = {n: groups(folder, n) for n in names}
    width, height, panel = 4.4, 1.9, 2.3
    fig = plt.figure(figsize=(width + panel, height), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[width, panel])
    notes_ax.axis("off")
    for i, n in enumerate(names):
        left = 0.0
        for key, label, col in PARTS:
            v = data[n][key] / 1e6
            ax.barh(i, v, left=left, color=col, height=0.6, label=label if i == 0 else "_nolegend_")
            left += v
        ax.text(left + 0.1, i, f"{left:.2f} MB", va="center", ha="left")
    ax.set_yticks(range(len(names)))
    ax.set_yticklabels([f"{n}.exe" for n in names])
    ax.set_xlim(0, 11)
    ax.set_xlabel("Size in the Windows package (MB)")
    leg = notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                          borderaxespad=0.0, borderpad=0.0)
    LOCAL.mkdir(parents=True, exist_ok=True)
    name = "framework_program_sizes"
    fig.savefig(FIG / (name + ".png"), dpi=600)
    fig.savefig(LOCAL / (name + ".pdf"))
    plt.close(fig)
    for n in names:
        print(n, {k: round(v / 1e6, 3) for k, v in data[n].items()})
    print("wrote", name)


if __name__ == "__main__":
    main()
