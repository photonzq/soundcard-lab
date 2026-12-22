"""Figures of plan Section 141: the cases for opening the page in a browser on Linux only when a desktop session can
show it.

  framework_launcher_browser_env: case A, the launcher's own environment (DISPLAY or WAYLAND_DISPLAY) decides.
  framework_launcher_browser_own_session: case B, logind's record of the launcher's own session decides (rejected:
      a program that the desktop starts through the user's service manager belongs to no session).
  framework_launcher_browser_desktop: case C, the user's active desktop session on the computer decides, and the
      page opens there through the desktop portal.

Diagrams with flow_style.py, whose layout check must pass. The PNG (600 dpi) goes to ../figures/ and the PDF with
editable text to ../research_records/launcher_browser/local/, which git does not keep.
Run:  python fig_launcher_browser.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

FIG = HERE.parents[1] / "figures"
LOCAL = HERE.parents[1] / "research_records" / "launcher_browser" / "local"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "launcher": ("Launcher", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "check": ("Test that decides", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "tool": ("Desktop tool or service", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "browser": ("Browser window", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "text": ("Line in the terminal", COLORS["grey_accent"], _tint(COLORS["grey_accent"], 0.86), "-"),
    "limit": ("Where the case fails", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Next step",) + flow_style.LINES["data"][1:]

GRID = dict(cell_w=1.10, cell_h=0.80, gap_x=0.34, gap_y=0.42, legend_rows=2, legend_ncol=3)
WIDE = dict(GRID, cell_w=1.22)  # four columns: room for WAYLAND_DISPLAY on one line


def save(d, name):
    d.legend()
    problems = d.check()
    for p in problems:
        print("   PROBLEM:", p)
    if problems:
        raise SystemExit(f"{name}: {len(problems)} layout problems")
    FIG.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    d.fig.savefig(FIG / f"{name}.png", dpi=600)
    d.fig.savefig(LOCAL / f"{name}.pdf")
    flow_style.plt.close(d.fig)
    print(f"{name}: saved")


def launcher(d):
    d.block("launcher", 0, 0, "Launcher", ["the gateway", "answers on", "its port"], role="launcher")


def env_case():
    d = Diagram(cols=4, rows=2, verdict="Case A, open: the launcher's own environment decides; elsewhere it prints "
                                        "the address", verdict_kind="open", **WIDE)
    launcher(d)
    d.block("env", 1, 0, "Its environment", ["DISPLAY or", "WAYLAND_DISPLAY", "set?"], role="check")
    d.block("xdg", 2, 0, "xdg-open", ["the default", "browser"], role="tool")
    d.block("browser", 3, 0, "Browser", ["on the screen", "it was started", "from"], role="browser")
    d.block("msg", 1, 1, "Terminal line", ["no desktop here:", "the page's", "address"], role="text")
    d.link("launcher", "env")
    d.link("env", "xdg", label="yes")
    d.link("xdg", "browser")
    d.link("env", "msg", sa="b", sb="t", label="no")
    save(d, "framework_launcher_browser_env")


def own_session_case():
    d = Diagram(cols=4, rows=2, verdict="Case B, rejected: programs the desktop starts through the service manager "
                                        "have no session", verdict_kind="bad", **dict(WIDE, legend_rows=3))
    launcher(d)
    d.block("own", 1, 0, "logind", ["the launcher's", "session a desktop", "one, active?"], role="check")
    d.block("xdg", 2, 0, "xdg-open", ["the default", "browser"], role="tool")
    d.block("browser", 3, 0, "Browser", ["on that", "session's", "screen"], role="browser")
    d.block("none", 1, 1, "No session", ["for programs the", "service manager", "starts"], role="limit")
    d.block("msg", 2, 1, "Terminal line", ["the page's", "address only"], role="text")
    d.link("launcher", "own")
    d.link("own", "xdg", label="yes")
    d.link("xdg", "browser")
    d.link("own", "none", sa="b", sb="t", label="none or tty")
    d.link("none", "msg")
    save(d, "framework_launcher_browser_own_session")


def desktop_case():
    d = Diagram(cols=5, rows=2, verdict="Case C, open: the user's desktop session on this computer decides, and the "
                                        "page opens on that screen", verdict_kind="open", **GRID)
    launcher(d)
    d.block("user", 1, 0, "logind", ["user's desktop", "session active", "and unlocked?"], role="check")
    d.block("disp", 2, 0, "Display server", ["Wayland socket", "or X display", "present?"], role="check")
    d.block("portal", 3, 0, "Desktop portal", ["OpenURI on the", "session bus"], role="tool")
    d.block("browser", 4, 0, "Browser", ["on this", "computer's own", "screen"], role="browser")
    d.block("msg", 1, 1, "Terminal line", ["no desktop to show it:", "the page's address"], role="text", colspan=2)
    d.link("launcher", "user")
    d.link("user", "disp", label="yes")
    d.link("disp", "portal", label="yes")
    d.link("portal", "browser")
    span = 2 * GRID["cell_w"] + GRID["gap_x"]  # the line spans two columns: arrows straight down from each test
    d.link("user", "msg", sa="b", sb="t", fb=GRID["cell_w"] / 2 / span, label="no")
    d.link("disp", "msg", sa="b", sb="t", fb=(1.5 * GRID["cell_w"] + GRID["gap_x"]) / span, label="no")
    save(d, "framework_launcher_browser_desktop")


if __name__ == "__main__":
    env_case()
    own_session_case()
    desktop_case()
