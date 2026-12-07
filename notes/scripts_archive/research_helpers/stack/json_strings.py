"""Extract human-readable "content"/"href"/"title"/"text" string values from
JSON embedded in a saved HTML page (for JS-rendered sites).

Usage: python -I json_strings.py <file.html> [min_len]
Prints unique strings in document order. Standard library only.
"""
import re
import sys
import json
import html

path = sys.argv[1]
min_len = int(sys.argv[2]) if len(sys.argv) > 2 else 3
raw = open(path, "rb").read().decode("utf-8", errors="replace")
pat = re.compile(r'"(content|href|title|text|label|description|link|url|cooked|raw|excerpt|created_at|updated_at|username|name)"\s*:\s*"((?:[^"\\]|\\.)*)"')
seen = set()
for m in pat.finditer(raw):
    key, val = m.group(1), m.group(2)
    try:
        s = json.loads('"' + val + '"')
    except Exception:
        s = val
    s = html.unescape(s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = " ".join(s.split())
    if len(s) < min_len or s in seen:
        continue
    seen.add(s)
    print(f"[{key}] {s}")
