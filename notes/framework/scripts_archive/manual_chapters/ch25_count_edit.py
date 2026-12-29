"""A one-off edit first typed inline: after the review's numbers raised ch25_numbers.py's checks from 134 to 145, the
count written in the source map's Chapter 25 section and in commit_ch25.py, and commit_ch25.py given
ch25_numbers_review.py among its files and rows.

Usage, from the repository's root: python notes/framework/scripts_archive/manual_chapters/ch25_count_edit.py
"""
p = "notes/manual/source_map.md"
raw = open(p, "rb").read().decode("utf-8")
crlf = "\r\n" in raw
t = raw.replace("\r\n", "\n").replace("recomputes every number the chapter substitutes (134 checks,\n  none off)",
                                      "recomputes every number the chapter substitutes (145 checks,\n  none off)")
open(p, "wb").write((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
p = "notes/framework/scripts_archive/manual_chapters/commit_ch25.py"
t = open(p, encoding="utf-8").read()
t = t.replace("the spreads and the bounds on the STI's scatter; 134 checks.",
              "the spreads and the bounds on the STI's scatter; 145 checks.")
t = t.replace("ch25_numbers.py (134 checks)", "ch25_numbers.py (145 checks)")
t = t.replace('"pdf_pages.py", "ch25_numbers.py", "ch25_numbers_rounding.py", "commit_ch25.py")',
              '"pdf_pages.py", "ch25_numbers.py", "ch25_numbers_rounding.py", "ch25_numbers_review.py", '
              '"commit_ch25.py")')
row = ('    "| `manual_chapters/ch25_numbers_review.py` | A one-off edit first typed inline: `ch25_numbers.py` given '
       'the "\n'
       '    "numbers the chapter gained from the review against the notes and the sources (the filters at the next '
       'base-10 "\n'
       '    "centre, the factor below which the STI\'s bound holds, 27.288). | Historical |\\n"\n')
anchor = '    "| `manual_chapters/commit_ch25.py` |'
if "ch25_numbers_review.py` |" not in t and t.count(anchor) == 1:
    t = t.replace(anchor, row + anchor)
open(p, "w", encoding="utf-8").write(t)
print("updated")
