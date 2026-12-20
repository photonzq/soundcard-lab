"""Figures 349 to 355 of plan Section 111, a curve fit of measured responses in the 35670A's and the SR785's style.
Plots (the plotting guide's style; the 600 dpi PNG to ../../figures/, the PDF to the git-ignored
../../research_records/pz_fit/local/):
  framework_pzfit_cond (Figure 350): the condition number of Levy's monomial design matrix against the order (frequency normalised
      to the band's geometric mean), against the double-precision limit; the orthonormal bases' is one.
  framework_pzfit_twenty (Figure 351): ten modes (twenty poles) fitted at 20/19 by Sanathanan-Koerner reweighting in monomials and
      in polynomials orthonormal over the data.
  framework_pzfit_climb (Figure 352): the 35670A's max order with the chi-square test: each fit's score against the good line.
  framework_pzfit_grid (Figure 353): a resonance with Q 50 on the FRA page's default grid, with and without the automatic
      refinement of plan Section 108.10, and the fits of each.
Flow diagrams (flow_style.py, its layout check passing; no numbers in them; PNG to ../../figures/, PDF to local/):
  framework_pzfit_procedure (Figure 349): the fit as the 35670A runs it, judged against each point's noise (as planned).
  framework_pzfit_gateway (Figure 354): the fit in the gateway, beside the filter editor's design (suggested).
  framework_pzfit_page (Figure 355): the fit in the page's script, in a Web Worker with a library for the
      eigenvalues and the SVD and the least squares written again (limited).
The numbers come from pz_fit_candidates.py, imported, with its seed.
Run:  python fig_pz_fit.py [figure name ...]   (all of them without a name; a few seconds)
"""
import math
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # flow_style.py, in the archive's top folder
sys.path.insert(0, str(HERE))
import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402
import pz_fit_candidates as pc  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.ticker import FixedLocator, LogFormatterMathtext, NullFormatter, ScalarFormatter  # noqa: E402

FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "pz_fit" / "local"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "page": ("FRA page", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "fit": ("The fitter", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "test": ("The noise test", COLORS["brown_accent"], _tint(COLORS["brown_accent"], 0.86), "-"),
    "table": ("Tables and synthesis", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "gw": ("Gateway", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "check": ("Checks", COLORS["grey_accent"], _tint(COLORS["grey_accent"], 0.86), "-"),
    "limit": ("Where the design is limited", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Points, roots or curves",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Decision or order",) + flow_style.LINES["control"][1:]

GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=3, legend_ncol=2, top_extra=0.06)


# ---- flow diagrams -----------------------------------------------------------------------------------------------------
def procedure():
    d = Diagram(cols=5, rows=3, verdict="As planned: the 35670A's climb, reduction and cancellation, each fit judged "
                "against the points' own noise", verdict_kind="good", **GRID)
    d.block("data", 0, 0, "Measurement", ["each point's", "value and its", "noise"], role="page")
    d.block("region", 1, 0, "Region and delay", ["the span to fit;", "a known delay", "taken out"], role="fit")
    d.block("fit", 2, 0, "Fit", ["poles and zeros:", "orthonormal", "polynomials,", "reweighted"], role="fit")
    d.block("good", 3, 0, "Good fit?", ["residual against", "the noise"], role="test")
    d.block("reduce", 4, 0, "Fewer zeros", ["one less, fitted", "again, while", "still good"], role="test")
    d.block("closest", 1, 1, "Bounds reached", ["the closest", "fit is kept"], role="limit")
    d.block("raise", 2, 1, "More poles, zeros", ["each up to", "its bound"], role="fit")
    d.block("cancel", 4, 1, "Cancel pairs", ["a pole and a zero", "whose removal", "keeps it good"], role="test")
    d.block("refine", 4, 2, "Refine", ["maximum", "likelihood; the", "delay if fitted"], role="fit")
    d.block("table", 3, 2, "Table", ["poles, zeros,", "gain, delay"], role="table")
    d.block("synth", 2, 2, "Synthesis", ["over the whole", "span, on the", "plots"], role="table")
    d.link("data", "region", sa="r", sb="l")
    d.link("region", "fit", sa="r", sb="l")
    d.link("fit", "good", sa="r", sb="l")
    d.link("good", "reduce", sa="r", sb="l", label="yes", kind="control")
    g, r = d.blocks["good"], d.blocks["raise"]
    d.link("good", "raise", sa="b", sb="r", kind="control", label="no", via=[(g.x + g.w / 2, r.y + r.h / 2)],
           label_at=0)
    d.link("raise", "fit", sa="t", sb="b", kind="control")
    d.link("raise", "closest", sa="l", sb="r", kind="control")
    d.link("reduce", "cancel", sa="b", sb="t", kind="control")
    d.link("cancel", "refine", sa="b", sb="t")
    d.link("refine", "table", sa="l", sb="r")
    d.link("table", "synth", sa="l", sb="r")
    return d


def gateway_design():
    d = Diagram(cols=5, rows=2, verdict="Suggested: one fit in the gateway's C++, beside the filter editor's design, "
                "for the page, the files and the checks", verdict_kind="good", **GRID)
    d.block("page", 0, 0, "FRA page", ["a measurement", "and its noise;", "the fit's settings"], role="page")
    d.block("req", 1, 0, "Request", ["points, noise,", "region, orders,", "delay, fixed roots"], role="gw")
    d.block("work", 2, 0, "Worker thread", ["fits off the", "message loop"], role="gw")
    d.block("reply", 3, 0, "Reply", ["table, the climb,", "the synthesized", "curve"], role="gw")
    d.block("show", 4, 0, "FRA page", ["overlay, table", "and map"], role="page")
    d.block("checks", 1, 1, "Checks", ["the gateway's", "C++ checks"], role="check")
    d.block("lin", 2, 1, "Linear algebra", ["bases, SVD,", "eigenvalues"], role="fit")
    d.block("nl", 3, 1, "Refinement", ["every fit: the", "noise's bias, the", "delay, fixed roots"], role="fit")
    d.link("page", "req", sa="r", sb="l")
    d.link("req", "work", sa="r", sb="l")
    d.link("work", "reply", sa="r", sb="l")
    d.link("reply", "show", sa="r", sb="l")
    d.link("work", "lin", sa="b", sb="t")
    d.link("lin", "nl", sa="r", sb="l")
    d.link("nl", "reply", sa="t", sb="b")
    d.link("checks", "lin", sa="r", sb="l", kind="control", label="tests")
    return d


def page_design():
    d = Diagram(cols=5, rows=2, verdict="Limited: no message and a small library for the eigenvalues, but the least "
                "squares written again and the fit for the page alone", verdict_kind="limited", **GRID)
    d.block("hist", 0, 0, "Measurements", ["kept in the", "browser"], role="page")
    d.block("script", 1, 0, "Fit script", ["in a Web Worker", "beside the", "page"], role="page")
    d.block("table", 2, 0, "Table", ["poles, zeros,", "gain, delay"], role="table")
    d.block("show", 3, 0, "Plots", ["overlay, table", "and map"], role="page")
    d.block("files", 4, 0, "Files", ["the model in", "the page's", "exports only"], role="limit")
    d.block("lin", 1, 1, "Linear algebra", ["a library, and", "least squares", "written again"], role="limit")
    d.block("checks", 2, 1, "Checks", ["in Node, apart", "from the", "gateway's"], role="limit")
    d.link("hist", "script", sa="r", sb="l")
    d.link("script", "table", sa="r", sb="l")
    d.link("table", "show", sa="r", sb="l")
    d.link("show", "files", sa="r", sb="l")
    d.link("script", "lin", sa="b", sb="t")
    d.link("checks", "table", sa="t", sb="b", kind="control", label="tests")
    return d


DIAGRAMS = {"framework_pzfit_procedure": procedure, "framework_pzfit_gateway": gateway_design,
            "framework_pzfit_page": page_design}


# ---- plots -------------------------------------------------------------------------------------------------------------
PLOT_COLORS = {"primary": "#385C9E", "neutral": "#4D4D4D", "warm_accent": "#9E403D", "cool_accent": "#477A57",
               "purple_accent": "#6B5B95", "grey_accent": "#6F6F6F", "annotation": "#767676", "text": "#272727",
               "axes": "#000000", "highlight": "#EED671"}


def configure_plot_style():
    plt.rcParams.update({
        "figure.facecolor": "#FFFFFF", "axes.facecolor": "#FFFFFF", "axes.edgecolor": PLOT_COLORS["axes"],
        "axes.labelcolor": PLOT_COLORS["text"], "text.color": PLOT_COLORS["text"],
        "xtick.color": PLOT_COLORS["axes"], "ytick.color": PLOT_COLORS["axes"],
        "font.family": "sans-serif", "font.sans-serif": ["Arial", "DejaVu Sans", "sans-serif"], "font.size": 8.0,
        "axes.labelsize": 8.0, "axes.titlesize": 8.0, "xtick.labelsize": 8.0, "ytick.labelsize": 8.0,
        "legend.fontsize": 8.0, "axes.linewidth": 0.8, "axes.spines.top": True, "axes.spines.right": True,
        "xtick.top": True, "ytick.right": True, "xtick.direction": "in", "ytick.direction": "in",
        "legend.frameon": False, "axes.grid": False, "text.usetex": False, "mathtext.fontset": "cm",
        "axes.formatter.use_mathtext": True, "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.facecolor": "white",
        "savefig.bbox": "tight",
    })


def create_figure_with_notes(panel_size=2.0, axes_size=(4.2, 3.24)):
    width, height = axes_size
    fig = plt.figure(figsize=(width + panel_size, height), constrained_layout=True)
    ax, notes_ax = fig.subplots(1, 2, width_ratios=[width, panel_size])
    notes_ax.axis("off")
    return fig, ax, notes_ax


def add_notes(ax, notes_ax, lines=()):
    style = dict(ha="left", va="top", linespacing=1.5)
    leg = notes_ax.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                          borderaxespad=0.0, borderpad=0.0)
    if lines:
        notes_ax.annotate("\n".join(lines), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10),
                          textcoords="offset points", **style)


def fmt_sci(val, precision=1):
    if val == 0 or not math.isfinite(val):
        return "0" if val == 0 else r"$\infty$"
    e = int(math.floor(math.log10(abs(val))))
    c = val / 10 ** e
    if abs(e) <= 2:
        return f"{val:.{max(0, precision - e)}f}" if e < 0 else f"{val:.{precision}f}"
    return rf"${c:.{precision}f} \times 10^{{{e}}}$"


def save_plot(fig, name):
    FIG.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / f"{name}.png", dpi=600)
    fig.savefig(LOCAL / f"{name}.pdf")
    plt.close(fig)


def hz_axis(ax, lo, hi, ticks):
    ax.set_xscale("log")
    ax.set_xlim(lo, hi)
    ax.xaxis.set_major_locator(FixedLocator(ticks))
    fmt = ScalarFormatter()
    fmt.set_scientific(False)
    ax.xaxis.set_major_formatter(fmt)
    ax.xaxis.set_minor_formatter(NullFormatter())


def cond_plot():
    configure_plot_style()
    rng = np.random.default_rng(pc.RNG_SEED)
    pc.case_a(rng)
    cb = pc.case_b(rng)
    orders = list(range(1, 21))
    conds = [pc.fit_levy_sk(cb["f"], cb["h"], cb["sig"], n, n, iters=1)["cond"] for n in orders]
    fig, ax, notes = create_figure_with_notes(panel_size=1.9)
    ax.semilogy(orders, conds, "o-", color=PLOT_COLORS["warm_accent"], linewidth=1.5, markersize=3.0,
                label="Monomials in $s/f_\\mathrm{s}$")
    ax.semilogy(orders, np.ones(len(orders)), color=PLOT_COLORS["primary"], linewidth=1.5,
                label="Orthonormal polynomials")
    eps_inv = 1.0 / np.finfo(float).eps
    ax.axhline(eps_inv, color=PLOT_COLORS["neutral"], linewidth=1.5, linestyle=(0, (5, 2)),
               label="$1/\\varepsilon$ of double precision")
    ax.set_xlim(0.5, 20.5)
    ax.set_ylim(0.3, 1e26)
    ax.xaxis.set_major_locator(FixedLocator([1, 4, 8, 12, 16, 20]))
    ax.yaxis.set_major_formatter(LogFormatterMathtext())
    ax.set_xlabel("Order, poles = zeros")
    ax.set_ylabel(r"Condition number, $\kappa$")
    add_notes(ax, notes, ["Levy's design matrix on case B's", "grid, 400 points from 50 Hz to",
                          "10 kHz; $f_\\mathrm{s}$ the geometric mean", "of the band's ends",
                          f"20/20: $\\kappa$ = {fmt_sci(conds[-1])}"])
    save_plot(fig, "framework_pzfit_cond")
    print(f"   cond at 10/10 {conds[9]:.2e}, 20/20 {conds[-1]:.2e}")


def twenty_plot():
    configure_plot_style()
    rng = np.random.default_rng(pc.RNG_SEED)
    pc.case_a(rng), pc.case_b(rng), pc.case_c(rng)
    ce = pc.case_e(rng)
    f, h, sig = ce["f"], ce["h"], ce["sig"]
    fits = {"orth": pc.fit_rfp(f, h, sig, 20, 19, iters=30), "mono": pc.fit_levy_sk(f, h, sig, 20, 19, iters=30)}
    fd = np.geomspace(20.0, 20000.0, 4000)
    fig, ax, notes = create_figure_with_notes(panel_size=2.1)
    ax.plot(f, 20 * np.log10(np.abs(h)), "o", markersize=1.6, color=PLOT_COLORS["grey_accent"],
            label="Measured, 800 points", zorder=1)
    ax.plot(fd, 20 * np.log10(np.abs(pc.eval_pz(fd, fits["mono"]["k"], fits["mono"]["zeros"],
                                                 fits["mono"]["poles"]))),
            color=PLOT_COLORS["warm_accent"], linewidth=1.5, linestyle=(0, (5, 2)), label="Monomials, reweighted",
            zorder=3)
    ax.plot(fd, 20 * np.log10(np.abs(pc.eval_pz(fd, fits["orth"]["k"], fits["orth"]["zeros"],
                                                 fits["orth"]["poles"]))),
            color=PLOT_COLORS["primary"], linewidth=1.5, label="Orthonormal, reweighted", zorder=2)
    hz_axis(ax, 20, 20000, [20, 100, 1000, 10000])
    ax.set_ylim(-75, 10)
    ax.set_xlabel(r"Frequency, $f$ (Hz)")
    ax.set_ylabel(r"Magnitude, $|H|$ (dB)")
    sm = {k: pc.summary(f, h, sig, v, ce["poles"]) for k, v in fits.items()}
    add_notes(ax, notes, ["Ten modes from 40 Hz to 12 kHz,", "20 poles and 19 zeros fitted;",
                          "noise 60 dB below the highest peak",
                          f"Orthonormal: $\\chi^2_\\nu$ = {sm['orth']['chi2']:.2f},",
                          f"modes within {fmt_sci(sm['orth']['worst_f'])} in frequency,",
                          f"{fmt_sci(sm['orth']['worst_q'])} in $Q$",
                          f"Monomials: $\\chi^2_\\nu$ = {fmt_sci(sm['mono']['chi2'])}"])
    save_plot(fig, "framework_pzfit_twenty")
    print(f"   orth chi2 {sm['orth']['chi2']:.3f}, mono chi2 {sm['mono']['chi2']:.3g}")


def climb_plot():
    configure_plot_style()
    rng = np.random.default_rng(pc.RNG_SEED)
    cases = [pc.case_a(rng), pc.case_b(rng), pc.case_c(rng), pc.case_e(rng)]
    fig, ax, notes = create_figure_with_notes(panel_size=2.1)
    styles = {"A": (PLOT_COLORS["primary"], "o"), "B": (PLOT_COLORS["warm_accent"], "s"),
              "C": (PLOT_COLORS["cool_accent"], "^"), "E": (PLOT_COLORS["purple_accent"], "D")}
    labels = {"A": "A: 3 poles, 1 zero", "B": "B: 10 poles, 9 zeros", "C": "C: 8 poles, no zero",
              "E": "E: 20 poles, 19 zeros"}
    finals = []
    for c in cases:
        f, h, sig = c["f"], c["h"], c["sig"]
        if c["delay"]:
            h = h * np.exp(2j * math.pi * f * c["delay"])
        seq, fit, (pp, zz), _ = pc.max_order(f, h, sig, 20, 20, pc.FITTERS["rfp-sk"], test="chi2")
        y = [10 * math.log10(s) for _, _, s in seq]
        col, mk = styles[c["name"]]
        ax.plot(range(1, len(y) + 1), y, marker=mk, markersize=3.0, linewidth=1.5, color=col, label=labels[c["name"]])
        finals.append(f"{c['name']}: {len(seq)} fits, ends at {pp}/{zz}")
    ax.axhline(0.0, color=PLOT_COLORS["neutral"], linewidth=1.5, linestyle=(0, (5, 2)), label="Good: at or below")
    ax.set_xlim(0, 23)
    ax.set_ylim(-10, 100)
    ax.set_xlabel("Fit number in the climb and the reduction")
    ax.set_ylabel(r"$\chi^2_\nu$ over its limit (dB)")
    add_notes(ax, notes, ["Orders (1,1), (2,2), ... until good,", "then one zero fewer at a time",
                          "while good; the limit is", r"$1 + 3\sqrt{2/\nu}$"] + finals)
    save_plot(fig, "framework_pzfit_climb")
    print("   " + "; ".join(finals))


def grid_plot():
    configure_plot_style()
    rng = np.random.default_rng(pc.RNG_SEED)
    pc.case_a(rng), pc.case_b(rng), pc.case_c(rng), pc.case_e(rng)
    res = []
    for refine in (False, True):
        c = pc.case_d(rng, refine)
        fit = pc.fit_rfp(c["f"], c["h"], c["sig"], 2, 0, iters=30)
        nl = pc.refine_nl(c["f"], c["h"], c["sig"], fit)
        res.append((c, nl))
    fd = np.geomspace(700.0, 1400.0, 6000)
    fig = plt.figure(figsize=(4.2 + 2.1, 3.24 + 1.3), constrained_layout=True)
    gs = fig.add_gridspec(2, 2, width_ratios=[4.2, 2.1], height_ratios=[3.24 - 0.3, 1.6])
    ax = fig.add_subplot(gs[0, 0])
    ax_err = fig.add_subplot(gs[1, 0], sharex=ax)
    notes = fig.add_subplot(gs[:, 1])
    notes.axis("off")
    true = pc.eval_pz(fd, 1000.0 ** 2, [], pc.pair(1000.0, 50.0))
    true_db = 20 * np.log10(np.abs(true))
    ax.plot(fd, true_db, color=PLOT_COLORS["grey_accent"], linewidth=1.5, label="Device")
    c0, n0 = res[0]
    c1, n1 = res[1]
    grid = set(float(x) for x in c0["f"])
    added = np.array([x for x in c1["f"] if not any(abs(x - g) <= 1e-9 * g for g in grid)])
    hh = {float(x): v for x, v in zip(c1["f"], c1["h"])}
    ax.plot(c0["f"], 20 * np.log10(np.abs(c0["h"])), "o", markersize=3.5, color=PLOT_COLORS["primary"],
            label="Grid, 20 points")
    ax.plot(added, [20 * math.log10(abs(hh[float(x)])) for x in added], "s", markersize=2.6, markerfacecolor="none",
            markeredgewidth=0.9, color=PLOT_COLORS["warm_accent"], label="Added by the refinement")
    fit0 = 20 * np.log10(np.abs(pc.eval_pz(fd, n0["k"], n0["zeros"], n0["poles"])))
    fit1 = 20 * np.log10(np.abs(pc.eval_pz(fd, n1["k"], n1["zeros"], n1["poles"])))
    ax.plot(fd, fit0, color=PLOT_COLORS["primary"], linewidth=1.5, linestyle=(0, (5, 2)), label="Fit of the grid")
    ax.plot(fd, fit1, color=PLOT_COLORS["warm_accent"], linewidth=1.5, linestyle=(0, (1.5, 1.5)),
            label="Fit with the refinement")
    ax_err.plot(fd, fit0 - true_db, color=PLOT_COLORS["primary"], linewidth=1.5, linestyle=(0, (5, 2)))
    ax_err.plot(fd, fit1 - true_db, color=PLOT_COLORS["warm_accent"], linewidth=1.5, linestyle=(0, (1.5, 1.5)))
    ax_err.axhline(0.0, color=PLOT_COLORS["grey_accent"], linewidth=0.8)
    hz_axis(ax_err, 700, 1400, [700, 800, 900, 1000, 1200, 1400])
    plt.setp(ax.get_xticklabels(), visible=False)
    ax.set_ylim(-5, 40)
    ax.set_ylabel(r"Magnitude, $|H|$ (dB)")
    ax_err.set_xlabel(r"Frequency, $f$ (Hz)")
    ax_err.set_ylabel("Fit minus\ndevice (dB)")
    lim = 1.15 * float(np.max(np.abs(fit0 - true_db)))
    ax_err.set_ylim(-lim, lim)
    f0a, qa = pc.natural([p for p in n0["poles"] if p.imag > 0][0])
    f0b, qb = pc.natural([p for p in n1["poles"] if p.imag > 0][0])
    leg = notes.legend(*ax.get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(0.0, 1.0),
                       borderaxespad=0.0, borderpad=0.0)
    lines = ["Low-pass, 1 kHz, $Q$ = 50; SNR 60 dB", "at the peak, the same noise at", "every point; 2 poles fitted",
             f"Grid: {f0a:.1f} Hz, $Q$ = {qa:.1f}", f"Refined, {len(c1['f'])} points: {f0b:.2f} Hz,",
             f"$Q$ = {qb:.2f}"]
    notes.annotate("\n".join(lines), xy=(0.0, 0.0), xycoords=leg, xytext=(0, -10), textcoords="offset points",
                   ha="left", va="top", linespacing=1.5)
    save_plot(fig, "framework_pzfit_grid")
    print(f"   grid f0 {f0a:.3f} Q {qa:.3f}; refined f0 {f0b:.3f} Q {qb:.3f}; worst fit errors "
          f"{np.max(np.abs(fit0 - true_db)):.3f} and {np.max(np.abs(fit1 - true_db)):.3f} dB")


PLOTS = {"framework_pzfit_cond": cond_plot, "framework_pzfit_twenty": twenty_plot,
         "framework_pzfit_climb": climb_plot, "framework_pzfit_grid": grid_plot}

if __name__ == "__main__":
    names = sys.argv[1:] or (list(DIAGRAMS) + list(PLOTS))
    for name in names:
        print(name)
        if name in DIAGRAMS:
            DIAGRAMS[name]().save(FIG / name)
            LOCAL.mkdir(parents=True, exist_ok=True)
            pdf = FIG / f"{name}.pdf"
            if pdf.exists():
                shutil.move(str(pdf), str(LOCAL / f"{name}.pdf"))
        else:
            PLOTS[name]()
