"""Figures 17 to 24 of the frame-drops note (e2x2_frame_drops.md, Section 13): the routes by which a Windows program
could drive the E2x2's two USB streams itself, or have a driver drive them as Linux's playback-first flag does, one
flow diagram per route with its verdict.

  framework_e2x2_route_winusb      the engine on WinUSB (rejected: no size per playback packet)
  framework_e2x2_route_libusbk     the engine on libusbK through libusb (limited)
  framework_e2x2_route_usbdk       the engine on UsbDk through libusb (limited)
  framework_e2x2_route_own_asio    an ASIO driver of our own on libusbK (limited)
  framework_e2x2_route_wrapper     ASIO4ALL or FlexASIO above Topping's driver (rejected)
  framework_e2x2_route_inbox       Windows' own USB Audio 2.0 class driver (rejected)
  framework_e2x2_route_lowlatency  Microsoft's coming low-latency class driver (open)
  framework_e2x2_route_buffer      Topping's driver with a larger buffer (open)

Diagrams with ../flow_style.py, whose layout check must pass before a file is written. The images carry no section,
equation or figure numbers; the captions give them. Outputs: the 600 dpi PNGs in ../../figures/, which the note
embeds, and the PDFs in ../../research_records/e2x2_link/slip_test/local/figures/, which .gitignore keeps out of
the repository; with --preview, quarter-size copies for viewing go to the folder given.

    python fig_windows_driver_routes.py [--preview DIR]"""
import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

FW = HERE.parents[1]
FIG = FW / "figures"
LOCAL = FW / "research_records" / "e2x2_link" / "slip_test" / "local" / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "prog": ("Measurement program", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "user": ("User-mode code loaded by the program", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "winapi": ("Windows audio interface", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "vendor": ("Topping's driver and its panel", COLORS["teal_accent"], _tint(COLORS["teal_accent"], 0.86), "-"),
    "msft": ("Microsoft's driver or tool", COLORS["grey_accent"], _tint(COLORS["grey_accent"], 0.86), "-"),
    "generic": ("Generic USB driver in the kernel", COLORS["brown_accent"], _tint(COLORS["brown_accent"], 0.86),
                "-"),
    "limit": ("The step that limits the route", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
    "hw": ("The E2x2, over USB", COLORS["neutral"], "#FFFFFF", "-"),
})
flow_style.LINES["data"] = ("Playback and capture samples",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Settings or a choice of driver",) + flow_style.LINES["control"][1:]

ROW = dict(cell_w=1.16, cell_h=0.92, gap_x=0.30, gap_y=0.42, legend_ncol=2, top_extra=0.06)


def grid(entries, **kw):
    """The row's grid with room for a legend of two columns holding `entries` roles and line kinds."""
    return dict(ROW, legend_rows=(entries + 1) // 2, **kw)


def chain(d, keys):
    """Double-headed data arrows along a row: the playback goes right, the capture comes back."""
    for a, b in zip(keys[:-1], keys[1:]):
        d.link(a, b, both=True)


def e2x2(d, col, row=0):
    return d.block("dev", col, row, "E2x2", ["implicit", "feedback only"], role="hw")


def winusb():
    d = Diagram(cols=4, rows=1, verdict="Rejected: WinUSB fills each playback packet to the maximum, "
                "so the capture's sizes cannot be copied", verdict_kind="bad", **grid(5))
    d.block("prog", 0, 0, "Engine", ["USB backend:", "start, queue,", "packet sizes"], role="prog")
    d.block("lib", 1, 0, "winusb.dll", ["isochronous", "calls without a", "size per packet"], role="user")
    d.block("drv", 2, 0, "WinUSB driver", ["fills every", "packet to the", "endpoint's limit"], role="limit")
    e2x2(d, 3)
    chain(d, ["prog", "lib", "drv", "dev"])
    return d


def libusbk():
    d = Diagram(cols=4, rows=1, verdict="Limited: the engine can start and size both streams as Linux does, "
                "but the E2x2 leaves Windows audio", verdict_kind="limited", **grid(5))
    d.block("prog", 0, 0, "Engine", ["USB backend:", "one start frame,", "playback ahead"], role="prog")
    d.block("lib", 1, 0, "libusb", ["library in", "the program"], role="user")
    d.block("drv", 2, 0, "libusbK driver", ["bound to the", "audio function,", "size per packet"],
            role="generic")
    e2x2(d, 3)
    chain(d, ["prog", "lib", "drv", "dev"])
    return d


def usbdk():
    d = Diagram(cols=4, rows=2, verdict="Limited: no driver is swapped, the E2x2 is borrowed while the engine "
                "runs, but UsbDk is no longer released", verdict_kind="limited", **grid(7))
    d.block("prog", 0, 0, "Engine", ["USB backend:", "one start frame,", "playback ahead"], role="prog")
    d.block("lib", 1, 0, "libusb", ["with its UsbDk", "backend"], role="user")
    d.block("drv", 2, 0, "UsbDk filter", ["takes the device", "from its driver", "while held"], role="generic")
    e2x2(d, 3)
    d.block("top", 2, 1, "Topping's driver", ["gets the device", "back afterwards"], role="vendor")
    chain(d, ["prog", "lib", "drv", "dev"])
    d.link("drv", "top", sa="b", sb="t", kind="control", both=True)
    return d


def own_asio():
    d = Diagram(cols=4, rows=1, verdict="Limited: an ASIO driver of our own serves any ASIO program, "
                "at the cost of a driver to keep", verdict_kind="limited", **grid(5))
    d.block("prog", 0, 0, "Engine or", ["any other", "ASIO program"], role="prog")
    d.block("asio", 1, 0, "ASIO driver", ["of our own:", "one start frame,", "playback ahead"], role="user")
    d.block("drv", 2, 0, "libusbK driver", ["bound to the", "audio function,", "size per packet"],
            role="generic")
    e2x2(d, 3)
    chain(d, ["prog", "asio", "drv", "dev"])
    return d


def wrapper():
    d = Diagram(cols=5, rows=1, verdict="Rejected: a universal ASIO driver sits above Topping's driver "
                "and never reaches the USB streams", verdict_kind="bad",
                **grid(6, cell_w=1.06, gap_x=0.26))
    d.block("prog", 0, 0, "Engine", ["as an ASIO", "host"], role="prog")
    d.block("wrap", 1, 0, "ASIO4ALL", ["or FlexASIO:", "a DLL in the", "program"], role="user")
    d.block("win", 2, 0, "Windows audio", ["kernel", "streaming or", "WASAPI"], role="winapi")
    d.block("top", 3, 0, "Topping's driver", ["starts and", "queues the", "USB streams"], role="limit")
    e2x2(d, 4)
    chain(d, ["prog", "wrap", "win", "top", "dev"])
    return d


def inbox():
    d = Diagram(cols=4, rows=1, verdict="Rejected: Windows' own class driver supports explicit feedback only, "
                "and the E2x2 has none", verdict_kind="bad", **grid(5))
    d.block("prog", 0, 0, "Engine", ["as a WASAPI", "program"], role="prog")
    d.block("api", 1, 0, "WASAPI", ["shared or", "exclusive"], role="winapi")
    d.block("drv", 2, 0, "Windows' class", ["driver: needs a", "feedback", "endpoint"], role="limit")
    e2x2(d, 3)
    chain(d, ["prog", "api", "drv", "dev"])
    return d


def lowlatency():
    d = Diagram(cols=4, rows=2, verdict="Open: Microsoft's coming class driver starts both streams in one frame "
                "and queues ahead; not released yet", verdict_kind="open", **grid(6))
    d.block("prog", 0, 0, "Engine", ["as an ASIO or", "WASAPI program"], role="prog")
    d.block("api", 1, 0, "ASIO or WASAPI", ["the driver's", "own ASIO part"], role="winapi")
    d.block("drv", 2, 0, "Low-latency", ["class driver:", "one start frame,", "playback ahead"], role="msft")
    e2x2(d, 3)
    d.block("sel", 2, 1, "Driver selector", ["puts the driver", "on one device"], role="msft")
    chain(d, ["prog", "api", "drv", "dev"])
    d.link("sel", "drv", sa="t", sb="b", kind="control")
    return d


def buffer():
    d = Diagram(cols=4, rows=2, verdict="Open: Topping's driver sizes its queue from the buffer setting; "
                "a test with a larger buffer decides", verdict_kind="open", **grid(6))
    d.block("prog", 0, 0, "Engine", ["as an ASIO or", "WASAPI program"], role="prog")
    d.block("api", 1, 0, "ASIO or WASAPI", ["Topping's", "ASIO part or", "Windows audio"], role="winapi")
    d.block("drv", 2, 0, "Topping's driver", ["queue from the", "buffer setting,", "start unpublished"],
            role="vendor")
    e2x2(d, 3)
    d.block("panel", 2, 1, "Control panel", ["buffer size", "and safe mode"], role="vendor")
    chain(d, ["prog", "api", "drv", "dev"])
    d.link("panel", "drv", sa="t", sb="b", kind="control")
    return d


DIAGRAMS = {
    "framework_e2x2_route_winusb": winusb,
    "framework_e2x2_route_libusbk": libusbk,
    "framework_e2x2_route_usbdk": usbdk,
    "framework_e2x2_route_own_asio": own_asio,
    "framework_e2x2_route_wrapper": wrapper,
    "framework_e2x2_route_inbox": inbox,
    "framework_e2x2_route_lowlatency": lowlatency,
    "framework_e2x2_route_buffer": buffer,
}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--preview", type=Path, help="folder for quarter-size copies of the PNGs")
    args = ap.parse_args()
    FIG.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    failed = 0
    for name, make in DIAGRAMS.items():
        d = make()
        d.legend()
        problems = d.check()
        for p in problems:
            print(f"   PROBLEM in {name}: {p}")
        if problems:
            failed += 1
            flow_style.plt.close(d.fig)
            continue
        png = FIG / f"{name}.png"
        d.fig.savefig(png, dpi=600)
        d.fig.savefig(LOCAL / f"{name}.pdf")
        flow_style.plt.close(d.fig)
        print(f"wrote {png.name} ({d.width:.2f} x {d.height:.2f} in) and its PDF")
        if args.preview:
            args.preview.mkdir(parents=True, exist_ok=True)
            flow_style.preview(png, args.preview / f"{name}_q.png", scale=0.25)
    if failed:
        raise SystemExit(f"{failed} diagram(s) failed the layout check; nothing written for them")


if __name__ == "__main__":
    main()
