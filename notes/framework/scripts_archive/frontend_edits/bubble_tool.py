"""Rewrites an information bubble of a page in the headed form of framework_plan.md, Sections 78.4 to 78.6, keeping
its equations' MathML exactly as it is.

    python <this file> extract <page> <id>          the bubble's text, each equation as [[k]], and a plain-text preview
                                                    of each equation
    python <this file> apply <page> <id> <source>   the bubble rebuilt from a source file (bubbles/<page>__<id>.txt)

A source file has one element a line: "T: ..." a text line (info-text), "H: ..." a head (info-head), "- ..." an item
(info-item, its bullet added); a line that starts with two spaces continues the one before; blank lines and lines
that start with "#" are skipped. In the text, [[k]] stands for the bubble's equation k as extract numbered it, inline,
and [[k|block]] for it on a line of its own, its MathML taken unchanged from the bubble at the commit the source's
line "# base: <commit>" names; $...$ stands for a new inline equation in LaTeX (latex2mathml), $$...$$ for one on a
line of its own. A number and its unit are kept on one line. apply refuses an [[k]] that does not exist and names every old equation the source leaves out, so
that none is dropped unseen. Run from the repository's root."""
import html
import re
import subprocess
import sys
from pathlib import Path

from latex2mathml.converter import convert

WEB = Path("frontend/web")
MATH = re.compile(r"<math\b.*?</math>", re.S)


def bubble_span(s, pid):
    """The start and end of the bubble's inner HTML: after its opening tag, up to its own closing tag."""
    m = re.search(r'<(span|div)\b[^>]*\bid="' + re.escape(pid) + r'"[^>]*>', s)
    if not m or s.count(f'id="{pid}"') != 1:
        sys.exit(f"{pid}: not found once")
    tag, k = m.group(1), m.end()
    depth, pos = 1, k
    while depth:
        a, b = s.find(f"<{tag}", pos), s.find(f"</{tag}>", pos)
        if b < 0:
            sys.exit(f"{pid}: its closing tag not found")
        if a != -1 and a < b:
            depth, pos = depth + 1, a + len(tag) + 1
        else:
            depth, pos = depth - 1, b + len(tag) + 3
    return k, pos - len(tag) - 3


def preview(math_html):
    """A plain-text look at an equation: its MathML's text, spaced."""
    t = re.sub(r"<[^>]+>", " ", math_html)
    return " ".join(html.unescape(t).split())


def extract(page, pid):
    s = (WEB / page).read_text(encoding="utf-8")
    head = subprocess.run(["git", "rev-parse", "--short=8", "HEAD"], capture_output=True, text=True).stdout.strip()
    print(f"# base: {head}   (the page as committed there must be the one read here)")
    a, b = bubble_span(s, pid)
    inner = s[a:b]
    maths = MATH.findall(inner)
    k = iter(range(len(maths)))
    text = MATH.sub(lambda m: f"[[{next(k)}]]", inner)
    text = re.sub(r"<br\s*/?>", "\n", text)
    text = html.unescape(re.sub(r"<[^>]+>", "", text))
    print(" ".join(text.split()))
    print()
    for i, mh in enumerate(maths):
        print(f"[[{i}]] {'block ' if 'display=\"block\"' in mh else ''}{preview(mh)}")


UNITS = (r"dB|dBFS|dBV|dBu|dBc|Hz|kHz|MHz|ms|µs|s|min|h|px|frames|samples|bins|periods|cycles|V|Pa|%|°|"
         r"kΩ|MΩ|Ω|pF|nF|µF|nH|µH|mH|mm|cm²|g|L|GB|MB|kB|bits|bytes|points|lines|taps|sections")


def keep_together(text):
    """Outside equations, a number and its unit, and the groups of a number written 36 860, joined by no-break spaces,
    and an equation and its ordinal's suffix ("-th") by a no-break hyphen, so that no line ends between them."""
    parts = re.split(r"(\$\$.+?\$\$|\$.+?\$|\[\[\d+(?:\|block)?\]\])", text)
    for i in range(0, len(parts), 2):
        if i:  # right after an equation: an ordinal's suffix, as in "the k-th", joined to it by a no-break hyphen
            parts[i] = re.sub(r"^-(th|st|nd|rd)\b", "\u2011\\1", parts[i])
        parts[i] = re.sub(r"(\d) (" + UNITS + r")(?![\w])", "\\1\u00a0\\2", parts[i])
        parts[i] = re.sub(r"(\d) (\d{3})(?!\d)", "\\1\u00a0\\2", parts[i])
    return "".join(parts)


def render(line, maths, used):
    line = keep_together(line)
    def old(m):
        i = int(m.group(1))
        if i >= len(maths):
            sys.exit(f"[[{i}]]: the bubble has {len(maths)} equations")
        used.add(i)
        if m.group(2):  # [[k|block]]: the equation on a line of its own
            return maths[i].replace('display="inline"', 'display="block"') if 'display="' in maths[i] else \
                maths[i].replace("<math ", '<math display="block" ', 1)
        return maths[i].replace('display="block"', 'display="inline"')
    line = re.sub(r"\[\[(\d+)(\|block)?\]\]", old, line)
    line = line.replace("\\arg", "\\mathrm{arg}\\,")
    line = re.sub(r"\$\$(.+?)\$\$", lambda m: convert(m.group(1).strip(), display="block"), line)
    return re.sub(r"\$(.+?)\$", lambda m: convert(m.group(1).strip()), line)


def apply(page, pid, source):
    p = WEB / page
    s = p.read_text(encoding="utf-8")
    a, b = bubble_span(s, pid)
    lines = Path(source).read_text(encoding="utf-8").split("\n")
    # the equations as numbered in the bubble of the commit the source was written from ("# base: <commit>")
    base = next((ln.split(":", 1)[1].strip() for ln in lines if ln.startswith("# base:")), None)
    if not base:
        sys.exit(f"{source}: no '# base: <commit>' line")
    old = subprocess.run(["git", "show", f"{base}:frontend/web/{page}"], capture_output=True, check=True).stdout
    old = old.decode("utf-8")
    oa, ob = bubble_span(old, pid)
    maths = MATH.findall(old[oa:ob])
    elems = []
    for raw in lines:
        if not raw.strip() or raw.startswith("#"):
            continue
        if raw.startswith("  ") and elems:
            elems[-1][1] += " " + raw.strip()
        elif raw.startswith("T: "):
            elems.append(["text", raw[3:].strip()])
        elif raw.startswith("H: "):
            elems.append(["head", raw[3:].strip()])
        elif raw.startswith("- "):
            elems.append(["item", raw[2:].strip()])
        else:
            sys.exit(f"{source}: a line of no kind: {raw[:60]!r}")
    used = set()
    out = []
    for kind, t in elems:
        body = render(t, maths, used)
        if kind == "item":
            body = "\u2022 " + body
        out.append(f'<span class="info-{kind}">{body}</span>')
    unused = [i for i in range(len(maths)) if i not in used]
    if unused:
        print("equations left out: " + "; ".join(f"[[{i}]] {preview(maths[i])}" for i in unused))
    s = s[:a] + "".join(out) + s[b:]
    p.write_text(s, encoding="utf-8", newline="\n")
    print(f"{pid}: {len(elems)} elements, {len(used)} of {len(maths)} old equations kept")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    cmd = sys.argv[1:]
    if cmd[:1] == ["extract"] and len(cmd) == 3:
        extract(cmd[1], cmd[2])
    elif cmd[:1] == ["apply"] and len(cmd) == 4:
        apply(cmd[1], cmd[2], cmd[3])
    else:
        sys.exit(__doc__)
