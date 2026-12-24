r"""A look at the correlation page's Entries bubble (frontend/web/correlation.html, co-entries-about) in a headless
Edge, after edit_corr_phat_bubble.py: frontend/checks/correlation_render_check.py's server, Edge and made-up state,
its page step replaced by one that clicks the Entries panel's information button and takes a screenshot of the page
and of the bubble, and prints the bubble's size, whether it scrolls, and whether its formulas laid out as MathML.

Usage: python view_entries_bubble.py <repository root> --out DIR [--port P] [--cdp-port P]"""
import sys
from pathlib import Path

root = Path(sys.argv.pop(1)).resolve()
sys.path.insert(0, str(root / "frontend" / "checks"))
import correlation_render_check as crc  # noqa: E402
from zoom_render_check import check  # noqa: E402

SIZE = """(() => { const b = document.getElementById('co-entries-about'), r = b.getBoundingClientRect();
  const m = [...b.querySelectorAll('math')].map(x => x.getBoundingClientRect().height);
  return JSON.stringify({open: b.matches(':popover-open'), w: Math.round(r.width), h: Math.round(r.height),
    scrolls: b.scrollHeight > b.clientHeight + 1, maths: m.length, mathHeights: m.map(Math.round),
    top: Math.round(r.top), left: Math.round(r.left)}); })()"""


async def page(cdp, base, out):
    print("the correlation page's Entries bubble")
    await crc.zr.open_page(cdp, base, "/static/correlation.html", "typeof takeRows === 'function'")
    await cdp.js(crc.SYNTH)
    await cdp.js("showState(__state); true")
    await crc.settle(cdp)
    await cdp.js("document.getElementById('co-entries-about-i').click(); true")
    await crc.settle(cdp, 8)
    said = await cdp.js(SIZE)
    print(said)
    check("the bubble opens", '"open":true' in said, said)
    await cdp.shot(out / "entries_bubble_page.png")
    await cdp.shot(out / "entries_bubble.png", "#co-entries-about")


crc.page = page
crc.main()
