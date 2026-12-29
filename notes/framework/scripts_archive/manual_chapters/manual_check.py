"""Static checks and test builds of the manual's chapters, printing what each check finds.

Usage, from anywhere:
    python manual_check.py <manual folder> <pandoc> <pandoc-crossref or -> <output folder> <chapter.md> [...]

1. Prose lines over 120 characters (table rows, which start with "|", are exempt).
2. Display-math fences: the lines that are "$$" alone, and the closing lines that carry a label; and the figures'
   image files, which must exist relative to the manual's folder.
3. Cross-references: every [@eq:...], [@fig:...], [@tbl:...] and [@sec:...] against the labels {#...} of the chapters
   given; a label that a chapter still to be written defines shows as not defined here.
4. Citations: every other [@key] against references.bib, and the entries that no chapter cites.
5. A build to HTML with --citeproc alone, whose warnings are printed apart from those for the cross-reference labels.
6. With pandoc-crossref given: the build that the manual's README gives (metadata.yaml, the filter, citeproc, MathML,
   numbered sections), its warnings, the references left undefined, and how many references read with the prefixes
   of metadata.yaml ("Eq.", "Figure", "Table", "Section") and with the filter's own defaults ("eq.", "fig.", "tbl.",
   "sec."), which should be none.
"""
import html
import pathlib
import re
import subprocess
import sys

PREFIXES = ("eq:", "fig:", "tbl:", "sec:")
NBSP = "\u00a0"


def run(cmd, folder, env_path=None):
    env = None
    if env_path:
        import os
        env = dict(os.environ, PATH=env_path + os.pathsep + os.environ.get("PATH", ""))
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", cwd=folder, env=env)


def main():
    folder, pandoc, crossref = pathlib.Path(sys.argv[1]), sys.argv[2], sys.argv[3]
    out = pathlib.Path(sys.argv[4])
    chapters = [folder / c for c in sys.argv[5:]]
    labels, refs, cites = set(), [], []
    for c in chapters:
        text = c.read_text(encoding="utf-8")
        lines = text.split("\n")
        long = [(i + 1, len(s)) for i, s in enumerate(lines) if len(s) > 120 and not s.startswith("|")]
        print(f"{c.name}: {len(lines)} lines; prose lines over 120 characters: {long or 'none'}")
        bare = sum(1 for s in lines if s.strip() == "$$")
        closes = sum(1 for s in lines if s.startswith("$$") and s.strip() != "$$")
        print(f"  display math: {closes} labelled blocks; {bare - closes} lines of '$$' beyond their openings, "
              f"two for each unlabelled block")
        images = re.findall(r"\]\(([^()\s]+\.(?:png|jpg|svg))\)\{#fig:", text)
        absent = [p for p in images if not (folder / p).is_file()]
        print(f"  figures: {len(images)} images, missing files: {absent or 'none'}")
        labels |= set(re.findall(r"\{#((?:eq|fig|tbl|sec):[A-Za-z0-9_-]+)", text))
        for m in re.finditer(r"\[([^\[\]]*@[^\[\]]*)\]", text):
            for key in re.findall(r"@([A-Za-z0-9_:.-]+[A-Za-z0-9_])", m.group(1)):
                (refs if key.startswith(PREFIXES) else cites).append((c.name, key))
    used = {k for _, k in refs}
    print(f"cross-references: {len(refs)} uses of {len(used)} labels; labels defined: {len(labels)}; "
          f"not defined in these chapters: {sorted(used - labels) or 'none'}")
    bib = (folder / "references.bib").read_text(encoding="utf-8")
    keys = set(re.findall(r"^@\w+\{([^,]+),", bib, flags=re.M))
    cited = {k for _, k in cites}
    print(f"citations: {len(cites)} uses of {len(cited)} keys; bib entries: {len(keys)}; "
          f"not in the bibliography: {sorted(cited - keys) or 'none'}; never cited: {sorted(keys - cited) or 'none'}")
    out.mkdir(parents=True, exist_ok=True)
    names = [c.name for c in chapters]
    r = run([pandoc, *names, "--citeproc", "--bibliography", "references.bib", "--math-method=mathml",
             "--standalone", "--metadata", "title=check", "--output", str(out / "check_citeproc.html")], folder)
    warn = [s for s in r.stderr.splitlines() if s.strip()]
    xref = [s for s in warn if re.search(r"citation (eq|fig|tbl|sec):", s)]
    print(f"citeproc build: exit {r.returncode}; warnings {len(warn)}, of them {len(xref)} for cross-reference "
          f"labels; the others: {[s for s in warn if s not in xref] or 'none'}")
    if crossref == "-":
        return
    target = out / "check_crossref.html"
    r = run([pandoc, *names, "--from", "markdown", "--metadata-file=metadata.yaml", "--filter", "pandoc-crossref",
             "--citeproc", "--bibliography", "references.bib", "--math-method=mathml", "--number-sections",
             "--standalone", "--metadata", "title=check", "--output", str(target)], folder,
            env_path=str(pathlib.Path(crossref).parent))
    warn = [s for s in r.stderr.splitlines() if s.strip()]
    print(f"crossref build: exit {r.returncode}; messages: {warn or 'none'}")
    body = target.read_text(encoding="utf-8")
    body = re.sub(r"<math.*?</math>", "[math]", body[body.find("<body"):], flags=re.S)
    text = html.unescape(re.sub(r"<[^>]+>", "", body))
    ours = {p: text.count(p + NBSP) for p in ("Eq.", "Eqs.", "Figure", "Table", "Section", "Sections")}
    theirs = {p: text.count(p + NBSP) for p in ("eq.", "eqns.", "fig.", "tbl.", "sec.")}
    print(f"references with the manual's prefixes: {ours}; with the filter's defaults: {theirs}; "
          f"undefined references shown as '¿label?': {text.count(chr(191))}")


if __name__ == "__main__":
    main()
