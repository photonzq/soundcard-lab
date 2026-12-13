"""Screenshots of the low-hanging additions while they measure (framework_plan.md, Section 51), for a review by eye.

It reuses ui_audit_render/render_active.py's start-up and tab helpers: the engine (both streams shared) and the gateway
of this checkout, the pages in a headless Microsoft Edge with a fresh profile. The tone (the main page's default,
1 kHz at -20 dBFS) goes from the computer's output to its input through the air.

- Main page: the band power box (900 Hz to 1.1 kHz), Leave out clipped FFT frames, the cross box's correlation and then
  its phase transform (the side panel scrolled to the boxes), the spectrogram's slices with the pointer on the spectrogram and then a held point, the
  measurements with the pulse rows.
- FRA page: a stepped sine of 12 points, Store, a second run; Overlay, Difference and limit lines on the magnitude;
  the Nyquist and the Nichols plots.
- Both pages again at 1100 x 760.
At the end the tone is switched off and the settings this run changed in the gateway (the cross form, the clipped
frames) are set back; the engine and gateway it started are stopped.

    python render_low_hanging.py --engine <engine.exe> --gateway <gateway.exe> --out <folder> [--port 8791]
"""
import asyncio
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "ui_audit_render"))
import render_active as ra  # noqa: E402

WIDE, NARROW = ra.WIDE, ra.NARROW
LIMITS = "frequency,upper,lower\\n20,10,-40\\n200,10,-40\\n2000,5,-30\\n20000,5,-30\\n"


async def mouse(t, x, y, kind="mouseMoved"):
    await t.cdp.call("Input.dispatchMouseEvent", type=kind, x=x, y=y, button="left" if kind != "mouseMoved" else "none",
                     clickCount=1 if kind != "mouseMoved" else 0)


async def centre(t, el_id, fx=0.5, fy=0.5):
    r = await t.js(f"(() => {{ const r = document.getElementById({el_id!r}).getBoundingClientRect();"
                   f" return [r.left + {fx} * r.width, r.top + {fy} * r.height]; }})()")
    return r


async def scroll_to(t, el_id):
    """The side panel scrolled so that the element is at its top (the panel scrolls on its own)."""
    await t.js(f"(() => {{ const e = document.getElementById({el_id!r}); if (e) e.scrollIntoView({{block: 'start'}});"
               f" return !!e; }})()")
    await asyncio.sleep(0.3)


async def open_box(t, el_id):
    await t.js(f"(() => {{ const d = document.getElementById({el_id!r}); if (d) d.open = true; return !!d; }})()")


async def run(args):
    out = Path(args.out)
    async with ra.ClientSession() as http:
        await ra.prc.wait_for_page(http, f"http://127.0.0.1:{args.port}/")
        T = lambda: ra.Tab(http, args.port, out)  # noqa: E731

        print("main page: band power, clipped frames, correlation, slices, pulse rows")
        t = await T().open("/", WIDE)
        for box in ("band-box", "avg-box", "cross-box", "fold-measure", "fold-spectrogram"):
            await open_box(t, box)
        await t.set("band-on", True)
        await t.set("band-lo", 900)
        await t.set("band-hi", 1100)
        await t.set("avg", "linear:count")
        await t.set("avg-count", 20)
        await t.set("avg-reject", True)
        await t.set("cross", "correlation")
        await t.click("tone-toggle")
        await asyncio.sleep(5)
        await scroll_to(t, "avg-box")
        await t.shot("main_band_corr")
        await scroll_to(t, "cross-box")
        await t.shot("main_corr_box")
        await t.set("cross", "correlation_phat")
        await asyncio.sleep(4)
        await t.shot("main_corr_phat")
        await scroll_to(t, "fold-measure")
        await t.shot("main_measurements")
        await t.set("sg-slices", True)
        await asyncio.sleep(2)
        x, y = await centre(t, "spectrogram", 0.3, 0.3)
        await mouse(t, x, y)
        await asyncio.sleep(1)
        await t.shot("main_slices_hover")
        await mouse(t, x, y, "mousePressed")
        await mouse(t, x, y, "mouseReleased")
        await mouse(t, x + 200, y + 80)
        await asyncio.sleep(1.5)
        await t.shot("main_slices_held")
        await t.close()

        print("FRA: a stepped sine stored, a second run compared, limits, Nyquist and Nichols")
        t = await T().open("/fra", WIDE)
        await t.set("fra-points", 12)
        await t.click("fra-start")
        await t.until("!document.getElementById('fra-start').disabled", 60, "first stepped sine done")
        await asyncio.sleep(1)
        await t.click("fra-store")
        await t.click("fra-start")
        await t.until("!document.getElementById('fra-start').disabled", 60, "second stepped sine done")
        await asyncio.sleep(1)
        await t.js(f'applyLimits(parseLimits("{LIMITS}"), "mask.csv")')
        await asyncio.sleep(0.5)
        await t.shot("fra_overlay_limits", full=True)
        await t.set("fra-compare", "difference")
        await asyncio.sleep(0.5)
        await t.shot("fra_difference", full=True)
        await t.set("fra-compare", "overlay")
        await t.set("fra-loop", "nyquist")
        await asyncio.sleep(1)
        x, y = await centre(t, "fra-polar", 0.5, 0.5)
        await mouse(t, x, y)
        await asyncio.sleep(0.5)
        await t.shot("fra_nyquist", full=True)
        await t.set("fra-loop", "nichols")
        await asyncio.sleep(1)
        await t.shot("fra_nichols", full=True)
        await t.close()

        print("both pages at 1100 x 760")
        t = await T().open("/", NARROW)
        await open_box(t, "band-box")
        await open_box(t, "cross-box")
        await asyncio.sleep(2)
        await scroll_to(t, "avg-box")
        await t.shot("main_1100")
        await t.close()
        t = await T().open("/fra", NARROW)
        await asyncio.sleep(1)
        await t.shot("fra_1100", full=True)
        await t.close()

        print("setting back: the tone off, the cross form off, the clipped frames kept")
        t = await T().open("/", WIDE)
        await t.click("tone-toggle")
        await t.set("cross", "off")
        await t.set("avg-reject", False)
        await t.set("avg", "none:unbounded")
        await asyncio.sleep(1)
        await t.close()


if __name__ == "__main__":
    ra.run = run
    ra.CDP = 9347  # Edge's debugging port: one of its own, as other renders may hold render_active.py's 9312
    sys.exit(ra.main())
