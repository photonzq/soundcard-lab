"""Figure 522 of plan Section 178.9, framework_android_runtime: the Android app's native libraries in the four cases of
178.9, stripped as a release packs them (llvm-strip --strip-all), as stacked horizontal bars by library, with the
APK's size at each bar's end (Table 410). The PNG to ../../figures/, the PDF to
../../research_records/package_size/local/.

The sizes, in bytes, are those that trial_sizes.sh printed for the four APKs of version 2014+c84f14e2 on the Linux test
computer (the trial builds as trial_run.sh made them from exports patched by trial_patch.py).

    python fig_android_runtime.py
"""
from pathlib import Path

import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "package_size" / "local"

FONT_SIZE = 8.0
COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
          "annotation": "#767676", "text": "#272727", "axes": "#000000", "background": "#FFFFFF"}
LIBS = [("libengine.so", COLORS["primary"]), ("libgateway.so", COLORS["neutral"]),
        ("librecorder.so", "#B5B5B5"), ("libscmbridge.so", COLORS["annotation"]),
        ("libscmfft.so", COLORS["cool_accent"]), ("libc++_shared.so", COLORS["warm_accent"])]
# (case, {library: bytes stripped of everything}, APK bytes), from trial_sizes.sh
CASES = [
    ("Today: static runtime", {"libengine.so": 1182360, "libgateway.so": 9256096, "librecorder.so": 1703728,
                               "libscmbridge.so": 175968}, 6389727),
    ("E: static runtime hidden", {"libengine.so": 950504, "libgateway.so": 8424088, "librecorder.so": 831472,
                                  "libscmbridge.so": 129864}, 5709791),
    ("B + E: and libscmfft.so", {"libengine.so": 669296, "libgateway.so": 8146528, "librecorder.so": 831504,
                                 "libscmbridge.so": 129864, "libscmfft.so": 304344}, 5546047),
    ("B + D: libscmfft.so, trimmed runtime", {"libengine.so": 640712, "libgateway.so": 7929064,
                                              "librecorder.so": 645688, "libscmbridge.so": 48032,
                                              "libscmfft.so": 283144, "libc++_shared.so": 288368}, 5406883),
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
    width, height, panel = 4.6, 1.9, 1.7
    fig = plt.figure(figsize=(width + panel, height), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[width, panel])
    notes_ax.axis("off")
    rows = list(reversed(CASES))  # the first case on top
    seen = set()
    for i, (name, sizes, apk) in enumerate(rows):
        left = 0.0
        for lib, col in LIBS:
            v = sizes.get(lib, 0) / 1e6
            if v == 0:
                continue
            ax.barh(i, v, left=left, color=col, height=0.6, label=lib if lib not in seen else "_nolegend_")
            seen.add(lib)
            left += v
        ax.text(left + 0.15, i, f"{left:.2f} MB; APK {apk / 1e6:.2f} MB", va="center", ha="left")
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([r[0] for r in rows])
    ax.set_xlim(0, 23)
    ax.set_xlabel("The app's native libraries, stripped as a release (MB)")
    handles, labels = ax.get_legend_handles_labels()
    order = [labels.index(lib) for lib, _ in LIBS]
    notes_ax.legend([handles[k] for k in order], [labels[k] for k in order], loc="upper left",
                    bbox_to_anchor=(0.0, 1.0), borderaxespad=0.0, borderpad=0.0)
    LOCAL.mkdir(parents=True, exist_ok=True)
    name = "framework_android_runtime"
    fig.savefig(FIG / (name + ".png"), dpi=600)
    fig.savefig(LOCAL / (name + ".pdf"))
    plt.close(fig)
    for case, sizes, apk in CASES:
        print(f"{case:40s} {sum(sizes.values()) / 1e6:7.3f} MB  APK {apk / 1e6:6.3f} MB")
    print("wrote", name)


if __name__ == "__main__":
    main()
