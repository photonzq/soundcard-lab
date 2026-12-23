"""Runs frontend/checks/nyquist_popup_render_check.py's Impedance part with lineDashOffset ignored by the page's
canvases, so that a dashed curve drawn with the colours restarts its pattern at each segment: the check of a dashed
curve of 400 points under 1 px apart must then fail (it found no gap), as it passes with the pattern running on.

    python notes/framework/scripts_archive/fra_nyquist/negative_dash_check.py <repository root> <screenshot folder>"""
import asyncio
import sys
from pathlib import Path

REPO = Path(sys.argv[1])
OUT = Path(sys.argv[2])
sys.path.insert(0, str(REPO / "frontend"))
sys.path.insert(0, str(REPO / "frontend" / "checks"))
import nyquist_popup_render_check as N  # noqa: E402

N.DENSE_FIT = ("Object.defineProperty(CanvasRenderingContext2D.prototype, 'lineDashOffset', "
               "{set() {}, get() { return 0; }, configurable: true});\n" + N.DENSE_FIT)


async def no_fra(cdp, base, out, feed):
    return None


N.fra = no_fra
sys.argv = [sys.argv[0], "--out", str(OUT)]
code = N.main()
print("failed checks:", N.FAILED)
