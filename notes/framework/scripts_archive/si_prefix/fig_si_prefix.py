"""Figure 499 of plan Section 174, framework_si_prefix: the SI prefixes typed or pasted into a frequency or level field
(a flow diagram with flow_style.py; the layout check must pass; no numbers in it). units.js keeps the prefix's letter
out of a marked number field and writes the number times the prefix into it with an input event; the browser's own
change on Enter or on leaving the field commits it (a change from units.js on focusout where a browser fires none);
the page checks the number against its limits and sends it as a plain number. A program sends plain numbers too:
the gateway reads a JSON number or a string of exactly one number, so a prefixed text is no number to it. The PNG to
../../figures/, the PDF to ../../research_records/waterfall_webgl/local/ (ignored, as Figure 494's). No arguments.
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
        "user": ("What the user does", FCOL["neutral"], "#FFFFFF", "-"),
        "page": ("The page's script", FCOL["purple_accent"], _tint(FCOL["purple_accent"], 0.88), "-"),
        "browser": ("The browser's own", FCOL["teal_accent"], _tint(FCOL["teal_accent"], 0.86), "-"),
        "gateway": ("The gateway", FCOL["primary"], _tint(FCOL["primary"], 0.88), "-"),
        "program": ("A program: plain numbers only", FCOL["brown_accent"], _tint(FCOL["brown_accent"], 0.86), "-"),
    })
    flow_style.LINES["data"] = ("The number",) + flow_style.LINES["data"][1:]
    flow_style.LINES["optional"] = ("Only where the browser fires no change",) + flow_style.LINES["optional"][1:]
    d = Diagram(cols=5, rows=3,
                verdict="The page converts the prefix; its commit, its checks and every command stay as they were",
                verdict_kind="good", legend_ncol=3, cell_w=1.16, cell_h=0.80, gap_x=0.30, gap_y=0.40,
                legend_rows=3, top_extra=0.06)
    d.block("key", 0, 0, "A key", ["M, k, m, u or n", "in a marked", "number field"], role="user")
    d.block("paste", 0, 1, "A paste", ["one number with", "one prefix after it"], role="user")
    d.block("conv", 1, 0, "units.js", ["keeps the letter out,", "writes the number", "times the prefix"],
            role="page")
    d.block("field", 2, 0, "The field", ["shows a plain", "number; an input", "event"], role="page")
    d.block("commit", 3, 0, "The commit", ["Enter or leaving", "the field: the", "browser's change"], role="browser")
    d.block("fallback", 3, 1, "The fallback", ["a change from", "units.js on focusout"], role="page")
    d.block("check", 4, 0, "The page's check", ["limits, then its", "message"], role="page")
    d.block("gw", 4, 1, "The gateway", ["a JSON number, or", "a string of one", "number"], role="gateway")
    d.block("prog", 4, 2, "A program", ["REST or the", "WebSocket: a prefix", "is no number"], role="program")
    d.link("key", "conv", sa="r", sb="l")
    d.link("paste", "conv", sa="r", sb="b")
    d.link("conv", "field", sa="r", sb="l")
    d.link("field", "commit", sa="r", sb="l")
    d.link("fallback", "commit", sa="t", sb="b", kind="optional")
    d.link("commit", "check", sa="r", sb="l")
    d.link("check", "gw", sa="b", sb="t")
    d.link("prog", "gw", sa="t", sb="b")
    return d


def main():
    LOCAL.mkdir(parents=True, exist_ok=True)
    name = "framework_si_prefix"
    flow().save(LOCAL / name)
    png = LOCAL / (name + ".png")
    (FIG / (name + ".png")).write_bytes(png.read_bytes())
    png.unlink()
    print("wrote", name)


if __name__ == "__main__":
    main()
