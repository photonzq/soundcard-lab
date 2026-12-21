"""The Lock-in page's PLL information bubble (frontend/web/lockin.html, li-pll-help) rewritten to be read at a glance,
as the user asked ("current format is hard to read"): the same facts as the paragraph definition_bubbles.py wrote,
checked against engine/src/pll.cpp and lockin.js's PLL line, in short items under three heads (the loop, the PLL
line, locked), with the heads and items of the Settings dialog's notes (style.css: info-head, info-text, info-item).
Added: how soon the lock can come and what the default Minimum amplitude reads on the line in dBFS. The equations are
LaTeX converted to MathML by latex2mathml, as definition_bubbles.py does. Replaces the bubble's content, which must
begin as the old one did. Run from the repository's root."""
import math as m
import re
import sys
from pathlib import Path

from latex2mathml.converter import convert

PAGE = Path("frontend/web/lockin.html")
OPEN = '<span id="li-pll-help" class="info-pop info-math" popover="manual">'
OLD_START = "The PLL locks an oscillator of phase "


def math(text):
    """Prose with $...$ LaTeX, to HTML with inline MathML."""
    text = text.replace("\\arg", "\\mathrm{arg}\\,")  # the converter does not know \arg
    return re.sub(r"\$(.+?)\$", lambda g: convert(g.group(1).strip()), " ".join(text.split()))


def head(s):
    return f'<span class="info-head">{math(s)}</span>'


def text(s):
    return f'<span class="info-text">{math(s)}</span>'


def item(s):
    return f'<span class="info-item">\u2022 {math(s)}</span>'


# the numbers the items quote, from the engine's lock test (engine/src/pll.cpp): the averaged squared error starts at
# 1 rad^2 and decays as exp(-B_L t) at best, so its root falls below L at t1 = 2 ln(1/L) / B_L, and the lock needs
# 2 / B_L more; the page's defaults B_L = 10 Hz, L = 0.05 rad rms, A_min = 1e-4 FS rms
B_L, L, A_MIN = 10.0, 0.05, 1e-4
T_LOCK = (2.0 * m.log(1.0 / L) + 2.0) / B_L
DB_MIN = 20.0 * m.log10(m.sqrt(2.0) * A_MIN)
assert abs(T_LOCK - 0.799) < 1e-3 and abs(DB_MIN - (-76.99)) < 1e-2

CONTENT = "".join([
    text(r"""An oscillator of phase $\theta[n]$ follows the tone on the Input channel; demodulators with the reference PLL
         take its phase, times their harmonic."""),
    head("The loop"),
    item(r"""Phase error $e=\arg\bar{p}$ (rad), $\bar{p}$ being $r[n]\,e^{-i\theta[n]}$ (the input times the
         oscillator) low‑passed twice at $\min(10B_L,\,f_0/5)$."""),
    item(r"""Proportional-integral, $\zeta=1/\sqrt{2}$, $\omega_n\approx1.886\,B_L$ rad/s; the Loop bandwidth $B_L$
         (Hz) is its one-sided noise bandwidth."""),
    item(r"""Start frequency $f_0$ (Hz); 0 finds it from the input's rising zero crossings (at least 10, over 0.25
         s)."""),
    head(r"The PLL line, each value averaged over $1/B_L$"),
    item(r"frequency (Hz), from the loop's integrator, on the input's clock;"),
    item(r"phase error, the rms of $e$ (rad rms);"),
    item(r"amplitude $A=\sqrt{2}\,\langle|\bar{p}|\rangle$ (FS rms), shown as $20\log_{10}(\sqrt{2}A)$ dBFS."),
    head("Locked"),
    item(r"""Phase error below the Lock limit and $A$ at or above the Minimum amplitude, both for $2/B_L$ s without a
         break; the line then reads "locked for" and the time."""),
    item(r"Any frame that fails clears the lock at once."),
    item(rf"""The averaged error starts at 1 rad, so a Lock limit $L$ takes at least $(2\ln(1/L)+2)/B_L$: {T_LOCK:.1f}
         s for {L:g} rad at {B_L:g} Hz."""),
    item(rf"""The default Minimum amplitude, $10^{{-4}}$ FS rms, reads ${DB_MIN:.1f}$ dBFS on the line."""),
])


def main():
    s = PAGE.read_text(encoding="utf-8")
    if s.count(OPEN) != 1:
        sys.exit("the bubble's opening tag not found once")
    k = s.index(OPEN) + len(OPEN)
    if not (s.startswith(OLD_START, k) or s.startswith('<span class="info-text">An oscillator of phase', k)):
        sys.exit("the bubble does not begin as the old one or this script's did")
    depth, pos = 1, k  # its own closing tag: spans inside it are counted
    while depth:
        a, b = s.find("<span", pos), s.find("</span>", pos)
        if a != -1 and a < b:
            depth, pos = depth + 1, a + 5
        else:
            depth, pos = depth - 1, b + 7
    end = pos - len("</span>")
    s = s[:k] + CONTENT + s[end:]
    PAGE.write_text(s, encoding="utf-8", newline="\n")
    print(f"li-pll-help rewritten: {len(CONTENT)} characters (was {end - k})")


if __name__ == "__main__":
    main()
