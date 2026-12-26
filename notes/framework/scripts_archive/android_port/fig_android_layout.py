"""Figure 471 of plan Section 159, framework_android_layout: the program on Android (a block diagram with
flow_style.py; the layout check must pass; no numbers in it). The pages, the gateway with the recorder and the
engine's computation carry over; the app's service around them, the engine's audio backend and, on the other way, a
USB driver of the program's own are new. The samples reach the USB interface either through Android's own stack
(AAudio, the audio server, the USB audio HAL and the kernel's snd-usb-audio) or through the USB host API with the
program's own driver. The PNG to ../../figures/, the PDF to ../../research_records/android_port/local/. No arguments.
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import flow_style  # noqa: E402
from flow_style import COLORS as FCOL, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "android_port" / "local"


def layout():
    flow_style.ROLES.clear()
    flow_style.ROLES.update({
        "page": ("The pages (their layout left out)", FCOL["purple_accent"], _tint(FCOL["purple_accent"], 0.88), "-"),
        "carry": ("Builds for Android as it is", FCOL["cool_accent"], _tint(FCOL["cool_accent"], 0.86), "-"),
        "new": ("New for Android", FCOL["primary"], _tint(FCOL["primary"], 0.88), "-"),
        "change": ("Android's stage that can change the samples", FCOL["warm_accent"],
                   _tint(FCOL["warm_accent"], 0.88), "--"),
        "system": ("Android's driver layers", FCOL["grey_accent"], _tint(FCOL["grey_accent"], 0.86), "-"),
        "hw": ("Sound-card hardware", FCOL["neutral"], "#FFFFFF", "-"),
    })
    flow_style.LINES["data"] = ("Samples or messages",) + flow_style.LINES["data"][1:]
    flow_style.LINES["optional"] = ("The other way: a USB driver of the program's own",) + \
        flow_style.LINES["optional"][1:]
    d = Diagram(cols=5, rows=4, cell_w=1.18, cell_h=0.74, gap_x=0.26, gap_y=0.44,
                verdict="The computation carries over; whether Android's audio server passes the samples "
                        "unchanged sets the effort",
                verdict_kind="open", legend_ncol=2, legend_rows=4, top_extra=0.06)
    d.block("pages", 0, 0, "The pages", ["browser or WebView,", "or on a computer"], role="page")
    d.block("gw", 0, 1, "Gateway, recorder", ["server, analyses", "and files"], role="carry")
    d.block("eng", 0, 2, "Engine", ["its computation"], role="carry")
    d.block("aaudio", 1, 2, "Audio backend", ["AAudio, behind", "audio.h"], role="new")
    d.block("own", 1, 3, "Own USB driver", ["UAC2 streaming", "through libusb"], role="new")
    d.block("server", 2, 2, "Audio server", ["can resample,", "mix or process"], role="change")
    d.block("hal", 3, 2, "USB audio HAL", ["and the kernel's", "snd-usb-audio"], role="system")
    d.block("usbfs", 2, 3, "USB host API", ["Android's audio driver", "let go of the interface"], role="system",
            colspan=2)
    d.block("dev", 4, 2, "USB interface", ["the E2x2: six in,", "six out"], role="hw", rowspan=2)

    E, O, H, U, V = (d.blocks[k] for k in ("eng", "own", "hal", "usbfs", "dev"))
    level = lambda b: (b.y + b.h / 2 - V.y) / V.h  # noqa: E731 - the device's side level with a block's middle
    d.link("pages", "gw", sa="b", sb="t", label="HTTP, WebSocket", label_side="right", both=True)
    d.link("gw", "eng", sa="b", sb="t", label="shared memory", label_side="right", both=True)
    d.link("eng", "aaudio", sa="r", sb="l", both=True)
    d.link("aaudio", "server", sa="r", sb="l", both=True)
    d.link("server", "hal", sa="r", sb="l", both=True)
    d.link("hal", "dev", sa="r", sb="l", fb=level(H), both=True)
    # the other way: from the engine's foot down through the gap left of the own driver
    x_gap = E.x + E.w + 0.13
    y_mid = O.y + O.h / 2
    d.link("eng", "own", sa="b", sb="l", fa=0.85, kind="optional", both=True,
           via=[(E.side("b", 0.85)[0], E.y - 0.20), (x_gap, E.y - 0.20), (x_gap, y_mid)])
    d.link("own", "usbfs", sa="r", sb="l", kind="optional", both=True)
    d.link("usbfs", "dev", sa="r", sb="l", fb=level(U), kind="optional", both=True)
    d.group(["gw", "eng", "aaudio", "own"], "The app's service (new)", color=FCOL["primary"], pad=0.09,
            label_pos="bottom")
    return d


def main():
    d = layout()
    LOCAL.mkdir(parents=True, exist_ok=True)
    d.legend()
    problems = d.check()
    for p in problems:
        print("   PROBLEM:", p)
    if problems:
        raise SystemExit(f"{len(problems)} layout problems")
    png = FIG / "framework_android_layout.png"
    d.fig.savefig(png, dpi=600)
    d.fig.savefig(LOCAL / "framework_android_layout.pdf")
    print(f"wrote {png} ({d.width:.2f} x {d.height:.2f} in) and its PDF in {LOCAL}")


if __name__ == "__main__":
    main()
