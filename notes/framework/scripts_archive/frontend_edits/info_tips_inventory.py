"""Inventory of the pages' information tips (interfaces.md, Section 9.3): every element of class info-pop in the pages
of frontend/web, with its page, its id, the text next to its icon (the label, summary or heading it explains) and its
text, MathML read out as linear text (a_b, a^b, (a)/(b), sqrt(a), sums and integrals by their operators), so that the
tips can be read and reviewed in one file. Tips that a script writes are listed by the script's name and line. Writes a
Markdown file. Arguments: the repository root and the output file.

    python info_tips_inventory.py <repository root> <output.md>"""
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
OUT = Path(sys.argv[2]).resolve()
WEB = ROOT / "frontend" / "web"
VOID = {"input", "br", "meta", "link", "img", "hr", "col", "source", "wbr", "area", "base", "embed", "track", "mspace"}


class Node:
    def __init__(self, tag, attrs, parent):
        self.tag, self.attrs, self.parent, self.children = tag, dict(attrs), parent, []


class Tree(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.root = Node("root", [], None)
        self.cur = self.root

    def handle_starttag(self, tag, attrs):
        n = Node(tag, attrs, self.cur)
        self.cur.children.append(n)
        if tag not in VOID:
            self.cur = n

    def handle_startendtag(self, tag, attrs):
        self.cur.children.append(Node(tag, attrs, self.cur))

    def handle_endtag(self, tag):
        n = self.cur
        while n is not self.root and n.tag != tag:
            n = n.parent
        if n is not self.root:
            self.cur = n.parent

    def handle_data(self, data):
        self.cur.children.append(data)


def text(n):
    """Linear text of a node, MathML read out."""
    if isinstance(n, str):
        return n
    k = [text(c) for c in n.children]
    t = n.tag
    if t == "msub" and len(k) >= 2:
        return f"{k[0]}_{{{k[1]}}}"
    if t == "msup" and len(k) >= 2:
        return f"{k[0]}^{{{k[1]}}}"
    if t == "msubsup" and len(k) >= 3:
        return f"{k[0]}_{{{k[1]}}}^{{{k[2]}}}"
    if t in ("munder",) and len(k) >= 2:
        return f"{k[0]}_{{{k[1]}}}"
    if t in ("mover",) and len(k) >= 2:
        return f"{k[0]}^{{{k[1]}}}"
    if t == "munderover" and len(k) >= 3:
        return f"{k[0]}_{{{k[1]}}}^{{{k[2]}}}"
    if t == "mfrac" and len(k) >= 2:
        return f"({k[0]})/({k[1]})"
    if t == "msqrt":
        return f"sqrt({''.join(k)})"
    if t == "mroot" and len(k) >= 2:
        return f"root{k[1]}({k[0]})"
    if t == "math":
        body = "".join(k)
        return f" [{body.strip()}] " if n.attrs.get("display") == "block" else f"${body.strip()}$"
    if t in ("li",):
        return "\n- " + "".join(k).strip()
    if t in ("p", "div", "ul", "ol") and n.attrs.get("class", "").find("info-pop") < 0:
        return "\n" + "".join(k).strip() + "\n"
    if t == "br":
        return "\n"
    return "".join(k)


def walk(n):
    if isinstance(n, str):
        return
    yield n
    for c in n.children:
        yield from walk(c)


def anchor_text(pop):
    """The text of the element the tip explains: its parent without the tip and the icons."""
    p = pop.parent
    while p is not None and p.tag in ("button",):
        p = p.parent
    if p is None:
        return ""
    parts = []
    for c in p.children:
        if c is pop:
            continue
        if isinstance(c, Node) and ("info-pop" in c.attrs.get("class", "") or "info" == c.attrs.get("class", "")):
            continue
        if isinstance(c, Node) and c.tag in ("select", "input", "textarea"):
            parts.append(f"[{c.tag} #{c.attrs.get('id', '')}]")
            continue
        parts.append(text(c))
    t = " ".join(" ".join(parts).split())
    if len(t) < 3 and p.parent is not None:  # an icon on its own: the text before it in the grandparent
        t = " ".join(text(p.parent).split())[:160]
    return t[:200]


def clean(t):
    t = re.sub(r"[ \t\r\f\v]+", " ", t)
    t = re.sub(r"\n\s*\n+", "\n", t)
    return t.strip()


lines = ["# Information tips of the pages", ""]
count = 0
for page in sorted(WEB.glob("*.html")):
    tree = Tree()
    tree.feed(page.read_text(encoding="utf-8"))
    pops = [n for n in walk(tree.root) if "info-pop" in n.attrs.get("class", "")]
    if not pops:
        continue
    lines += [f"## {page.name} ({len(pops)})", ""]
    for pop in pops:
        count += 1
        pid = pop.attrs.get("id", "(no id)")
        math = "info-math" in pop.attrs.get("class", "")
        lines += [f"### {page.name} #{pid}{' (equations)' if math else ''}", "",
                  f"Next to: {anchor_text(pop)}", "", clean(text(pop)), ""]
lines += ["## Tips written by scripts", ""]
for js in sorted(WEB.glob("*.js")):
    for i, ln in enumerate(js.read_text(encoding="utf-8").splitlines(), 1):
        if "info-pop" in ln:
            lines.append(f"- {js.name}:{i}: `{ln.strip()[:220]}`")
OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(f"{count} tips in the pages written to {OUT}")
