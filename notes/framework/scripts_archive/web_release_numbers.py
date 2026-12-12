"""What the pages cost to send, and what a release build could take off it (framework_plan.md, the section on
optimising the release package). For every page (frontend/web/*.html) it lists the files the page loads (its own
HTML, its scripts and style sheets, the fonts once) and sums them raw, deflated as gzip at level 6 (what a server
would send with Content-Encoding: gzip), with the scripts' comments and indentation taken out (a minifier's safe part,
names kept), and with both. The comments are taken out by a small tokenizer that knows strings, template literals and
regular-expression literals; every stripped script is checked to still parse (`node --check`), so that the sizes
belong to working code. Nothing is written into the repository; the stripped scripts go to a temporary folder.

    python web_release_numbers.py <repository root>"""
import gzip
import pathlib
import re
import subprocess
import sys
import tempfile

ROOT = pathlib.Path(sys.argv[1])
WEB = ROOT / "frontend" / "web"

REGEX_BEFORE = set("(,=:[!&|?{};+-*%<>~^")
REGEX_KEYWORDS = {"return", "typeof", "case", "do", "else", "in", "of", "new", "delete", "void", "throw", "yield",
                  "await", "instanceof"}


def strip_js(src):
    """The script without its comments, with each line's indentation and trailing spaces removed and empty lines
    dropped. Line ends stay, so that automatic semicolon insertion reads the code as before."""
    out, i, n = [], 0, len(src)
    last = ""  # the last significant character or word, to tell a regular expression from a division

    def word_before():
        m = re.search(r"([A-Za-z_$][\w$]*)\s*$", "".join(out[-40:]))
        return m.group(1) if m else ""

    while i < n:
        c = src[i]
        if c == "/" and i + 1 < n and src[i + 1] == "/":
            j = src.find("\n", i)
            i = n if j < 0 else j
            continue
        if c == "/" and i + 1 < n and src[i + 1] == "*":
            j = src.find("*/", i + 2)
            i = n if j < 0 else j + 2
            out.append(" ")
            continue
        if c in "'\"":
            j = i + 1
            while j < n and src[j] != c:
                j += 2 if src[j] == "\\" else 1
            out.append(src[i:j + 1])
            i = j + 1
            last = c
            continue
        if c == "`":
            j, depth = i + 1, 0
            while j < n:
                if src[j] == "\\":
                    j += 2
                    continue
                if src[j] == "`" and depth == 0:
                    break
                if src[j:j + 2] == "${":
                    depth += 1
                    j += 2
                    continue
                if src[j] == "}" and depth > 0:
                    depth -= 1
                j += 1
            out.append(src[i:j + 1])
            i = j + 1
            last = "`"
            continue
        if c == "/" and (last == "" or last in REGEX_BEFORE or word_before() in REGEX_KEYWORDS):
            j, cls = i + 1, False
            while j < n:
                if src[j] == "\\":
                    j += 2
                    continue
                if src[j] == "[":
                    cls = True
                elif src[j] == "]":
                    cls = False
                elif src[j] == "/" and not cls:
                    break
                elif src[j] == "\n":
                    break
                j += 1
            j += 1
            while j < n and (src[j].isalpha()):
                j += 1
            out.append(src[i:j])
            i = j
            last = "/"
            continue
        out.append(c)
        if not c.isspace():
            last = c if not (c.isalnum() or c in "_$") else "w"
        i += 1
    lines = [ln.strip() for ln in "".join(out).split("\n")]
    return "\n".join(ln for ln in lines if ln) + "\n"


def gz(b):
    return len(gzip.compress(b, 6))


def main():
    tmp = pathlib.Path(tempfile.mkdtemp(prefix="webstrip-"))
    stripped, bad = {}, []
    for js in sorted(WEB.glob("*.js")):
        s = strip_js(js.read_text(encoding="utf-8"))
        out = tmp / js.name
        out.write_text(s, encoding="utf-8")
        r = subprocess.run(["node", "--check", str(out)], capture_output=True, text=True)
        if r.returncode != 0:
            bad.append(js.name)
        stripped[js.name] = s.encode("utf-8")
    print(f"stripped scripts that still parse: {len(stripped) - len(bad)} of {len(stripped)}" +
          (f"; not: {bad}" if bad else ""))
    fonts = sorted((WEB / "fonts").glob("*")) if (WEB / "fonts").exists() else []
    font_bytes = sum(f.stat().st_size for f in fonts)
    print(f"fonts: {len(fonts)} files, {font_bytes / 1024:.1f} KiB (woff2, cached a day)")
    print("page | files | raw KiB | gzip KiB | stripped KiB | stripped+gzip KiB | scripts raw -> stripped")
    tot = [0, 0, 0, 0]
    for html in sorted(WEB.glob("*.html")):
        text = html.read_text(encoding="utf-8")
        srcs = re.findall(r'<script[^>]+src="/static/([^"]+)"', text)
        css = re.findall(r'<link[^>]+href="/static/([^"]+\.css)"', text)
        raw = gzs = st = stgz = 0
        js_raw = js_st = 0
        for name in [None] + srcs + css:
            b = html.read_bytes() if name is None else (WEB / name).read_bytes() if (WEB / name).exists() else b""
            raw += len(b)
            gzs += gz(b)
            if name is not None and name.endswith(".js") and name in stripped:
                s = stripped[name]
                js_raw += len(b)
                js_st += len(s)
            else:
                s = b
            st += len(s)
            stgz += gz(s)
        print(f"{html.name} | {1 + len(srcs) + len(css)} | {raw / 1024:.1f} | {gzs / 1024:.1f} | {st / 1024:.1f} | "
              f"{stgz / 1024:.1f} | {js_raw / 1024:.1f} -> {js_st / 1024:.1f}")
        for k, v in enumerate((raw, gzs, st, stgz)):
            tot[k] += v
    allraw = sum(len((WEB / n).read_bytes()) for n in stripped)
    allst = sum(len(s) for s in stripped.values())
    allgz = sum(gz((WEB / n).read_bytes()) for n in stripped)
    allstgz = sum(gz(s) for s in stripped.values())
    print(f"all scripts: raw {allraw / 1024:.1f} KiB, stripped {allst / 1024:.1f} KiB ({100 * (1 - allst / allraw):.0f} % "
          f"less); gzip {allgz / 1024:.1f} KiB, stripped then gzip {allstgz / 1024:.1f} KiB "
          f"({100 * (1 - allstgz / allgz):.0f} % less)")


if __name__ == "__main__":
    main()
