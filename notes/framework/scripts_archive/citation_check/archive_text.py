"""Search Internet Archive full texts for two book passages (usage: python archive_text.py <download_dir>).

1. Abramowitz & Stegun: the page that starts Table 25.4 (Gaussian integration).
2. Bode 1945: Chapter XIV title, section 14.7 and equation (14-14).
Each found text is saved; matching lines are printed with their neighbours.
"""
import json
import os
import re
import sys
import urllib.parse
import urllib.request


def get(url, timeout=120):
    req = urllib.request.Request(url, headers={"User-Agent": "refcheck/1.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def search(q):
    url = ("https://archive.org/advancedsearch.php?q=" + urllib.parse.quote(q) +
           "&fl%5B%5D=identifier&fl%5B%5D=title&fl%5B%5D=year&rows=15&output=json")
    return json.loads(get(url))["response"]["docs"]


def djvu_text(ident):
    meta = json.loads(get(f"https://archive.org/metadata/{ident}"))
    names = [f["name"] for f in meta.get("files", []) if f["name"].endswith("_djvu.txt")]
    if not names:
        return None, None
    try:
        return names[0], get(f"https://archive.org/download/{ident}/{urllib.parse.quote(names[0])}").decode("utf-8", "replace")
    except Exception as e:
        return names[0], f"ERROR {e}"


def show(text, patterns, ctx=3, limit=12):
    lines = text.splitlines()
    n = 0
    for i, line in enumerate(lines):
        if any(re.search(p, line) for p in patterns):
            print("   ---- line", i)
            for j in range(max(0, i - ctx), min(len(lines), i + ctx + 1)):
                print("   |", lines[j][:150])
            n += 1
            if n >= limit:
                break


def main():
    out = sys.argv[1]
    os.makedirs(out, exist_ok=True)
    jobs = [
        ("title:(handbook of mathematical functions) AND creator:(abramowitz)",
         [r"Table 25\.4", r"ABSCISSAS AND WEIGHT FACTORS FOR GAUSSIAN", r"\.33998 10435"], 4),
        ("title:(network analysis and feedback amplifier design) AND year:1945",
         [r"CHAPTER XIV", r"^\s*14\.7", r"\(14-14\)", r"coth"], 4),
    ]
    for q, pats, maxitems in jobs:
        print("== search:", q)
        try:
            docs = search(q)
        except Exception as e:
            print("  FAIL search", e)
            continue
        for d in docs[:maxitems]:
            ident = d["identifier"]
            print(f" -- {ident}  {d.get('title')}  {d.get('year')}")
            try:
                name, text = djvu_text(ident)
            except Exception as e:
                print("    FAIL metadata", e)
                continue
            if text is None:
                print("    no djvu text")
                continue
            if text.startswith("ERROR"):
                print("   ", text[:200])
                continue
            open(os.path.join(out, ident + ".txt"), "w", encoding="utf-8").write(text)
            print(f"    {name}: {len(text)} chars")
            show(text, pats)


if __name__ == "__main__":
    main()
