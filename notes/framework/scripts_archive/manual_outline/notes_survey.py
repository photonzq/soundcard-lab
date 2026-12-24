"""The survey behind notes/manual/manual_outline.md: every note's size and mathematics, and the design log's sections
and subsections with the numbers of the equations each holds, so that the manual's source map can be drawn again.

Prints, for the repository at the given root:
  - each Markdown note under notes/ (not the scripts archive) and the user-facing documents elsewhere, with lines,
    words, numbered equations (\\tag), display blocks, inline formulas and embedded images;
  - framework_plan.md's sections, each with its lines, words, equations, tables and figures;
  - with --subsections S1,S2,...: those sections' subsections (### N.M) with the range and count of their equations;
  - the information bubbles and MathML formulas of each page under frontend/web.

Usage: python notes_survey.py <repository root> [--subsections 21,22,23]"""
import re
import sys
from pathlib import Path

root = Path(sys.argv[1])
subs = set()
if "--subsections" in sys.argv:
    subs = {int(x) for x in sys.argv[sys.argv.index("--subsections") + 1].split(",")}
sys.stdout.reconfigure(encoding="utf-8")


def stats(text):
    tags = len(re.findall(r"\\tag\{[^}]+\}", text))
    blocks = len(re.findall(r"^\$\$", text, re.M)) // 2
    inline = len(re.findall(r"(?<!\$)\$[^$\n]+\$(?!\$)", re.sub(r"\$\$.*?\$\$", "", text, flags=re.S)))
    return tags, blocks, inline, len(re.findall(r"!\[", text)), len(re.findall(r"\w+", text))


print("Notes and documents")
docs = sorted(p for p in (root / "notes").rglob("*.md") if "scripts_archive" not in p.parts)
docs += [root / d for d in ("README.md", "BUILDING.md", "frontend/README.md", "engine/README.md", "gateway/README.md",
                            "gateway/recorder/recording_guide.md") if (root / d).exists()]
for p in docs:
    text = p.read_text(encoding="utf-8")
    tags, blocks, inline, imgs, words = stats(text)
    print(f"  {p.relative_to(root).as_posix():60s} lines {len(text.splitlines()):6d} words {words:7d} "
          f"eq {tags:4d} display {blocks:4d} inline {inline:6d} images {imgs:4d}")

print("\nframework_plan.md by section")
plan = (root / "notes/framework/framework_plan.md").read_text(encoding="utf-8").splitlines()
starts = [(i, int(m.group(1)), m.group(2)) for i, l in enumerate(plan) if (m := re.match(r"^## (\d+)\. (.*)", l))]
for k, (i, n, title) in enumerate(starts):
    j = starts[k + 1][0] if k + 1 < len(starts) else len(plan)
    body = "\n".join(plan[i:j])
    tags, _, _, _, words = stats(body)
    tables = len(re.findall(r"^\*Table \d+\.", body, re.M))
    figures = len(re.findall(r"^\*Figure \d+\.", body, re.M))
    print(f"  {n:3d} lines {j - i:5d} words {words:6d} eq {tags:3d} tables {tables:2d} figures {figures:2d} "
          f"| {title[:100]}")
    if n in subs:
        cur, tags_in = ("", title), {}
        order = [cur]
        tags_in[cur] = []
        for line in plan[i + 1:j]:
            m = re.match(r"^### (\d+\.\d+) (.*)", line)
            if m:
                cur = (m.group(1), m.group(2))
                order.append(cur)
                tags_in[cur] = []
            tags_in[cur] += re.findall(r"\\tag\{([^}]+)\}", line)
        for s in order[1:]:
            t = tags_in[s]
            print(f"        {s[0]} {s[1][:90]}" + (f" [Eq. {t[0]} to {t[-1]}, {len(t)}]" if t else ""))

print("\nInformation bubbles of the pages")
for p in sorted((root / "frontend/web").glob("*.html")):
    text = p.read_text(encoding="utf-8")
    n = len(re.findall(r'class="info-pop', text))
    if n:
        print(f"  {p.name:24s} bubbles {n:3d} MathML {len(re.findall(r'<math ', text)):4d}")
