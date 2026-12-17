"""Second change to ../lockin_temperature.py: the lag figure (the fit's rms residual and its coefficient against the
lag's time constant, how the lag is found), and the outputs that stay out of git: the PDFs and the printed output go to
research_records/lockin_stability/local/ (in .gitignore), the PNGs to figures/ for the note. Each replacement must
match once, so the script stops on the changed file; it is kept as the record of the change.

    python patch_lag_figure_and_outputs.py   (from this folder)
"""
from pathlib import Path

P = Path(__file__).resolve().parent.parent / "lockin_temperature.py"
s = P.read_text(encoding="utf-8")


def rep(old, new):
    global s
    if s.count(old) != 1:
        raise SystemExit(f"found {s.count(old)} times, expected once: {old[:70]!r}")
    s = s.replace(old, new)


rep('''LOCAL = RECORDS / "lockin_stability" / "local"
''', '''LOCAL = RECORDS / "lockin_stability" / "local"
PDF_DIR = LOCAL / "figures"  # the PDFs stay out of git (local/ is in .gitignore); only the note's PNGs go in
''')

rep('''    export(fig, f"framework_lockin_temp_xy_{suffix}")

    RECORDS.mkdir(parents=True, exist_ok=True)
    out = RECORDS / f"lockin_temperature_output_{suffix}.txt"
    out.write_text("\\n".join(OUT) + "\\n", encoding="utf-8")
    print(f"  wrote research_records/{out.name}")
''', '''    export(fig, f"framework_lockin_temp_xy_{suffix}")

    # ---- how the lag is found: the rms residual and the coefficient against tau
    fig = plt.figure(figsize=(4.2 + 2.2, 2 * 2.0), constrained_layout=True)
    gs = fig.add_gridspec(2, 2, width_ratios=[4.2, 2.2])
    ax_r = fig.add_subplot(gs[0, 0])
    ax_c = fig.add_subplot(gs[1, 0], sharex=ax_r)
    nax = fig.add_subplot(gs[:, 1])
    nax.axis("off")
    handles, hlabels = [], []
    for name, f in fits.items():
        _v, unit, color, kind_, _n = q[name]
        style = DASH if kind_ == "phase" else "-"
        taus = f["scan_tau"] / 60.0
        h, = ax_r.plot(taus, f["scan_rms"] / f["rms_drift"], color=color, lw=LW, linestyle=style)
        ax_r.plot([f["tau"] / 60.0], [f["rms"] / f["rms_drift"]], "o", color=color, ms=4)
        ax_c.plot(taus, f["scan_c"] / f["c"], color=color, lw=LW, linestyle=style)
        ax_c.plot([f["tau"] / 60.0], [1.0], "o", color=color, ms=4)
        handles.append(h)
        hlabels.append(name)
    ax_r.set_ylabel("rms residual / drift alone")
    ax_c.set_ylabel(r"$c(\\tau)\\,/\\,c(\\tau_\\mathrm{best})$")
    ax_c.set_xlabel(r"Time constant of the lag, $\\tau$ (min)")
    plt.setp(ax_r.get_xticklabels(), visible=False)
    add_notes(nax, handles, hlabels, [
        r"Each $\\tau$: Eq. (18) fitted by least squares,",
        r"drift $b$ and coefficient $c$ together;",
        r"dots: the $\\tau$ with the smallest rms.",
        "Phases dashed.",
        f"Logger interval {step_s / 60:g} min."])
    export(fig, f"framework_lockin_temp_lag_{suffix}")

    LOCAL.mkdir(parents=True, exist_ok=True)
    out = LOCAL / f"lockin_temperature_output_{suffix}.txt"
    out.write_text("\\n".join(OUT) + "\\n", encoding="utf-8")
    print(f"  wrote research_records/lockin_stability/local/{out.name} (kept out of git)")
''')

rep('''    fig.savefig(FIG / f"{stem}.png", dpi=600)
    fig.savefig(FIG / f"{stem}.pdf")
    plt.close(fig)
    say(f"  wrote figures/{stem}.png and .pdf")''', '''    PDF_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG / f"{stem}.png", dpi=600)
    fig.savefig(PDF_DIR / f"{stem}.pdf")
    plt.close(fig)
    say(f"  wrote figures/{stem}.png, and the PDF in research_records/lockin_stability/local/figures/")''')

rep('''Figures (the plotting note's style; 600 dpi PNG and PDF in ../figures/):''',
    '''Figures (the plotting note's style): a 600 dpi PNG in ../figures/, for the note, and a PDF with editable text in
../research_records/lockin_stability/local/figures/, which .gitignore keeps out of the repository:''')

rep('''      the fitted coefficient dashed.
The printed output is also written to ../research_records/lockin_temperature_output_<suffix>.txt.''',
    '''      the fitted coefficient dashed;
  framework_lockin_temp_lag_<suffix>: how the lag is found: for every tau of the scan, the fit's rms residual
      relative to the drift alone, and its coefficient c relative to c at the best tau.
The printed output is also written to ../research_records/lockin_stability/local/lockin_temperature_output_<suffix>.txt
(kept out of git with the records).''')

P.write_text(s, encoding="utf-8")
print("patched", P.name)
