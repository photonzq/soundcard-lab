"""Figure: gain temperature coefficients of converters, commercial pulse processors and detector chains, in ppm/°C.

Bars give the magnitude of each coefficient (log scale); a range is drawn as a bar from its low to its high value with
the low end marked. The dotted vertical lines give, for three detector lines, the total gain change that widens the line
by 1 % (Eq. 12, soundcard_mca_budget.drift_limit): a coefficient at that line uses the whole budget for 1 °C.

Values and sources (see research_records/gain_stability_findings.md and detectors_findings.md):
  audio interfaces, measured: E-MU 0404 +300 and ESI UGM96 -300 ppm/°C, both with hysteresis (Begus, Policardi,
    Drnovsek, ERK 2014, pp. 271-272, read from the Internet Archive copy)
  converters: PCM1840 -4.4 typ (15-35 °C, bandgap); AK4621 20 typ (reference held fixed); Cirrus CS5381 +-100 typ,
    CS5361 +-100 min/max
  processors: Amptek DP5 <20 and PX5 <30 typ (product pages; PX5 data sheet p.2); Ortec DSPEC 50/502 <50; Mirion Osprey
    <75 after 15 min; GBS MCA166 about 100 scatter between units (vendor application note)
  semiconductor chain: Amptek preamplifiers <20; C0G capacitor 0 +- 30; silicon pair-creation energy about 100 (130-200 K)
  scintillator chain: CsI(Tl) about 100 near its peak (0.01 %/°C, Luxium table); NaI(Tl) light output 3000 (Luxium
    table); NaI(Tl) detector measured about 6000 (Wen et al. 2024); bialkali PMT about 4000 (Hamamatsu handbook);
    BGO 12000; SiPM at fixed bias 3000-18000 (data sheets, derived)

Writes figures/gain_drift.png (600 dpi) and .pdf.  Run:  python fig_gain_drift.py
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
from matplotlib.ticker import FuncFormatter  # noqa: E402

import fig_mca_noise_and_rate as style_src  # noqa: E402
import soundcard_mca_budget as b  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "figures" / "gain_drift"
C = style_src.C

GROUPS = [
    ("Converter chip, datasheet", C["primary"], [
        ("PCM1840, bandgap reference", 4.4, None),
        ("AK4621, reference held fixed", 20, None),
        ("Cirrus CS5381 and CS5361", 100, None),
    ]),
    ("Audio interface, measured", C["purple"], [
        ("E-MU 0404 (ERK 2014)", 300, None),
        ("ESI UGM96 (ERK 2014)", 300, None),
    ]),
    ("Pulse processor, specification", C["teal"], [
        ("Amptek DP5", 20, None),
        ("Amptek PX5", 30, None),
        ("Ortec DSPEC 50/502", 50, None),
        ("Mirion Osprey", 75, None),
        ("GBS MCA166, scatter between units", 100, None),
    ]),
    ("Semiconductor detector chain", C["brown"], [
        ("Amptek preamplifiers", 20, None),
        ("C0G feedback capacitor", 30, None),
        ("Silicon pair energy (130-200 K)", 100, None),
    ]),
    ("Scintillator chain", C["warm"], [
        ("CsI(Tl) light output near its peak", 100, None),
        ("NaI(Tl) light output", 3000, None),
        ("Bialkali photomultiplier gain", 4000, None),
        ("NaI(Tl) detector, measured", 6000, None),
        ("BGO light output", 12000, None),
        ("SiPM gain at fixed bias", 3000, 18000),
    ]),
]


def main():
    style_src.style()
    rows = [(lab, lo, hi, col) for _, col, items in GROUPS for lab, lo, hi in items]
    fig = plt.figure(figsize=(4.6 + 2.5, 4.8), constrained_layout=True)
    ax, notes = fig.subplots(1, 2, width_ratios=[4.6, 2.5])
    notes.axis("off")
    y = list(range(len(rows)))[::-1]
    for yi, (lab, lo, hi, col) in zip(y, rows):
        if hi is None:
            ax.barh(yi, lo - 1, left=1, color=col, height=0.6)
        else:
            ax.barh(yi, hi - 1, left=1, color=col, height=0.6, alpha=0.45)
            ax.barh(yi, lo - 1, left=1, color=col, height=0.6)
    ax.set_yticks(y)
    ax.set_yticklabels([r[0] for r in rows])
    for label, fwhm_rel, col in (("Germanium, 1.8 keV at 1332 keV", 1.8 / 1332, C["cool"]),
                                 ("SDD, 125 eV at 5.9 keV", 0.125 / 5.9, C["purple"]),
                                 ("NaI(Tl), 7 % at 662 keV", 0.07, C["grey"])):
        ax.axvline(b.drift_limit(fwhm_rel) * 1e6, color=col, lw=1.0, linestyle=(0, (1.5, 1.5)), label=label)
    ax.set_xscale("log")
    ax.set_xlim(1, 3e4)
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
    ax.set_xlabel("Gain temperature coefficient, magnitude (ppm/°C)")
    handles = [Patch(color=col, label=name) for name, col, _ in GROUPS]
    handles.append(Patch(color=C["warm"], alpha=0.45, label="Range (SiPM)"))
    line_handles, line_labels = ax.get_legend_handles_labels()
    leg = notes.legend(handles=handles, loc="upper left", bbox_to_anchor=(0, 1), borderaxespad=0, borderpad=0,
                       title=None)
    notes.add_artist(leg)
    notes.legend(line_handles, line_labels, loc="upper left", bbox_to_anchor=(0, 0.62), borderaxespad=0,
                 borderpad=0, title="Dotted: 1 °C uses the whole budget\nthat widens this line by 1 %",
                 title_fontsize=8, alignment="left")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT.with_suffix(".png"), dpi=600)
    fig.savefig(OUT.with_suffix(".pdf"))
    plt.close(fig)
    print("saved", OUT.with_suffix(".png"))


if __name__ == "__main__":
    main()
