"""Figure 491 of plan Section 166: the licence texts' path, a proposal.

Today the computers' packages carry the licence texts in licenses/ beside web/, which no page shows, and the Android APK
carries none but the fonts' two files among the pages. In the proposal the texts stand in the pages' folder of every
package and of the app, put there by case A, B or C of Section 166.3; the gateway serves them under /static/licenses/
as it serves every file of the pages (server.cpp, static_handler), and a licences page opened from the Settings dialog
lists them. Uses flow_style.py, whose layout check must pass. The PNG (600 dpi) goes to notes/framework/figures, the
PDF to the ignored research_records/licences/local/.

Run:  python fig_licences.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402  (flow_style chose the Agg backend)

FW = HERE.parents[1]
FIG = FW / "figures"
LOCAL = FW / "research_records" / "licences" / "local"
NAME = "framework_licences_pages"


def main():
    flow_style.ROLES.clear()
    flow_style.ROLES.update({
        "asis": ("As it is today", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
        "new": ("Proposed", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
    })
    flow_style.LINES["data"] = ("Licence texts",) + flow_style.LINES["data"][1:]
    d = Diagram(cols=4, rows=2, cell_w=1.26, cell_h=0.86, gap_x=0.62, gap_y=0.42, top_extra=0.20,
                bottom_extra=0.20, legend_rows=1, legend_ncol=3,
                verdict="Open: the texts reach every package and the app; where they live, which list, "
                        "where shown",
                verdict_kind="open")
    d.block("texts", 0, 0, "Texts in the", ["repository: licenses/", "and its README, the", "vendored components'",
                                             "licences, the fonts'"], role="asis", rowspan=2)
    d.block("pkg", 1, 0, "Windows and Linux", ["packages: licenses/", "beside web/, which", "no page shows"], role="asis")
    d.block("apk", 2, 0, "The APK", ["the pages as assets;", "the fonts' licences", "only"], role="asis")
    d.block("web", 1, 1, "Texts with the pages", ["in every package", "and in the app,", "with an index"], role="new")
    d.block("gw", 2, 1, "Gateway", ["/static/licenses/", "in A and B, a route", "of its own in C"], role="asis")
    d.block("page", 3, 1, "Licences page", ["from the Settings", "dialog: the index,", "then each text"], role="new")
    tb = d.blocks["texts"]
    for key, label in (("pkg", "installed"), ("web", "A, B or C")):
        bb = d.blocks[key]
        d.link("texts", key, fa=(bb.y + bb.h / 2 - tb.y) / tb.h, label=label)
    d.link("web", "gw")
    d.link("gw", "page", label="fetched")
    d.legend()
    problems = d.check()
    for p in problems:
        print("   PROBLEM:", p)
    if problems:
        raise SystemExit(f"{NAME}: {len(problems)} layout problems")
    FIG.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    d.fig.savefig(FIG / f"{NAME}.png", dpi=600)
    d.fig.savefig(LOCAL / f"{NAME}.pdf")
    plt.close(d.fig)
    print(f"{NAME}: saved")


if __name__ == "__main__":
    main()
