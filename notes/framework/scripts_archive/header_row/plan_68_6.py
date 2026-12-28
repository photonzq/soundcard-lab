"""Appends framework_plan.md Section 68.6, before Section 69: header_row_render_check.py fails at 1280 px with a status
message because the summary's text is cut; the measurements (header_bisect.py), the commit that set it off, the cause in
style.css, and the cases for a fix left to the user; and this script's rows in the scripts index. Argument: the
repository's root. A file holding a NUL byte (a stale read) is refused.
"""
import sys
from pathlib import Path

root = Path(sys.argv[1])

TEXT = """### 68.6 A status message cuts the acquisition summary at 1280 px: since the eleventh page link

`frontend/checks/header_row_render_check.py` fails on every page at a window width of 1280 px: "with a status message
the summary's text is not cut". The user asked for the failure to be investigated. It is not new: the frontend as
committed at 7aa2edbf fails the same way.

**What the check sees.** It fills the acquisition summary with "192 kHz · exclusive · Gaps 0 · Underruns 0", whose text
is 218.6 px wide in its slot of 46ch (297.6 px), and then shows an error-level status message whose text is 231.8 px
wide. `header_bisect.py` (scripts archive, `header_row/`) ran the check, cut down to the main page at 1280 px, on the
frontend as committed at three commits and printed the header's boxes:

- at b5dfd282, where the one-row header and this check came in, the links end at 646.6 px; with the status message the
  summary's slot keeps 221.7 px, 3.1 px more than its text, and the status line 172.7 px: the check passes, by 3.1 px;
- at 34ff3908, the commit before the Correlation page, the same;
- at 48bafe81, which added the Correlation page and its link, the eleventh, to every page, the links end at 725.3 px,
  78.7 px further right; the slot keeps 177.5 px, 41.1 px less than its text, which is cut, and the status line
  138.2 px. HEAD is the same.

**The cause.** The row's right end (`.header-end`) holds the messages (`.header-msgs`, the status line among them) and
the summary's slot (`#hdr-health`), which may both shrink, and Clear, Settings, the output indicator and Stop output,
which may not. At 1280 px the two that may shrink have 315.7 px between them and want 231.8 + 297.6 = 529.4 px. Both
have a flex shrink factor of 1, so CSS takes the 213.7 px they lack from each in proportion to its width
(CSS Flexible Box Layout Module Level 1, Section 9.7, "Resolving Flexible Lengths": the scaled flex shrink factor is
the shrink factor times the flex base size): the slot gives 213.7 × 297.6 / 529.4 = 120.1 px and keeps 177.5 px; the
messages give 93.6 px and keep 138.2 px, as measured. The comment over these rules in `style.css` says that the slot
gives up "the room its text leaves" first, but no rule makes it do so: the slot shrinks with the messages from the
first pixel, and its text is cut once the slot has given more than its 79.0 px of empty room. With this check's
message that happens below a window of about 1353 px (the shortage at which the slot reaches its text, 79.0 × 529.4 /
297.6 = 140.5 px, is 73.2 px less than at 1280 px); a longer status message cuts the summary at wider windows, and did
so before the Correlation link too. The eleventh link only moved this check's message across the line.

The cases:

- *H1, the messages give way first* (`.header-msgs` with a large flex shrink factor): the slot keeps its 297.6 px,
  empty room and all, and the status line gets 18.1 px at 1280 px, an ellipsis and little more. The summary is never
  cut while the messages have room, but the status line, the one message that says what is wrong, is all but gone.
- *H2, the slot's empty room first, then the messages, then the summary's text*: the rule the comment states, built
  by giving the slot a large flex shrink factor and a minimum width at its text's width, which `header.js` measures
  whenever it writes the summary and keeps below the room the row can give it (the row's right end less Clear,
  Settings, the output indicator, Stop output and the gaps), so that a window too narrow even for the text still cuts
  it rather than pushing the row over the links. At 1280 px the slot keeps 218.6 px, its text whole, and the status
  line 97.1 px; at 1440 px the slot keeps 243.9 px and the status line its whole 231.8 px, where now it is cut to
  208.3 px (measured, with the slot at 267.4 px). Two costs. Where the slot is down to its text, a change of the
  text ("Gaps 9" to "Gaps 10") changes the slot's width and moves the status line's right end by as much, a
  character's width, which the slot of fixed width was made to prevent; where it still has empty room, nothing
  moves. And `header.js` gains a few lines that read the layout when the summary's text changes and when the
  window's width changes.
- *H3, narrower links*: the trigger, not the cause. The links' gaps from 10 to 6 px give 40 px back, too little:
  the slot then keeps 200.0 px and its text is still cut by 18.6 px; 73.2 px are needed, which only shorter names
  would give, and a longer message would cut the summary again.
- *H4, accept it*: below some width a status message may cut the summary, whose whole text stays in its title; the
  check then asks for the summary whole only at 1440 px and above. Nothing in the pages changes.

H2 is proposed: it keeps the summary whole and gives the status line the room the slot's empty part held, at every
width where both fit.

"""

ROWS = [
    "| `header_row/plan_68_6.py` | Section 68.6: the header check's failure at 1280 px, its measurements, the commit "
    "that set it off, the cause in style.css and the cases H1 to H4; these rows. Argument: the repository's root. | "
    "Historical |",
    "| `header_row/header_bisect.py` | Runs header_row_render_check.py on the frontend as committed at the given "
    "commits, cut down to the main page at 1280 px (HB_WIDTH sets another), and prints the header's boxes (Section "
    "68.6). Arguments: the repository, a work folder, the commits. | Tool |",
]


def read(path):
    raw = (root / path).read_bytes()
    if b"\0" in raw:
        raise SystemExit(f"{path}: a NUL byte (a stale read); read again later")
    return raw.decode("utf-8").replace("\r\n", "\n")


plan = "notes/framework/framework_plan.md"
t = read(plan)
anchor = "\n## 69. Packets lost or inserted below ALSA"
assert t.count(anchor) == 1 and "### 68.6" not in t
t = t.replace(anchor, "\n" + TEXT.rstrip("\n") + "\n" + anchor, 1)
(root / plan).write_bytes(t.encode("utf-8"))

idx = "notes/framework/scripts_archive/README.md"
lines = read(idx).split("\n")
at = max(i for i, l in enumerate(lines) if l.startswith("| `"))  # after the index's last row
for k, row in enumerate(ROWS):
    lines.insert(at + 1 + k, row)
(root / idx).write_bytes("\n".join(lines).encode("utf-8"))
print("written")
