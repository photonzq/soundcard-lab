"""interfaces.md, Section 9.6: clipped text shown whole on hover. Run from the repository's root."""
from pathlib import Path
P = Path("notes/framework/interfaces.md")
raw = P.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"; s = raw.replace("\r\n", "\n")
ANCHOR = "## 10. Results computed by the engine: the results mapping"
SECTION = '''### 9.6 Clipped text shown whole on hover

The user's rule: wherever a text can be cut, resting the pointer on it shows the whole text. The pages cut text in
many places so that a line keeps its room (an ellipsis on a summary, a message line or a table cell, a clamp of two
lines, a table cell that clips, a text field narrower than its value), and most of them set a title of their own; the
rule closes the rest for every page at once. `header.js`, which every page loads, handles the pointer coming over an
element: for that element and up to three around it, the first that cuts its text (its content wider or taller than
its box where it hides the rest, `text-overflow: ellipsis`, or `-webkit-line-clamp`; for a text field, a value wider
than the field) and has no title of its own gets its whole text as its title, kept in `data-clip-title`; once the text
fits again on a later hover, that title is removed. A title the page sets itself, on the element or nearer the pointer,
is never overwritten, and the lists keep their own routine (the selected option's text, above). Nothing runs until the
pointer moves over an element, and then only a few style reads, so the rule costs nothing while the page draws.

`clip_titles_check.py` (`scripts_archive/splitter`) checks it on every page in a headless Edge with the pages served
from disk: each element that can cut its text, with a text far too long for it, shows that text as its title on
hover; a text field longer than it shows, its value; a text that fits again loses the title; and a title of the page's
own is kept.

'''
assert s.count(ANCHOR) == 1
s = s.replace(ANCHOR, SECTION + ANCHOR)
P.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", P)
