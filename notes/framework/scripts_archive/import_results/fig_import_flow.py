"""Figure 493 of plan Section 169, framework_import_flow: where an imported FRD, CSV or ZMA file would go (a flow diagram
with flow_style.py; the layout check must pass; no numbers in it). An FRD or CSV file is read in the FRA page, becomes
an entry of the page's own measurement history holding H1's gain and phase as the old Store's entry does, and from
there the page's overlay, reference, 1k Norm and Save take it as they are, while the curve fit, the time response and
the minimum phase send the response itself to the gateway as they do now. A ZMA file has two ways, either or both: an
overlay in the Impedance page, or the device's result in the gateway, from which the T/S parameters and the files
follow as for a sweep. The PNG to ../../figures/, the PDF to ../../research_records/waterfall_webgl/local/ (ignored).
No arguments.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import flow_style  # noqa: E402
from flow_style import COLORS as FCOL, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "waterfall_webgl" / "local"


def flow():
    flow_style.ROLES.clear()
    flow_style.ROLES.update({
        "file": ("A file the user picks", FCOL["neutral"], "#FFFFFF", "-"),
        "page": ("The page's script, in the browser", FCOL["purple_accent"], _tint(FCOL["purple_accent"], 0.88), "-"),
        "gateway": ("The gateway", FCOL["teal_accent"], _tint(FCOL["teal_accent"], 0.86), "-"),
    })
    flow_style.LINES["data"] = ("The response, as numbers",) + flow_style.LINES["data"][1:]
    flow_style.LINES["optional"] = ("A ZMA file's two ways, either or both",) + flow_style.LINES["optional"][1:]
    d = Diagram(cols=4, rows=3,
                verdict="The FRA history needs a reader in the page; a ZMA file needs a choice of where it lives",
                verdict_kind="open", legend_ncol=2, cell_w=1.30, cell_h=0.84, gap_x=0.42, gap_y=0.44,
                legend_rows=3, top_extra=0.06)
    d.block("frd", 0, 0, "An FRD or CSV file", ["frequency, dB", "and phase"], role="file")
    d.block("reader", 1, 0, "A reader", ["sorted, checked,", "phase unwrapped"], role="page")
    d.block("entry", 2, 0, "A history entry", ["H1's gain and phase,", "as the old Store's"], role="page")
    d.block("uses", 3, 0, "Overlay, Ref, Norm", ["and Save, in", "the page as now"], role="page")
    d.block("gw1", 3, 1, "Fit, time response", ["and minimum phase,", "the response sent", "as now"],
            role="gateway")
    d.block("z1", 1, 1, "An overlay", ["|Z|, phase, Nyquist;", "no T/S parameters"], role="page")
    d.block("zma", 0, 2, "A ZMA file", ["frequency, |Z|", "and phase"], role="file")
    d.block("z2", 1, 2, "The device's result", ["a new action,", "like set_import"], role="gateway")
    d.block("ts", 2, 2, "T/S and the files", ["CSV, ZMA, Files,", "as for a sweep"], role="gateway")
    E, G, Z, O = (d.blocks[k] for k in ("entry", "gw1", "zma", "z1"))
    d.link("frd", "reader", sa="r", sb="l")
    d.link("reader", "entry", sa="r", sb="l")
    d.link("entry", "uses", sa="r", sb="l")
    d.link("entry", "gw1", sa="b", sb="l", via=[(E.side("b")[0], G.side("l")[1])])
    d.link("zma", "z1", sa="t", sb="l", kind="optional", via=[(Z.side("t")[0], O.side("l")[1])])
    d.link("zma", "z2", sa="r", sb="l", kind="optional")
    d.link("z2", "ts", sa="r", sb="l")
    return d


def main():
    LOCAL.mkdir(parents=True, exist_ok=True)
    name = "framework_import_flow"
    flow().save(LOCAL / name)
    png = LOCAL / (name + ".png")
    (FIG / (name + ".png")).write_bytes(png.read_bytes())
    png.unlink()
    print("wrote", name)


if __name__ == "__main__":
    main()
