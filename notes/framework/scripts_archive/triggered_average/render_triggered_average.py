"""Screenshots of the main page with the triggered averages running (framework_plan.md, Section 52), for a review by
eye.

It reuses ui_audit_render/render_active.py's start-up and tab helpers: the engine (both streams shared) and the gateway
of this checkout, the page in a headless Microsoft Edge with a fresh profile on a debugging port of its own (9347). The
tone (the main page's default, 1 kHz at -20 dBFS) goes from the computer's output to its input through the air.

- The scope triggered (Normal, rising edge), the Averaging set to Linear, 64 triggers: the scope's side panel, the
  heading's count while it runs and once complete, with the measurements.
- The spectrum triggered with the vector average of 64 frames, against the power average of 64: the spectrum and the
  Averaging box.
- The same at 1100 x 760.
At the end the tone, the scope's average, the vector mode and Trigger with scope are set back; the engine and gateway
it started are stopped, and so is every Edge process of its profile (render_active.py stops only the first).

    python render_triggered_average.py --engine <engine.exe> --gateway <gateway.exe> --out <folder> [--port 8791]
"""
import asyncio
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "ui_audit_render"))
import render_active as ra  # noqa: E402

WIDE, NARROW = ra.WIDE, ra.NARROW


async def scroll_to(t, el_id):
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

        print("main page: the scope's triggered average and the spectrum's vector average")
        t = await T().open("/", WIDE)
        for box in ("fold-scope", "avg-box", "fold-measure"):
            await open_box(t, box)
        await t.set("tmode", "normal")
        await t.set("tlevel", 0.0)
        await t.set("savg", "linear:count")
        await t.set("savg-count", 64)
        await t.click("tone-toggle")
        await asyncio.sleep(1.5)
        await scroll_to(t, "fold-scope")
        await t.shot("scope_averaging_running")
        await t.until("/complete/.test(document.getElementById('scope-avg').textContent)", 30, "average complete")
        await asyncio.sleep(0.5)
        await t.shot("scope_average_complete")
        await scroll_to(t, "fold-measure")
        await t.shot("scope_average_measurements")
        print("spectrum: power, then vector, 64 triggered frames")
        await t.set("spec-triggered", True)
        await t.set("avg", "linear:count")
        await t.set("avg-count", 64)
        await asyncio.sleep(0.5)
        await t.until("/64 of 64/.test(document.getElementById('avg-state').textContent)", 60, "power average complete")
        await scroll_to(t, "avg-box")
        await t.shot("spectrum_power_triggered")
        await t.set("avg", "vlinear:count")
        await asyncio.sleep(0.5)
        await t.until("/64 of 64/.test(document.getElementById('avg-state').textContent)", 60, "vector average complete")
        await t.shot("spectrum_vector_triggered")
        await t.close()

        print("at 1100 x 760")
        t = await T().open("/", NARROW)
        await open_box(t, "fold-scope")
        await asyncio.sleep(2)
        await scroll_to(t, "fold-scope")
        await t.shot("main_averaging_1100")
        await t.close()

        print("setting back: the tone off, the averages off, Trigger with scope off")
        t = await T().open("/", WIDE)
        await t.click("tone-toggle")
        await t.set("savg", "off:count")
        await t.set("avg", "none:unbounded")
        await t.set("spec-triggered", False)
        await t.set("tmode", "auto")
        await asyncio.sleep(1)
        await t.close()


def stop_own_edge():
    """Every Edge process started with this script's debugging port (render_active.py stops only the first)."""
    ps = ("Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | Where-Object { $_.CommandLine -match "
          f"'remote-debugging-port={ra.CDP}' }} | ForEach-Object {{ $d = if ($_.CommandLine -match 'user-data-dir=\"([^\"]+)\"') "
          "{ $Matches[1] } ; Get-CimInstance Win32_Process -Filter \"Name='msedge.exe'\" | Where-Object { $_.CommandLine -like "
          "\"*$d*\" } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue } }")
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=False)


if __name__ == "__main__":
    ra.run = run
    ra.CDP = 9347  # a debugging port of its own, as other renders may hold render_active.py's 9312
    try:
        code = ra.main()
    finally:
        stop_own_edge()
    sys.exit(code)
