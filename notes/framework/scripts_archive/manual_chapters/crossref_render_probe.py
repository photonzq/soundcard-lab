"""How a test build of the manual renders its references, headings and equation numbers: the probes first run (from
standard input) on Chapter 19 built with pandoc 3.15 and pandoc-crossref 0.3.27 before metadata.yaml existed, which
showed the filter's default prefixes ("sec. 1.3", "tbl. 1", "fig. 3") and the equation numbers as "(1)" after a
2 em space inside the MathML; kept as the record.
Usage: python crossref_render_probe.py <built.html>
"""
import html
import re
import sys

t = open(sys.argv[1], encoding="utf-8").read()
body = t[t.find("<body"):]
text = html.unescape(re.sub("<[^>]+>", "", re.sub("<math.*?</math>", "[math]", body, flags=re.S)))
for probe in ["For a cosine sum it is", "lists the windows with their figures", "shows the",
              "where the bar is the average", "Three successive FFT frames"]:
    i = text.find(probe)
    print(repr(text[max(0, i - 120): i + 200]) if i >= 0 else f"not found: {probe}")
    print()
heads = re.findall("<h[1-3][^>]*>(.*?)</h[1-3]>", body, flags=re.S)
print([html.unescape(re.sub("<[^>]+>", "", h)).strip() for h in heads[:8]])
i = t.find('id="eq:spec-dft"')
j = t.find("</math>", i)
print(t[j - 900: j + 10] if i >= 0 else "the first equation's label is not in the page")
