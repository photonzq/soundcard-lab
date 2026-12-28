"""Prints the text of chosen sections of the PNG third edition (W3C Recommendation of 24 June 2025,
https://www.w3.org/TR/2025/REC-png-3-20250624/) from its HTML, saved from w3.org, by their section ids (such as
5CRC-algorithm, 11iTXt, 11tIME, D-CRCAppendix): the source read for framework_plan.md, Section 170.9.
Usage: png_spec_sections.py HTML_FILE ID ...
"""
import html
import re
import sys

src = open(sys.argv[1], encoding="utf-8").read()
ids = sys.argv[2:]


def text_of(fragment):
    fragment = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", fragment, flags=re.S)
    fragment = re.sub(r"<br\s*/?>", "\n", fragment)
    fragment = re.sub(r"</(p|li|tr|h\d|dt|dd|pre|table|div)>", "\n", fragment)
    fragment = re.sub(r"</t[dh]>", " | ", fragment)
    fragment = re.sub(r"<[^>]+>", "", fragment)
    fragment = html.unescape(fragment)
    fragment = re.sub(r"[ \t]+", " ", fragment)
    return re.sub(r"\n\s*\n+", "\n", fragment).strip()


for sid in ids:
    m = re.search(r'<section[^>]*id="%s"[^>]*>' % re.escape(sid), src)
    if not m:
        print("=== not found:", sid)
        continue
    start = m.start()
    depth, i = 0, start
    for t in re.finditer(r"<(/?)section\b[^>]*>", src[start:]):
        depth += -1 if t.group(1) else 1
        if depth == 0:
            end = start + t.end()
            break
    print("=" * 20, sid)
    print(text_of(src[start:end]))
