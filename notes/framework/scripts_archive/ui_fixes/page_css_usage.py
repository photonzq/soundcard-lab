"""Which pages use each rule of frontend/web/style.css (ui_audit.md, SHR-21), read from the files: for every class,
id and attribute in a rule's selectors, the pages whose markup names it (class, id or attribute) or that load a script
whose strings name it (comments taken out first; a class is also found where a script builds it from a string that
ends in "-", such as "trace-key-" + n). A selector's pages are those that name all of its classes, ids and attributes
(every page for a selector of element names only); a rule's pages are its selectors' pages together. The rules that a
single page uses are marked "ONE", with the page; for each name the files that hold it are printed, so that a common
word (block, wire, live) found in an unrelated string can be told apart by eye. Prints only:

    python notes/framework/scripts_archive/ui_fixes/page_css_usage.py [frontend/web]

Then, for each rule that a single page uses, the cascade after a move to that page's own stylesheet: the rules that
it then follows but followed before (the later rules of style.css that stay and that the page uses, and the page's
own rules in its
<style> block or its own .css file) and that have a selector of the same specificity, a property in common and a last
compound selector that could meet the same element (no two different ids or element names). Only such a pair can
change which declaration wins, so each one printed is to be looked at.
"""
import re
import sys
from pathlib import Path

WEB = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[4] / "frontend" / "web"
PAGES = ["index", "generator", "lockin", "fra", "sweeps", "impedance", "meters", "files", "filters", "calibration"]


def strip_comments_css(text):
    return re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m.group(0)), text, flags=re.S)


def parse_rules(text):
    """[(line, selectors, body, media)] for every style rule, also those inside @media; @font-face is skipped."""
    clean = strip_comments_css(text)
    rules = []

    def walk(start, end, media):
        i = start
        while i < end:
            j = clean.find("{", i, end)
            if j < 0:
                break
            head = clean[i:j].strip()
            depth, k = 1, j + 1
            while depth:
                if clean[k] == "{":
                    depth += 1
                elif clean[k] == "}":
                    depth -= 1
                k += 1
            line = clean.count("\n", 0, i + (len(clean[i:j]) - len(clean[i:j].lstrip()))) + 1
            if head.startswith("@media"):
                walk(j + 1, k - 1, head)
            elif not head.startswith("@"):
                sels = [s.strip() for s in head.split(",")]
                rules.append((line, sels, clean[j + 1:k - 1], media))
            i = k

    walk(0, len(clean), None)
    return rules


def names(selector):
    """The classes, ids and attribute names of a selector."""
    cls = re.findall(r"\.([\w-]+)", re.sub(r"\[[^\]]*\]", "", selector))
    ids = re.findall(r"#([\w-]+)", selector)
    attrs = [a for a in re.findall(r"\[([\w-]+)", selector) if a not in ("type", "display", "aria-current", "open")]
    return [("class", c) for c in cls] + [("id", i) for i in ids] + [("attr", a) for a in attrs]


def specificity(selector):
    """(ids, classes + attributes + pseudo-classes, elements) of a selector; :not() counts its argument."""
    s = re.sub(r":not\(([^)]*)\)", r" \1", selector)
    ids = len(re.findall(r"#[\w-]+", s))
    attrs = len(re.findall(r"\[[^\]]*\]", s))
    s2 = re.sub(r"\[[^\]]*\]", "", s)
    cls = len(re.findall(r"\.[\w-]+", s2))
    pseudo_el = len(re.findall(r"::[\w-]+", s2))
    pseudo = len(re.findall(r"(?<!:):[\w-]+(?:\([^)]*\))?", s2))
    elems = len([t for t in re.findall(r"(?:^|[\s>+~])([a-z][\w-]*)", s2) if t])
    return ids, cls + attrs + pseudo, elems + pseudo_el


def last_compound(sel):
    return re.split(r"\s+|>|\+|~", sel.strip())[-1]


def compatible(c1, c2):
    """False when two compound selectors cannot meet one element: two different ids or two different element names."""
    i1, i2 = set(re.findall(r"#([\w-]+)", c1)), set(re.findall(r"#([\w-]+)", c2))
    if i1 and i2 and not (i1 & i2):
        return False
    t1, t2 = re.match(r"[a-z][\w-]*", c1), re.match(r"[a-z][\w-]*", c2)
    return not (t1 and t2 and t1.group(0) != t2.group(0))


def props(body):
    return {d.split(":")[0].strip() for d in body.split(";") if ":" in d}


def js_strings(src):
    src = re.sub(r"/\*.*?\*/", " ", src, flags=re.S)
    src = re.sub(r"(?m)(^|[^:\\'\"`])//.*$", r"\1", src)
    return [m.group(0) for m in re.finditer(r"'(?:\\.|[^'\\\n])*'|\"(?:\\.|[^\"\\\n])*\"|`(?:\\.|[^`\\])*`", src)]


def built_prefixes(src):
    """Class prefixes a script builds by concatenation: a string literal ending in "-" followed by + or ${."""
    return set(re.findall(r"[\"'`]([\w-]{2,}-)[\"'`]\s*\+", src)) | set(re.findall(r"([\w-]{2,}-)\$\{", src))


def word(name):
    return re.compile(r"(?<![\w-])" + re.escape(name) + r"(?![\w-])")


def own_rules(page, html):
    """The rules of a page's own <style> block and its own .css files other than style.css."""
    text = "".join(re.findall(r"<style>(.*?)</style>", html, flags=re.S))
    for css in re.findall(r'<link rel="stylesheet" href="/static/([\w.-]+\.css)">', html):
        if css != "style.css":
            text += (WEB / css).read_text(encoding="utf-8")
    return parse_rules(text)


def main():
    css = (WEB / "style.css").read_text(encoding="utf-8")
    pages = {}
    script_pages = {}
    for p in PAGES:
        html = (WEB / f"{p}.html").read_text(encoding="utf-8")
        scripts = re.findall(r'<script src="/static/([\w.-]+)"', html)
        for s in scripts:
            script_pages.setdefault(s, []).append(p)
        pages[p] = (html, scripts)
    raw = {s: (WEB / s).read_text(encoding="utf-8") for s in script_pages}
    js = {s: " ".join(js_strings(t)) for s, t in raw.items()}
    prefixes = {s: built_prefixes(t) for s, t in raw.items()}

    def found(kind, name):
        """{page: [files]} for a class, id or attribute."""
        out = {}
        w = word(name)
        for p, (html, scripts) in pages.items():
            hits = []
            if kind == "class":
                if any(w.search(v) for v in re.findall(r'\bclass="([^"]*)"', html)):
                    hits.append(f"{p}.html")
            elif kind == "id":
                if re.search(r'\bid="' + re.escape(name) + '"', html):
                    hits.append(f"{p}.html")
            elif re.search(r"\b" + re.escape(name) + r"\b", html):
                hits.append(f"{p}.html")
            for s in scripts:
                if w.search(js[s]):
                    hits.append(s)
                elif kind == "class" and any(name.startswith(x) for x in prefixes[s]):
                    hits.append(s + " (built)")
            if hits:
                out[p] = hits
        return out

    rules = parse_rules(css)
    used = []
    for line, sels, body, media in rules:
        rule_pages = set()
        detail = []
        for sel in sels:
            ns = names(sel)
            if not ns:
                rule_pages |= set(PAGES)
                continue
            sp = set(PAGES)
            for kind, name in ns:
                f = found(kind, name)
                sp &= set(f)
                detail.append(f"{kind} {name}: " + "; ".join(f"{p} ({', '.join(h)})" for p, h in f.items()))
            rule_pages |= sp
        mark = f"ONE {sorted(rule_pages)[0]}" if len(rule_pages) == 1 else ("NONE" if not rule_pages else
                                                                           f"{len(rule_pages)} pages")
        used.append((line, sels, body, media, rule_pages))
        print(f"{line:5d}  {', '.join(sels)}{'  [' + media + ']' if media else ''}\n       {mark}: "
              f"{', '.join(p for p in PAGES if p in rule_pages)}")
        for d in detail:
            print(f"         {d}")

    print("\nThe cascade after the moves: pairs of the same specificity, a common property and a possible common element")
    own = {p: own_rules(p, pages[p][0]) for p in PAGES}
    n_pairs = 0
    for a, (line, sels, body, media, rp) in enumerate(used):
        if len(rp) != 1:
            continue
        page = next(iter(rp))
        later = [(f"style.css {l2}", s2, b2) for l2, s2, b2, m2, rp2 in used[a + 1:] if len(rp2) > 1 and page in rp2]
        later += [(f"{page} own {l2}", s2, b2) for l2, s2, b2, m2 in own[page]]
        for where, sels2, body2 in later:
            shared = props(body) & props(body2)
            if not shared:
                continue
            hit = [f"{s1}  /  {s2}" for s1 in sels for s2 in sels2
                   if specificity(s1) == specificity(s2) and compatible(last_compound(s1), last_compound(s2))]
            if hit:
                n_pairs += 1
                print(f"  style.css {line} ({page}) then {where}: {sorted(shared)}: " + " | ".join(hit[:4]))
    print(f"{n_pairs} pairs")


if __name__ == "__main__":
    main()
