"""For each size of the badged icons (packaging/make_icons.py, plan Section 177.2): the badge's side and the letter's
cap height that badge_geometry() chooses, each letter's ink box in the badge's pixels, its centre's offset from the
badge's centre (0 by construction), and how far its left edge lies from a pixel edge.
Run from the repository's root:  python notes/framework/scripts_archive/app_icons/icon_centre_measure.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "packaging"))
import make_icons as m  # noqa: E402

letters = m.read_letters(m.LETTERS)
for n in m.WINDOWS_SIZES:
    side, cap_px = m.badge_geometry(n, letters)
    k = cap_px / letters[1]
    out = [f"{n:3d} px: side {side} (planned {m.BADGE_SIDE.get(n, round(n * 0.4))}), cap {cap_px} "
           f"({cap_px / side:.2f} of the side)"]
    for letter in "EGR":
        w = letters[0][letter][1]
        top_ink, bottom_ink = m.INK_ROWS[letter]
        left = (side - w * k) / 2
        top = side / 2 - (top_ink + bottom_ink) / 2 * k
        dx = left + w * k / 2 - side / 2
        dy = top + (top_ink + bottom_ink) / 2 * k - side / 2
        out.append(f"{letter} x {left:.2f}..{left + w * k:.2f}, y {top + top_ink * k:.2f}..{top + bottom_ink * k:.2f}, "
                   f"centre off ({dx:+.3f}, {dy:+.3f}), left edge {abs(left - round(left)):.2f} px from a pixel edge")
    print("\n    ".join(out))
