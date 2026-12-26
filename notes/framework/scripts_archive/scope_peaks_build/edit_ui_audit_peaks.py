"""ui_audit.md: a section on the controls that framework_plan.md Section 155.11 added (the main page's Draw list, the
Meters page's group Peaks, its popup, the names True ... and the mark OVER), checked against the audit's rules. It adds
no finding. Appended at the end; run once, it stops if the section is there.

    python edit_ui_audit_peaks.py <repository root>
"""
import sys
from pathlib import Path

PATH = Path(sys.argv[1]) / "notes" / "framework" / "ui_audit.md"
HEADING = "## The scope's Draw list and the Meters page's peaks (framework_plan.md, Section 155.11)"

TEXT = HEADING + """

Section 155.11 added controls to two pages; they were checked against this audit's rules before they were merged, and
none adds a finding.

- **The main page's Draw list** gains Auto, the new default, and Auto and dots before Lines and Dots. The list keeps its
  place in the Scope panel's form, whose column of fields is as wide as before, so that no field moves; what each
  option does is behind the list's information icon, and the options' names stay short. No message was added.
- **The Meters page's group Peaks** is a label and a gear in the toolbar's wrapping row, after Update every. Like every
  item of that row it moves the row's break point by its width, about 70 px, but it never changes while the page runs,
  so no message moves anything (MTR-1 to MTR-5).
- **The popup Peaks from** is a floating dialog, not modal: opened with `show()` below the gear and inside the window,
  dragged by its title bar, shut by its close glyph or Escape, with the focus on its title when it opens rather than on
  its information icon. It holds three radio buttons with short names; the accuracy, cost and lag of each are behind
  the information icon in its title bar.
- **The names** True peak, True maximum, True minimum, True peak to peak, True crest factor and True peak hold replace
  the readings' names while the peaks are not the samples'. Rendered in a window 1000 px wide, whose cards are about
  240 px wide, the longest titles, "Ch 1 · True peak to peak" and "Ch 1 · True crest factor", fit whole; a narrower card
  cuts them with an ellipsis and the whole name in the tooltip, as every panel title is cut.
- **OVER** stands after a Peak panel's title in the error colour, as CLIP does, and never with it, since the flag needs
  an interval without a sample at full scale; "Ch 1 · True peak OVER" fits the card whole.
- **The refusal** of a choice shares the reply cell of the interval's and the reset's refusals (`#mt-msg`), so that the
  status strip keeps its two lines, and only the page that asked shows it (decision 4).

`meters_page_check.js` and `page_logic_check.js` check them as plan Section 155.11 says;
`scripts_archive/scope_peaks_build/render_peaks_pages.py` rendered both pages from a static copy in a headless Edge,
without a gateway, the popup open at 1500 px and shut at 1000 px.
"""

text = PATH.read_text(encoding="utf-8")
if HEADING in text:
    sys.exit("the section is there already")
PATH.write_text(text.rstrip("\n") + "\n\n" + TEXT, encoding="utf-8", newline="\n")
print("ui_audit.md: the section on Section 155.11's controls appended")
