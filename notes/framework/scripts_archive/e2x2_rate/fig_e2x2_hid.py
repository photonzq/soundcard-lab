"""Figure of the plan's section on the E2x2's front panel over its vendor HID channel (framework_plan.md, Section 66).

A flow diagram with flow_style.py (the layout check must pass; no numbers in the diagram):
  framework_e2x2_hid: the front panel's MON buttons and mix knob (INPUT and PLAYBACK) reach the host as frames on the HID
    interface, through the operating system's own HID driver; a reader in the gateway (proposed, not built) would turn
    them into the pages' controls, and write the MON register to light the MON lamp; the device's mixer decides
    whether MON and the knob reach the line outputs; the DFU interface, phantom power and the store to flash are never
    sent.

Run:  python fig_e2x2_hid.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "hw": ("The interface's own hardware and firmware", COLORS["neutral"], "#FFFFFF", "-"),
    "os": ("The operating system's HID driver", COLORS["grey_accent"], _tint(COLORS["grey_accent"], 0.86), "-"),
    "prog": ("The program, proposed and not built", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88),
             "--"),
    "never": ("Never sent by the program", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "-"),
})
flow_style.LINES["data"] = ("Frames and their meaning",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Settings written by the host",) + flow_style.LINES["control"][1:]
GRID = dict(cell_w=1.32, cell_h=0.9, gap_x=0.95, gap_y=0.72, legend_rows=3, legend_ncol=2, top_extra=0.06)


def hid_path():
    d = Diagram(cols=4, rows=2, verdict="Open: the user chooses which front-panel controls the program takes",
                verdict_kind="open", **GRID)
    d.block("panel", 0, 0, "Front panel", ["MON buttons", "and lamps,", "the mix knob"], role="hw")
    d.block("hid", 1, 0, "HID interface", ["frames in", "both directions"], role="hw")
    d.block("os", 2, 0, "HID driver", ["hidraw on Linux,", "the HID class", "on Windows"], role="os")
    d.block("gw", 3, 0, "Gateway reader", ["frames to", "controls"], role="prog")
    d.block("mixer", 1, 1, "Device mixer", ["output source,", "monitor mix,", "loopback"], role="hw")
    d.block("never", 0, 1, "Never sent", ["firmware update,", "phantom power,", "store to flash"], role="never")
    d.block("pages", 3, 1, "Pages", ["start and stop,", "a level,", "the lamp's meaning"], role="prog")
    d.link("panel", "hid", label="press, turn")
    d.link("hid", "os")
    d.link("os", "gw")
    d.link("gw", "pages", sa="b", sb="t", fa=0.35, fb=0.35, label="events", label_side="left")
    d.link("pages", "gw", sa="t", sb="b", fa=0.65, fb=0.65, kind="control", label="lamp", label_side="right")
    a, b = d.blocks["gw"].side("b", 0.12), d.blocks["hid"].side("b", 0.85)
    d.link("gw", "hid", sa="b", sb="b", fa=0.12, fb=0.85, kind="control", label="MON register",
           via=[(a[0], a[1] - 0.3), (b[0], b[1] - 0.3)], label_side="below")
    d.link("hid", "mixer", sa="b", sb="t", fa=0.35, fb=0.35, label="routing", label_side="left")
    return d


if __name__ == "__main__":
    problems = hid_path().save(FIG / "framework_e2x2_hid")
    print("saved framework_e2x2_hid problems:", len(problems))
