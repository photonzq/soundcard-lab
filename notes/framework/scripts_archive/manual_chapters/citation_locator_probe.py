"""Shows how pandoc's citeproc renders citations whose page numbers hold a hyphen, such as the SR830 manual's
"3-21" (chapter 3, page 21), written in several ways, so that the manual can use one that prints the number as it is
printed in the source rather than as a page range. With chapter files given, it also prints every distinct citation
in them (cross-references left out) beside its rendering.

Usage: python citation_locator_probe.py <manual folder> <pandoc> [chapter.md ...]
The Markdown goes to pandoc on its standard input; nothing is written to disk.
"""
import re
import subprocess
import sys

folder, pandoc, chapters = sys.argv[1], sys.argv[2], sys.argv[3:]
NBH = "\u2011"  # non-breaking hyphen
PREFIXES = ("@eq:", "@fig:", "@tbl:", "@sec:")
variants = [
    "[@sr830, p. 3-21]",
    "[@sr830, p. {3-21}]",
    "[@sr830, {p. 3-21}]",
    "[@sr830{p. 3-21}]",
    "[@sr830, p. 3\\-21]",
    f"[@sr830, p. 3{NBH}21]",
    "[@sr830{}, p. 3-21]",
    "[@sr830{}, p. 3-21; @zi_mfia]",
    "[@sr830, pp. 3-2 and 3-3]",
    "[@sr830, {pp. 3-2 and 3-3}]",
    "[@sr830{}, pp. 3-2 and 3-3]",
    "[@astrom_murray, §11.4, p. 11-18]",
    "[@astrom_murray, §11.4, pp. 11-16 to 11-18]",
    "[@ap_system_two, p. {9-14}]",
    "[@ap_system_two{}, p. 9-14]",
    "[@sr830, p. 3-21; @zi_mfia]",
]
if chapters:
    seen = []
    for c in chapters:
        text = open(f"{folder}/{c}", encoding="utf-8").read()
        for m in re.finditer(r"\[[^\[\]]*@[^\[\]]*\]", text):
            s = " ".join(m.group(0).split())
            if not any(p in s for p in PREFIXES) and s not in seen:
                seen.append(s)
    variants += seen
doc = "\n\n".join(f"V{i}: {v}" for i, v in enumerate(variants)) + "\n"
r = subprocess.run([pandoc, "--from", "markdown", "--to", "plain", "--wrap=none", "--citeproc",
                    "--bibliography", "references.bib"], input=doc, capture_output=True, text=True,
                   encoding="utf-8", cwd=folder)
print("exit", r.returncode, "stderr:", r.stderr.strip() or "none")
rendered = {}
for s in r.stdout.split("\n"):
    m = re.match(r"V(\d+): (.*)", s)
    if m:
        rendered[int(m.group(1))] = m.group(2)
for i, v in enumerate(variants):
    print(f"{v.replace(NBH, '<U+2011>')} -> {rendered.get(i, '(not rendered)').replace(NBH, '<U+2011>')}")
