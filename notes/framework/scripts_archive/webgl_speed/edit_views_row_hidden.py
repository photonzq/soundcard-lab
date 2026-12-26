"""interfaces.md's `views` row (Section 8): the X-Y window's traces and picture not asked for on its account while it
says that it is hidden, and the 3D window's rows asked for hidden or not (plan Section 156.18). The row is one table
line, edited here by exact replacement of one sentence in the working file, its line endings kept.

    python edit_views_row_hidden.py      (from the repository's root)
"""
import sys
from pathlib import Path

F = Path("notes/framework/interfaces.md")
OLD = ("and for `xy_persist`, the window's picture, while the window's persistence is on (Section 33.5). While the 3D "
       "waterfall window is open the main page asks for `spectrogram` with the spectrogram unticked too"
       " (Section 35.3) |")
NEW = ("and for `xy_persist`, the window's picture, while the window's persistence is on (Section 33.5); neither while "
       "the window says that it is hidden (Section 33.2). While the 3D waterfall window is open, hidden or not,"
       " the main "
       "page asks for `spectrogram` with the spectrogram unticked too (Section 35.3) |")

raw = F.read_bytes()
text = raw.decode("utf-8")
if text.count(OLD) != 1:
    sys.exit(f"the sentence found {text.count(OLD)} times, not once")
F.write_bytes(text.replace(OLD, NEW).encode("utf-8"))
print("views row edited")
