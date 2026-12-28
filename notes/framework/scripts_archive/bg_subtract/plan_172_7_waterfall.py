"""Appends framework_plan.md Section 172.7: the 3D waterfall does not subtract the background (the code traced), the
design proposed for it and the cases left to the user; and this script's row in the scripts index after the
bg_subtract rows. Argument: the repository's root. A file holding a NUL byte (a stale read) is refused.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1])

TEXT = """
### 172.7 The 3D waterfall does not subtract the background yet: the design and the cases

The user asked whether the 3D waterfall subtracts the background too, and said that it should. It does not. The
window (`waterfall.js`) gets the spectrogram's rows from the main page in two ways, and both send the raw levels:

- `forwardWaterfall` in `app.js` hands it each spectrogram frame as it arrives, its 16-bit codes turned into dB as
  32-bit floats, straight from the message, before any subtraction;
- `postWaterfallSlices` hands it the slices it asks for (when it opens, and when its Slices or One slice every
  change) from the rows the main page keeps, read from the ring `sg.rows` itself, not through `sgRowCodes`, which is
  where the main page's spectrogram subtracts.

The window knows nothing of a background. This is how Section 172.5 left it: under the user's case W1 the subtraction
applies to the main page's plots, and the 3D and zoom windows keep the raw levels (Section 172.6 says so). The zoom
window is not part of this question: it has a connection and a spectrum of its own.

**The design proposed.** The main page holds the background and its switch, so it subtracts before it posts: each row
it hands the window, live or from the kept rows, has the spectrogram's background subtracted in power by Eq. (568),
with `BgSub.subtractLevels` on the row's dB levels (the kept codes turned into dB first), the floor of −300 dBFS where
nothing positive is left. It does so only while the spectrogram's subtraction is on and its background belongs to the
rows' FFT settings and channel, the same test as the spectrogram's (`bgSgKey`). The window draws what it receives, so
its drawing, 2D or WebGL, needs no change. Its heading shows a mark, "background subtracted", while the rows it draws
are subtracted, and a picture of the window carries the mark in its bar, as the heading's marks are (Section 170);
the line under Clear names the background (its type, length and the time it was measured).

The cases left to the user:

- *Which switch.* S1: the window follows the main page's spectrogram switch, one background and one switch, so that
  the 3D view always matches the 2D spectrogram. S2: the window has a switch of its own for the same background, so
  that it can show the raw rows while the spectrogram is subtracted, or the reverse; the main page would then send
  the background's state and both forms, or the window would subtract itself. S1 is proposed, as the simplest and
  the reading of "it should".
- *The slices already in the stack when the subtraction starts, stops or a new background comes.* R1: the stack is
  rebuilt. The context the main page sends gains the background's state (a short text naming it, empty while
  nothing is subtracted); a change of it makes the window ask for its slices again from the rows the main page keeps,
  as a change of One slice every does, so that the whole stack is of one kind. Slices older than the main page's
  History are then gone, as at that change now. R2: the stack is left as it is. New slices come subtracted and the
  older ones stay raw until they leave the front, so nothing is lost, but the stack mixes the two, with a step in
  level at the change that is not in the signal. R1 is proposed.
- *The window's Bottom.* The main page moves its spectrogram's Bottom to the background's 5th percentile while it
  subtracts (the user's B2). The window has its own Bottom (default −140 dBFS, in 20 dB steps, kept across reloads)
  and Floor. A subtracted row's levels fall well below the raw noise floor, and where nothing is left to −300 dBFS:
  below the window's Bottom they stand at a slice's baseline. WB1: the window's Bottom and Floor stay the user's; the
  residues below Bottom lie flat at the baseline, and the user lowers Bottom to see them. WB2: as on the main page,
  while the subtraction is on the window's Bottom takes an entry of its own at the same 5th percentile (sent with the
  context, in the window's units), not kept across reloads, and the entry chosen before comes back when the
  subtraction stops. WB2 is proposed, for the same reason as B2: the levels the subtraction uncovers are shown.
"""

ROW = ("| `bg_subtract/plan_172_7_waterfall.py` | Section 172.7: the 3D waterfall does not subtract the background "
       "(forwardWaterfall and postWaterfallSlices send raw rows), the design proposed and the cases S, R and WB; this "
       "row. Argument: the repository's root. | Historical |")


def read(path):
    raw = (root / path).read_bytes()
    if b"\0" in raw:
        raise SystemExit(f"{path}: a NUL byte (a stale read); read again later")
    return raw.decode("utf-8").replace("\r\n", "\n")


plan = "notes/framework/framework_plan.md"
t = read(plan)
assert "### 172.7" not in t
assert "\n## 173." not in t, "Section 173 exists: place 172.7 before it"
t = t.rstrip("\n") + "\n" + TEXT
(root / plan).write_bytes(t.encode("utf-8"))

idx = "notes/framework/scripts_archive/README.md"
lines = read(idx).split("\n")
last = max(i for i, l in enumerate(lines) if l.startswith("| `bg_subtract/"))
lines.insert(last + 1, ROW)
(root / idx).write_bytes("\n".join(lines).encode("utf-8"))
print("written", plan, idx)
