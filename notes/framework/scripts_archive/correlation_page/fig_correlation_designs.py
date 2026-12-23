"""Figures 425 to 427 of plan Section 145: three ways a correlation page of its own could get its correlations, as
flow diagrams (flow_style.py, its layout check passing; no numbers in them; PNG to ../../figures/ at 600 dpi, PDF to
../../research_records/correlation_page/local/):

  425  framework_corr_page_shared  from the main page's spectrum average, as the cross box's correlation is now
                                   (limited: its record, window, average and lags stay the spectrum's)
  426  framework_corr_page_own     an averager of its own in the engine's live analysis, a slot of its own (suggested)
  427  framework_corr_page_ring    in the gateway, from the input's ring, recomputed at each refresh (limited)

Run:  python fig_correlation_designs.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # flow_style.py, in the archive's top folder
import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

FIGURES = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "correlation_page" / "local"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "io": ("Input stream", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "worker": ("Engine, live analysis", COLORS["primary"], _tint(COLORS["primary"], 0.86), "-"),
    "gw": ("Gateway", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "page": ("A page", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "limit": ("Where the design is limited", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Samples or results",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Settings",) + flow_style.LINES["control"][1:]

GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=3, legend_ncol=2, top_extra=0.06)


def shared_design():
    d = Diagram(cols=5, rows=2, verdict="Limited: the correlations come from the main page's spectrum, whose "
                "record, average and lags they keep", verdict_kind="limited", **GRID)
    d.block("in", 0, 0, "Inputs", ["the stream's", "frames, every", "input"], role="io")
    d.block("seg", 1, 0, "Spectrum", ["segments with", "the main page's", "settings"], role="limit")
    d.block("avg", 2, 0, "Averages", ["the pair's", "products, each", "input's power"], role="worker")
    d.block("inv", 3, 0, "Inverse", ["transforms at", "each published", "spectrum"], role="worker")
    d.block("gw", 4, 0, "Peaks", ["found and", "sent with the", "correlations"], role="gw")
    d.block("main", 1, 1, "Main page", ["its FFT length,", "window and", "average"], role="page")
    d.block("page", 4, 1, "Correlation", ["page: the", "curves and", "their peaks"], role="page")
    d.link("in", "seg", sa="r", sb="l")
    d.link("main", "seg", sa="t", sb="b", kind="control", label="settings")
    d.link("seg", "avg", sa="r", sb="l")
    d.link("avg", "inv", sa="r", sb="l")
    d.link("inv", "gw", sa="r", sb="l")
    d.link("gw", "page", sa="b", sb="t")
    return d


def own_design():
    d = Diagram(cols=5, rows=2, verdict="Suggested: an averager of its own, the main page's spectrum untouched, "
                "at the cost of a slot, a command and the transforms", verdict_kind="good", **GRID)
    d.block("in", 0, 0, "Inputs", ["the stream's", "frames, the", "inputs chosen"], role="io")
    d.block("seg", 1, 0, "Own records", ["its own length", "and overlap,", "Hann window"], role="worker")
    d.block("avg", 2, 0, "Averages", ["each pair's", "products, each", "input's power"], role="worker")
    d.block("inv", 3, 0, "Slot", ["the correlations", "and autocor-", "relations"], role="worker")
    d.block("gw", 4, 0, "Peaks", ["found, traces,", "presets and", "the CSV"], role="gw")
    d.block("page", 4, 1, "Correlation", ["page: the", "curves and", "their peaks"], role="page")
    d.block("cmd", 1, 1, "Settings", ["record, average,", "inputs, pairs,", "form"], role="page")
    d.link("in", "seg", sa="r", sb="l")
    d.link("seg", "avg", sa="r", sb="l")
    d.link("avg", "inv", sa="r", sb="l")
    d.link("inv", "gw", sa="r", sb="l")
    d.link("gw", "page", sa="b", sb="t")
    d.link("page", "cmd", sa="l", sb="r", kind="control", label="the page's settings")
    d.link("cmd", "seg", sa="t", sb="b", kind="control", label="a command")
    return d


def ring_design():
    d = Diagram(cols=5, rows=2, verdict="Limited: no engine change, but the average is only what the ring holds, "
                "worked out again at each refresh by the gateway", verdict_kind="limited", **GRID)
    d.block("in", 0, 0, "Input ring", ["the stream's", "last seconds", "of frames"], role="io")
    d.block("read", 1, 0, "Read", ["the latest", "frames of the", "inputs chosen"], role="limit")
    d.block("fft", 2, 0, "Transforms", ["of every record,", "off the lock,", "each refresh"], role="limit")
    d.block("inv", 3, 0, "Correlations", ["and autocor-", "relations,", "averaged"], role="gw")
    d.block("gw", 4, 0, "Peaks", ["found and", "sent with the", "correlations"], role="gw")
    d.block("page", 4, 1, "Correlation", ["page: the", "curves and", "their peaks"], role="page")
    d.link("in", "read", sa="r", sb="l")
    d.link("read", "fft", sa="r", sb="l")
    d.link("fft", "inv", sa="r", sb="l")
    d.link("inv", "gw", sa="r", sb="l")
    d.link("gw", "page", sa="b", sb="t")
    d.link("page", "read", sa="l", sb="b", kind="control", label="a refresh")
    return d


DIAGRAMS = {"framework_corr_page_shared": shared_design, "framework_corr_page_own": own_design,
            "framework_corr_page_ring": ring_design}


def main():
    LOCAL.mkdir(parents=True, exist_ok=True)
    for name, make in DIAGRAMS.items():
        d = make()
        d.check()
        d.save(FIGURES / name)
        pdf = (FIGURES / name).with_suffix(".pdf")
        if pdf.exists():
            pdf.replace(LOCAL / pdf.name)
        print(f"written {name}.png")


if __name__ == "__main__":
    main()
