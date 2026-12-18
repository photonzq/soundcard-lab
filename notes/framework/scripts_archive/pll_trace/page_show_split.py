"""After page_pll_trace.py: the Lock-in page's one Show row of ten tickboxes, which wrapped badly in the narrow Plots
panel (5, then 3 and PLL 1, then PLL 2 alone; seen in render_pll_trace.py's picture), split into two rows,
Demodulators shown (1 to 8, with the bubble) and PLLs shown (1 and 2); the empty plots' texts named after them, in
lockin.js, lockin_units_check.js and page_check_pll_trace.py; lockin.css lets both rows wrap. Run once, after
page_pll_trace.py and page_check_pll_trace.py. Argument: the repository root.
"""
import re
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")


def edit(p, pairs):
    path = root / p
    raw = path.read_bytes().decode("utf-8")
    s = raw.replace("\r\n", "\n")
    for a, b in pairs:
        assert s.count(a) == 1, (p, a[:70])
        s = s.replace(a, b)
    path.write_bytes((s.replace("\n", "\r\n") if "\r\n" in raw else s).encode("utf-8"))


p = root / "frontend/web/lockin.html"
raw = p.read_bytes().decode("utf-8")
s = raw.replace("\r\n", "\n")
i = s.index('                <span class="li-show-label">Show<button')
j = s.index('</span>\n', s.index('<span id="li-show" class="plot-chs">')) + len('</span>\n')
old = s[i:j]
tip = re.search(r'popover="manual">(.*?)</span></span>', old).group(1)
tip = tip.replace("Show picks what the plots draw. The tickboxes 1 to 8 are the demodulators:",
                  "Demodulators shown and PLLs shown pick what the plots draw. The demodulators' tickboxes 1 to 8:")
tip = tip.replace("PLL 1 and 2 are the PLLs' lines on the strip chart", "The PLLs' tickboxes 1 and 2: their lines on the strip chart")
dem = " ".join(re.findall(r'<label title="Draw demodulator \d[^>]*><input[^>]*><span[^>]*>\d</span></label>', old))
pll = " ".join(re.findall(r'<label title="Draw PLL \d[^>]*><input[^>]*><span[^>]*>\d</span></label>', old))
assert dem.count("<label") == 8 and pll.count("<label") == 2, (dem.count("<label"), pll.count("<label"))
new = ('                <span class="li-show-label">Demodulators shown<button type="button" class="info" id="li-show-about-i" '
       'data-info="li-show-about" aria-label="Information">&#xE946;</button><span id="li-show-about" class="info-pop" '
       f'popover="manual">{tip}</span></span>\n'
       f'                <span id="li-show" class="plot-chs">{dem}</span>\n'
       '                <span class="li-show-label">PLLs shown</span>\n'
       f'                <span id="li-show-pll" class="plot-chs">{pll}</span>\n')
s = s[:i] + new + s[j:]
p.write_bytes((s.replace("\n", "\r\n") if "\r\n" in raw else s).encode("utf-8"))
edit("frontend/web/lockin.css", [
    ("#li-show { white-space: normal; }", "#li-show, #li-show-pll { white-space: normal; }"),
    ("/* The Plots panel's Show row (lockin.js, shownDemods, shownPlls): ten tickboxes, which wrap in a narrow panel. */",
     "/* The Plots panel's rows Demodulators shown and PLLs shown (lockin.js, shownDemods, shownPlls): eight and two\n"
     "   tickboxes, which wrap in a narrow panel. */")])
msgs = [("\"no PLL ticked under Show\"", "\"no PLL ticked in PLLs shown\""),
        ("\"no demodulator ticked under Show\"", "\"no demodulator ticked in Demodulators shown\"")]
edit("frontend/web/lockin.js", msgs + [
    ("// The Plots panel's Show tickboxes (framework_plan.md, Section 92)",
     "// The Plots panel's tickboxes, Demodulators shown and PLLs shown (framework_plan.md, Section 92)"),
    ("    const P = polar, nh = viewN(), on = shownDemods(), c = P.ctx;  // the demodulators ticked under Show",
     "    const P = polar, nh = viewN(), on = shownDemods(), c = P.ctx;  // the demodulators ticked in Demodulators shown"),
    ("// the Show tickboxes: their numbers in the colour of the lines they draw, and a tick redraws",
     "// the tickboxes: their numbers in the colour of the lines they draw, and a tick redraws")])
for f in ("frontend/checks/lockin_units_check.js", "notes/framework/scripts_archive/pll_trace/page_check_pll_trace.py"):
    path = root / f
    raw = path.read_bytes().decode("utf-8")
    path.write_bytes(raw.replace("no PLL ticked under Show", "no PLL ticked in PLLs shown")
                     .replace("no demodulator ticked under Show", "no demodulator ticked in Demodulators shown").encode("utf-8"))
print("split")
