"""Appends plan Section 96.11 to framework_plan.md: the user's decisions on the linear level axis (A1, B2, C3 with C4,
D1, E2, F2, G2, H in the page) and what each brings to the build. Section 96 must be the file's last section and must
not yet hold 96.11. Keeps the file's line ends. Argument: the repository root.
"""
import re
import sys
from pathlib import Path

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
path = root / "notes" / "framework" / "framework_plan.md"

TEXT = r"""
### 96.11 The user's decisions, and what they bring to the build

The user chose amplitude (A1), rms everywhere (B2), a list of 1-2-5 steps with Auto (C3 with C4), a switch of the
spectrogram's own (D1), a signed real part for the cross row (E2), everything following the axis (F2), the 3D window
set from the main page when it opens (G2), and the conversion in the page (Figure 245). Each brings the following.

**The axis (A1, B2).** The spectrum's Units panel gets a Level axis, dB or linear. On the linear axis a level $L$
shows as the rms amplitude of Eq. (364), $A = A_\mathrm{ref}\,10^{L/20}$ with $A_\mathrm{ref} = 1/\sqrt{2}$ FS for
dBFS, 1 V for dBV, $\sqrt{0.6}$ V for dBu and 20 µPa for dB SPL, per √Hz in the density view, and is drawn by
Eq. (362).

**The 3D window (B2, G2).** Its `LINEAR` table takes $1/\sqrt{2}$ FS for dBFS in place of 1 FS, so that its FS labels
are rms as the main page's; its V and Pa labels do not change. The main page sends its Level axis with the context
the window receives when it opens, and the window's own switch starts there; changed in the window, it stays the
window's until the window opens again.

**The range (C3, C4).** While the axis is linear, Top's list holds the 1-2-5 steps of the linear unit from the
channel's full-scale amplitude down to $10^{-9}$ of it, written with an SI prefix (`CalUnits.prefix`), and an entry
Auto; Bottom is off and the baseline is zero. Auto rounds the largest value shown up to a step and keeps it while the
values still fit, as the scope's automatic range keeps its range (`scopeAutoRange`). A drag still zooms Y, now in
amplitudes.

**The spectrogram (D1).** Its panel gets a Level axis of its own and the same kind of Top list with Auto; the colour
index is Eq. (365), and the slices under it follow.

**The cross row (E2).** The engine gets a third cross form, the signed real part $2\,\mathrm{Re}\,G_{ab}$, which a
level in dB cannot carry. The row then holds linear values in FS² (a new `cross_form` 3 and a flag for the page),
the engine's command 37 and the gateway's settings take the form, and the page draws it from $-A_\mathrm{t}$ to
$+A_\mathrm{t}$ as the square root of its magnitude with its sign, $\mathrm{sgn}(x)\sqrt{\lvert x \rvert/2}$ in FS
rms, by Eq. (364). With the cross row shown, the whole axis is symmetric about zero, so the channels' traces keep
the upper half of the height. On the dB axis the page draws $10\log_{10}\max(x, 0^+)$ from the same row, as form 2
does now. The details (the flag's bit, whether forms 1 and 2 stay, the correlations' use of the form) are settled
when that part is built; it is a change to the engine, `interfaces.md` Section 10 and the gateway, apart from the
page's work.

**What follows (F2).** The levels the page shows outside the plots, the peaks list, the largest-tones line and the
measurements' levels, show as amplitudes in the axis's unit. Save CSV is written by the gateway, which then takes the
Level axis from the state's `spectrum_view` and writes amplitudes in place of levels, the unit in the column's
heading. The ratios the measurements give in dB (THD, SINAD, SNR, the J-test's dBc and the like) are ratios of two
levels, not levels; whether they change too (to per cent or to plain ratios) is not settled.

**Where (Figure 245).** The frames from the engine and the gateway stay in dB, except the cross row of form 3; the
page converts as it draws, and `spectrum_view` gets a field `level_axis` (and the spectrogram's own), which presets
and the REST routes carry.
"""

raw = path.read_bytes().decode("utf-8")
eol = "\r\n" if "\r\n" in raw else "\n"
s = raw.replace("\r\n", "\n")
i = s.index("\n## 96. A linear level axis")
if "\n### 96.11 " in s[i:]:
    sys.exit("Section 96.11 exists already")
if len(re.findall(r"^## \d", s[i + 1:], re.M)) != 1:
    sys.exit("Section 96 is not the last section")
s = s.rstrip("\n") + "\n" + TEXT
path.write_bytes(s.replace("\n", eol).encode("utf-8"))
print("appended Section 96.11")
