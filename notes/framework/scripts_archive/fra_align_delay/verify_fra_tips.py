"""Compare each information tip of a page with its source's conversion (info_tips_texts_<page>.py, as
info_tips_apply.py converts it), and the run-time tips of its script with the JS entries' new strings: prints each tip
that differs. Arguments: the repository root, the texts module and the page.

    python verify_fra_tips.py <repository root> <info_tips_texts_fra.py> fra.html"""
import importlib.util
import re
import sys
from pathlib import Path

from latex2mathml.converter import convert

ROOT = Path(sys.argv[1]).resolve()
spec = importlib.util.spec_from_file_location("texts", sys.argv[2])
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
page = sys.argv[3]


def math(text):  # as info_tips_apply.py
    text = text.replace("\\arg", "\\mathrm{arg}\\,")
    text = re.sub(r"\$\$(.+?)\$\$", lambda m: convert(m.group(1).strip(), display="block"), text, flags=re.S)
    text = re.sub(r"\$(.+?)\$", lambda m: convert(m.group(1).strip()), text, flags=re.S)
    return " ".join(text.split())


html = (ROOT / "frontend" / "web" / page).read_text(encoding="utf-8").replace("\r\n", "\n")
bad = 0
n = 0
for (pg, pid), text in mod.TIPS.items():
    if pg != page:
        continue
    n += 1
    m = re.search(r'<(span|div)\b[^>]*\bid="%s"[^>]*>' % re.escape(pid), html)
    tag = m.group(1)
    depth, end = 1, None
    for t in re.finditer(r"<(/?)%s\b[^>]*>" % tag, html[m.end():]):
        depth += -1 if t.group(1) else 1
        if depth == 0:
            end = m.end() + t.start()
            break
    if html[m.end():end] != math(text):
        bad += 1
        print("differs:", pid)
for name, old, new in getattr(mod, "JS", []):
    s = (ROOT / "frontend" / "web" / name).read_text(encoding="utf-8").replace("\r\n", "\n")
    if s.count(new) != 1:
        bad += 1
        print(f"{name}: a run-time tip differs from its source: {new[:70]!r}")
print(f"{n} tips of {page} compared, {bad} differ")
