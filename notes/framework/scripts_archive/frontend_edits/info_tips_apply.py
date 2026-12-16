"""Writes the information tips of info_tips_texts_*.py into the pages (interfaces.md, Section 9.3): for each (page, id)
the inner HTML of the element with that id (a span or a div of class info-pop) becomes the text, its LaTeX converted to
MathML with latex2mathml as definition_bubbles.py does it, so that the pages carry plain MathML; a tip that holds
equations gets the class info-math (wider, the block equations spaced). An id not found exactly once, or an element
that is not an info-pop, stops the script before any page is written. Arguments: the repository root and the texts
modules.

    python info_tips_apply.py <repository root> <info_tips_texts_x.py> [...]"""
import importlib.util
import re
import sys
from pathlib import Path

from latex2mathml.converter import convert

ROOT = Path(sys.argv[1]).resolve()
WEB = ROOT / "frontend" / "web"


def math(text):
    """Prose with $...$ (inline) and $$...$$ (block) LaTeX, to HTML with MathML, on one line."""
    text = text.replace("\\arg", "\\mathrm{arg}\\,")  # the converter does not know \arg

    def block(m):
        return convert(m.group(1).strip(), display="block")

    def inline(m):
        return convert(m.group(1).strip())
    text = re.sub(r"\$\$(.+?)\$\$", block, text, flags=re.S)
    text = re.sub(r"\$(.+?)\$", inline, text, flags=re.S)
    return " ".join(text.split())


def element(html, pid):
    """The opening tag's span, the inner HTML's start and end, and the tag name of the element with id pid."""
    if html.count(f'id="{pid}"') != 1:
        raise SystemExit(f"id {pid!r} found {html.count(f'id={chr(34)}{pid}{chr(34)}')} times")
    m = re.search(r'<(span|div)\b[^>]*\bid="%s"[^>]*>' % re.escape(pid), html)
    if not m or "info-pop" not in m.group(0):
        raise SystemExit(f"id {pid!r} is not on an info-pop span or div")
    tag = m.group(1)
    depth = 1
    for t in re.finditer(r"<(/?)%s\b[^>]*>" % tag, html[m.end():]):
        depth += -1 if t.group(1) else 1
        if depth == 0:
            return m, m.end(), m.end() + t.start(), tag
    raise SystemExit(f"id {pid!r}: no closing tag")


args = sys.argv[2:]
only = None  # --only id,id: write just those tips again, and none of the scripts' edits
if "--only" in args:
    i = args.index("--only")
    only = set(args[i + 1].split(","))
    args = args[:i] + args[i + 2:]
tips, js = {}, []
for path in args:
    spec = importlib.util.spec_from_file_location(Path(path).stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    tips.update(mod.TIPS)
    js += getattr(mod, "JS", [])  # (script, old, new): tips a page's script writes at run time
if only is not None:
    tips = {k: v for k, v in tips.items() if k[1] in only}
    js = []
    if {k[1] for k in tips} != only:
        raise SystemExit(f"--only: not found {sorted(only - {k[1] for k in tips})}")

# The scripts' run-time tips first, each old string found exactly once, before any file is written.
js_out = {}
for name, old, new in js:
    p = WEB / name
    if p not in js_out:
        raw = p.read_bytes()
        js_out[p] = [b"\r\n" in raw, raw.decode("utf-8").replace("\r\n", "\n"), 0]
    s = js_out[p][1]
    if s.count(old) != 1:
        raise SystemExit(f"{name}: expected one match, found {s.count(old)}: {old[:70]!r}")
    js_out[p][1] = s.replace(old, new)
    js_out[p][2] += 1

pages = {}
for (page, pid), text in tips.items():
    pages.setdefault(page, []).append((pid, text))
out = {}
for page, items in sorted(pages.items()):
    p = WEB / page
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    html = raw.decode("utf-8").replace("\r\n", "\n")
    for pid, text in items:
        m, a, b, tag = element(html, pid)
        inner = math(text)
        opening = m.group(0)
        if "<math" in inner and "info-math" not in opening:
            opening = re.sub(r'class="info-pop', 'class="info-pop info-math', opening, count=1)
        html = html[:m.start()] + opening + inner + html[b:]
    out[p] = (crlf, html, len(items))
for p, (crlf, html, n) in out.items():
    p.write_bytes((html.replace("\n", "\r\n") if crlf else html).encode("utf-8"))
    print(f"{p.name}: {n} tips written")
for p, (crlf, s, n) in js_out.items():
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(f"{p.name}: {n} run-time tip edits")
