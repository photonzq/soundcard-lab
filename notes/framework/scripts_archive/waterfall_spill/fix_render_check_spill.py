"""waterfall_render_check.py after its run on the Linux machine (2026-12-19): 30 rows more leave the stack full and
11 slices past its front, which the window now keeps (plan Section 80.8), so the count is min(71, keepCount()) rather
than 60; and the shifted picture is compared with a full repaint once more there, with slices past the front in it,
which is the comparison that shows the pile no longer jumps at a repaint. Argument: the repository root.
"""
import sys
from pathlib import Path

p = Path(sys.argv[1] if len(sys.argv) > 1 else ".") / "frontend" / "checks" / "waterfall_render_check.py"
raw = p.read_bytes().decode("utf-8")
eol = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")
a = """    state = await cdp.js("({n: slices.length, brk: slices.filter(s => s.brk).length})")
    check("30 rows more: 60 slices, the stack full, one after a break", state == {"n": 60, "brk": 1}, str(state))
"""
b = """    state = await cdp.js("({n: slices.length, keep: keepCount(), brk: slices.filter(s => s.brk).length})")
    check("30 rows more: the stack's 60 full and the slices past its front kept, one after a break (plan 80.8)",
          state["n"] == min(71, state["keep"]) and state["n"] > 60 and state["brk"] == 1, str(state))
    # the picture the shift made, with slices past the front in it, against a full repaint of the same slices: the pile
    # at the bottom left stays where it was (plan Section 80.8)
    await cdp.js(PIXELS + ", window.__before = window.__px, true")
    await cdp.js("repaintDue = true; requestDraw.now('wf'); true")
    cmp = await cdp.js(COMPARE)
    check("with slices past the front: the shifted picture and a full repaint compared", cmp.get("n", -1) >= 0,
          f"{cmp.get('total')} pixels, {cmp.get('painted')} painted")
    check_close("  pixels that differ by more than 8 of 255 as shown (share of those painted)",
                cmp.get("n", 0) / max(1, cmp.get("painted", 1)), 0.0, 5e-4)
    print(f"    largest difference as shown {cmp.get('worst')} of 255; {cmp.get('n')} pixels above 8")
"""
if s.count(a) != 1:
    sys.exit("not found once")
p.write_bytes(s.replace(a, b).replace("\n", eol).encode("utf-8"))
print("edited")
