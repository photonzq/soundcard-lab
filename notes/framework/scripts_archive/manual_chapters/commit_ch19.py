"""The commit of the manual's Chapter 19 (the spectrum) with the manual folder's first files: the folder's README (its
conventions and the build), the bibliography, the source map's rows for Chapter 19, metadata.yaml (pandoc-crossref's
prefixes, as in the notes), the scripts of manual_chapters/ and their rows in the archive's index. Through a temporary
index (main's tree with these paths alone replaced); main moves only if no other commit came first.

Run from the repository's root:
    python notes/framework/scripts_archive/manual_chapters/commit_ch19.py
"""
import os
import subprocess
import tempfile

INDEX = "notes/framework/scripts_archive/README.md"
NEW = [
    "notes/manual/README.md",
    "notes/manual/references.bib",
    "notes/manual/ch19_spectrum.md",
    "notes/manual/source_map.md",
    "notes/manual/metadata.yaml",
    "notes/framework/scripts_archive/manual_chapters/manual_check.py",
    "notes/framework/scripts_archive/manual_chapters/ch19_show_lines.py",
    "notes/framework/scripts_archive/manual_chapters/ch19_fixes_round1.py",
    "notes/framework/scripts_archive/manual_chapters/ch19_bg_table_counts.py",
    "notes/framework/scripts_archive/manual_chapters/crossref_render_probe.py",
    "notes/framework/scripts_archive/manual_chapters/commit_ch19.py",
]

HEADING = "## The manual's chapters (`manual_chapters/`)"
SECTION = HEADING + """

The scripts behind the chapters of the user manual in `notes/manual/`: the checks and test builds, the edits made by
script, the numbers computed for the chapters, and their commits.

| Script | What it does | Output |
|---|---|---|
| `manual_chapters/manual_check.py` | Static checks and test builds of chapters: prose lines over 120 characters, \
display-math fences, cross-references against the chapters' labels, citations against `references.bib`, a build with \
`--citeproc` alone, and with pandoc-crossref the build that the manual's README gives, with the references left \
undefined and the prefixes they read with. Arguments: the manual's folder, pandoc, pandoc-crossref or `-`, an output \
folder and the chapter files. | Reusable |
| `manual_chapters/ch19_show_lines.py` | A quick look at three stretches of Chapter 19 with each line's length. \
| Historical |
| `manual_chapters/ch19_fixes_round1.py` | The first round of fixes to Chapter 19 after it was written (the \
background figure's caption, the two 7-term windows, the zoom span's flat band cited to the CS5381's data sheet, \
three rewrapped lines), as run. | Historical |
| `manual_chapters/ch19_bg_table_counts.py` | The background subtraction's scatter recomputed for Chapter 19's table \
from the page's frame counts (13, 119 and 705 frames for 1, 10 and 60 s; a linear average over 1 s and 10 s holding 10 \
and 116 segments), against the design log's Table 397. | Current |
| `manual_chapters/crossref_render_probe.py` | How a test build renders its references, headings and equation \
numbers; it showed pandoc-crossref's default prefixes before `metadata.yaml` set the notes' own. Argument: the built \
HTML. | Historical |
| `manual_chapters/commit_ch19.py` | The commit: Chapter 19, the manual folder's README, bibliography, source map and \
`metadata.yaml`, these scripts and these rows, through a temporary index. | Historical |
"""

MESSAGE = (
    "Manual: Chapter 19, the spectrum (the scaling to dBFS, the windows, averaging and the equivalent count, density "
    "and band power, the linear axis, the spectrogram and the 3D waterfall, the scope's trace and persistence, the "
    "zoom spectrum, the background subtracted), with the manual folder's README, bibliography, source map and "
    "pandoc-crossref settings, and the scripts behind them"
)


def edit_index(text):
    if HEADING in text:
        return text
    return text.rstrip("\n") + "\n\n" + SECTION


def git(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def content(path):
    raw = open(path, "rb").read()
    assert b"\0" not in raw, f"{path}: the working file reads with NUL bytes"
    return raw.replace(b"\r\n", b"\n")


def edit_working(path, edit):
    raw = open(path, "rb").read()
    assert b"\0" not in raw, f"{path}: the working file reads with NUL bytes"
    text = raw.decode("utf-8")
    crlf = "\r\n" in text
    new = edit(text.replace("\r\n", "\n"))
    open(path, "wb").write((new.replace("\n", "\r\n") if crlf else new).encode("utf-8"))


def main():
    head = git("rev-parse", "HEAD").decode().strip()
    assert git("symbolic-ref", "HEAD").decode().strip() == "refs/heads/main"
    meant = {path: content(path) for path in NEW}
    meant[INDEX] = edit_index(git("show", f"{head}:{INDEX}").decode("utf-8")).encode("utf-8")
    fd, index = tempfile.mkstemp(prefix="manual-index-")
    os.close(fd)
    os.remove(index)
    env = dict(os.environ, GIT_INDEX_FILE=index)
    try:
        git("read-tree", head, env=env)
        for path, data in meant.items():
            sha = git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()
            listed = git("ls-tree", head, "--", path).decode().split()
            mode = listed[0] if listed else "100644"
            git("update-index", "--add", "--cacheinfo", f"{mode},{sha},{path}", env=env)
        tree = git("write-tree", env=env).decode().strip()
    finally:
        if os.path.exists(index):
            os.remove(index)
    commit = git("commit-tree", tree, "-p", head, "-m", MESSAGE).decode().strip()
    git("update-ref", "refs/heads/main", commit, head)
    edit_working(INDEX, edit_index)  # the working index after the commit, other sessions' lines kept
    git("reset", "-q", "--", *meant)
    bad = [p for p in meant if git("cat-file", "blob", f"{commit}:{p}") != meant[p]]
    changed = git("diff", "--name-only", head, commit).decode().split()
    print(f"main {head[:8]} -> {commit[:8]}; {len(meant)} paths, {len(changed)} changed; committed unlike meant: "
          f"{bad or 'none'}; outside the list: {sorted(set(changed) - set(meant)) or 'none'}")
    for path in meant:
        print(f"{path}: the working file equals the committed version: {content(path) == meant[path]}")


if __name__ == "__main__":
    main()
