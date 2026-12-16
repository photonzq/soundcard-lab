"""Collects the proposed texts of a review of the information tips into a texts module for info_tips_apply.py: each
block between '---BEGIN #<id>---' and '---END #<id>---', under the last heading naming '<page>.html #<id>', becomes
TIPS[page, id]. Ids given with --skip (tips a script writes at run time) are left out. The module is then edited by
hand where the review's text needs it. Arguments: the review's text file, the module to write, the module's docstring
title, and --skip ids.

    python info_tips_from_report.py <review.txt> <info_tips_texts_x.py> "<title>" [--skip id ...]"""
import re
import sys
from pathlib import Path

src, dst, title = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
skip = set(sys.argv[sys.argv.index("--skip") + 1:]) if "--skip" in sys.argv else set()
text = src.read_text(encoding="utf-8")
page_of, page = {}, None
for line in text.splitlines():
    m = re.match(r"#+\s+([a-z_]+\.html)\s+#([\w-]+)", line.strip())
    if m:
        page_of[m.group(2)] = m.group(1)
blocks = re.findall(r"---BEGIN #([\w-]+)---\n(.*?)\n---END #\1---", text, flags=re.S)
out = [f'"""{title}"""', "", "TIPS = {}", ""]
n = 0
for pid, body in blocks:
    if pid in skip:
        continue
    if pid not in page_of:
        raise SystemExit(f"no page heading for #{pid}")
    body = body.strip().replace('"""', '\\"\\"\\"')
    out += [f'TIPS["{page_of[pid]}", "{pid}"] = r"""{body}"""', ""]
    n += 1
dst.write_text("\n".join(out), encoding="utf-8")
print(f"{n} tips written to {dst.name}; skipped {sorted(skip & {p for p, _ in blocks})}")
