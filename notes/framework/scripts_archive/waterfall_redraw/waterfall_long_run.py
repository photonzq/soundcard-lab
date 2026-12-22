"""The 3D waterfall window over a long run, in a headless Microsoft Edge, to find where the pile of slices at the bottom
left is cleared during a run (the user's report; framework_plan.md, Section 80.8). It reuses
frontend/checks/waterfall_render_check.py: its static server, browser start, made-up rows (SYNTH) and the comparison of
the picture the shift made with a full repaint (PIXELS, COMPARE), and replaces its two scenes with this one:

  1. 40 slices as the history's answer, then 420 rows one at a time, a frame drawn after each, every repaint counted
     with why it was made (repaintDue set, or the picture's key changed), and every 70 rows the slices kept, the count
     to keep and the places past the front, the picture the shift made against a full repaint of the same slices;
  2. the repaint 1 s after the rows stop, against the picture before it;
  3. rows in messages of 4, as the main page forwards a frame of several rows, against a full repaint.

Screenshots of the picture before and after one comparison go to --out. Nothing plays sound and no engine or gateway is
started. Run from the repository's root:

    python notes/framework/scripts_archive/waterfall_redraw/waterfall_long_run.py [--out DIR]
"""
import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "frontend" / "checks"))
import waterfall_render_check as wrc  # noqa: E402
import zoom_render_check as zr  # noqa: E402

# Every repaint counted, with what made it: repaintDue already set, or the picture's key not the one drawn.
WRAP = """(() => {
  window.__rp = []; const orig = repaint;
  repaint = function (g, C, sc, L, key) {
    window.__rp.push({due: repaintDue, keyChanged: key !== picKey, held: slices.length,
                      t: Math.round(performance.now())});
    return orig(g, C, sc, L, key);
  };
  return true; })()"""
STATE = "(() => { const g = geometry(plot); return {held: slices.length, keep: keepCount(), spill: spill(g), n: g.n, " \
        "W: g.W, H: g.H, dx: g.dx, dy: g.dy, hs: g.hs, Mw: g.Mw, repaints: window.__rp.length}; })()"


async def compare(cdp, label, out=None, shot=None):
    await cdp.js(wrc.PIXELS + ", window.__before = window.__px, true")
    if shot:
        await cdp.shot(out / f"{shot}_shifted.png", "#wf-panel")
    await cdp.js("repaintDue = true; requestDraw.now('wf'); true")
    cmp = await cdp.js(wrc.COMPARE)
    if shot:
        await cdp.shot(out / f"{shot}_repainted.png", "#wf-panel")
    print(f"  {label}: {cmp.get('n')} of {cmp.get('painted')} painted pixels differ by more than 8 of 255 "
          f"(largest {cmp.get('worst')})")
    return cmp


async def long_run(cdp, base, out):
    print("a long run of the window alone")
    await zr.open_page(cdp, base, "/static/waterfall.html",
                       "typeof slices !== 'undefined' && typeof plot !== 'undefined'")
    await cdp.js(wrc.SYNTH)
    await cdp.js("__rows(40, true)")
    await wrc.settle(cdp)
    await cdp.js(WRAP)
    await cdp.js("repaintDue = true; requestDraw.now('wf'); window.__rp = []; true")
    print("  the geometry:", await cdp.js(STATE))
    for k in range(1, 421):
        await cdp.js("__rows(1)")
        await cdp.frames(1)
        if k % 70 == 0:
            st = await cdp.js(STATE)
            rp = await cdp.js("window.__rp.slice()")
            print(f"  after {k} rows: {st}; repaints since the last look {len(rp)}: {rp[:4]}")
            await cdp.js("window.__rp = []; true")
            await compare(cdp, f"after {k} rows, the shifted picture against a full repaint", out,
                          "after210" if k == 210 else None)
            await cdp.js("window.__rp = []; true")
    print("the repaint 1 s after the rows stop")
    await cdp.js(wrc.PIXELS + ", window.__before = window.__px, true")
    await asyncio.sleep(2.3)
    await cdp.frames(3)
    rp = await cdp.js("window.__rp.slice()")
    cmp = await cdp.js(wrc.COMPARE)
    print(f"  repaints while stopped: {rp}; {cmp.get('n')} of {cmp.get('painted')} painted pixels differ by more "
          f"than 8 of 255 from the picture before (largest {cmp.get('worst')})")
    await cdp.js("window.__rp = []; true")
    print("rows in messages of 4")
    for _ in range(60):
        await cdp.js("__rows(4)")
        await cdp.frames(1)
    print("  ", await cdp.js(STATE), "repaints:", await cdp.js("window.__rp.slice(0, 4)"))
    await compare(cdp, "after 240 rows in fours, the shifted picture against a full repaint")


async def nothing(*_args, **_kwargs):
    return None


if __name__ == "__main__":
    wrc.window_alone = long_run
    wrc.with_main_page = nothing
    sys.exit(wrc.main())
