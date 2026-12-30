"""Inserts the REST sections into the manual's Chapters 5, 8 and 9, each before the chapter's "What spoils ..." section,
from the drafts given as arguments; adds the SI prefixes typed into the pages' fields (plan Section 174) to the three
chapters' text; and corrects Chapter 5's reason for refusing a source with no output ticked (the gateway and the engine
take a mask of 0 as no output, gateway/src/generator.cpp gen_outputs_mask and engine/apps/engine_main.cpp). Each anchor
must be found exactly once; line endings are kept. Run in notes/manual:

    python insert_rest_sections.py <ch05 draft> <ch08 draft> <ch09 draft>"""
import sys

CH = {
    "ch05_main_page.md": ("## What spoils a measurement {#sec:main-page-pitfalls}", sys.argv[1]),
    "ch08_lockin_page.md": ("## What spoils a lock-in measurement {#sec:lockin-page-pitfalls}", sys.argv[2]),
    "ch09_fra_page.md": ("## What spoils a frequency-response measurement {#sec:fra-page-pitfalls}", sys.argv[3]),
}

EDITS = {
    "ch05_main_page.md": [
        ("""bands with their resolution and the band power with its edges) are also kept by the gateway, so that they follow from
one page to another.
""",
         """bands with their resolution and the band power with its edges) are also kept by the gateway, so that they follow from
one page to another.

**Typing numbers.** The fields of a frequency and of a level in a linear unit (FS, V or W) take the SI prefixes M, k,
m, u and n, in that case, as keys: 1.5 followed by **k** shows 1500 at once, and 100 followed by **m** shows 0.1; Enter
or leaving the field then sends the number, its limits checked as for one typed in full. A pasted number with one of
the prefixes after it, such as "2.2 u", is converted too. Other letters, the micro sign µ, K and a unit after the
prefix are not taken. The conversion is the page's own: a program sends plain numbers ([@sec:main-page-rest-routes]).
"""),
        ("""cross-fade, and a start with no output ticked is refused with "Tick at least one output.", since the engine would take
no outputs as every one.""",
         """cross-fade, and a start with no output ticked is refused with "Tick at least one output.", since the source would
then play on no output."""),
    ],
    "ch08_lockin_page.md": [
        ("""The strip chart's y scale, Hold, the zoom views and the plots' history are not kept; a reloaded page starts with an
empty chart.
""",
         """The strip chart's y scale, Hold, the zoom views and the plots' history are not kept; a reloaded page starts with an
empty chart. The fields of frequencies, of the output rate and of levels in FS take the SI prefixes M, k, m, u and n as
the main page's fields do ([@sec:main-page]): 1.5 followed by **k** reads 1500.
"""),
    ],
    "ch09_fra_page.md": [
        (""": The Measurement setup's fields, their defaults and limits, and the methods that use them. {#tbl:fra-setup}
""",
         """: The Measurement setup's fields, their defaults and limits, and the methods that use them. {#tbl:fra-setup}

Start, Stop, the Trigger level and the curve fit's band and frequency scale take the SI prefixes M, k, m, u and n as
the main page's fields do ([@sec:main-page]): 20 followed by **k** reads 20000.
"""),
    ],
}


def main():
    for name, (anchor, draft) in CH.items():
        with open(name, encoding="utf-8", newline="") as f:
            text = f.read()
        nl = "\r\n" if "\r\n" in text else "\n"
        text = text.replace("\r\n", "\n")
        with open(draft, encoding="utf-8") as f:
            section = f.read().replace("\r\n", "\n").rstrip("\n") + "\n\n"
        assert text.count(anchor) == 1, (name, anchor)
        assert section.splitlines()[0] not in text, (name, "already inserted")
        text = text.replace(anchor, section + anchor)
        for old, new in EDITS.get(name, []):
            assert text.count(old) == 1, (name, old[:60])
            text = text.replace(old, new)
        with open(name, "w", encoding="utf-8", newline="") as f:
            f.write(text.replace("\n", nl))
        print(name, "ok")


if __name__ == "__main__":
    main()
