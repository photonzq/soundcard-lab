"""notes/manual/manual_outline.md after the user's first two rounds of answers: three more choices in Section 6 that
those answers raise (M10, the built PDF and HTML in the repository; M11, the first page to write; M12, the
screenshots' theme), each with how its options work and what follows; and a Section 8 recording the eight choices
made (M1c, M2a, M3b, M4a, M5a, M6c, M7a, M8b) with what each means for the manual, M9 to M12 still to be asked. Then
the commit through a temporary index (main's tree with these paths alone replaced); main moves only if no other commit
came first.

Run from the repository's root:
    python notes/framework/scripts_archive/manual_outline/notes_choices_round2.py               (the commit)
    python notes/framework/scripts_archive/manual_outline/notes_choices_round2.py --preview OUT.md
"""
import os
import re
import subprocess
import sys
import tempfile
import textwrap

OUTLINE = "notes/manual/manual_outline.md"
INDEX = "notes/framework/scripts_archive/README.md"
SELF = "notes/framework/scripts_archive/manual_outline/notes_choices_round2.py"
WIDTH = 120
B, P, H = "bullet", "paragraph", "heading"

MORE_CHOICES = [
    (P, "**M10. The built PDF and HTML in the repository.** pandoc builds the PDF and the HTML from the Markdown "
        "source (M1c), and the manual stays with the notes in the repository (M5a)."),
    (B, "*M10a, the source only.* The PDF and the HTML are built locally into a folder that git ignores, as the notes' "
        "PDFs are; the repository holds the Markdown, the figures' PNGs and the scripts that make them, and a reader "
        "without pandoc reads the Markdown, which GitHub renders with its math."),
    (B, "*M10b, the source and the PDF.* The PDF is committed beside the source at chosen points, such as a finished "
        "chapter, so that a reader opens the book without building it; each committed PDF adds its whole size to the "
        "repository's history, several megabytes for a book of some hundreds of pages with figures."),
    (B, "*M10c, the source, the PDF and the HTML.* As M10b, with the HTML as well, which a checkout then reads in a "
        "browser."),
    (P, "**M11. The first page.** With the order by page (M8b), the first pair written is one page's chapter of Part "
        "II with its chapters of Part III."),
    (B, "*M11a, the main page* (scope, spectrum and spectrogram; Chapters 5, 19 and 21). It is the page every user "
        "opens first, and its theory (the spectrum, the windows, the averaging, distortion and noise) underlies most "
        "of the other pages."),
    (B, "*M11b, the frequency response* (Chapters 9, 23 and 24). The largest page, with the most derivation: the "
        "stepped sine, the impulse methods and the curve fit, where the design log's text is most spread over "
        "revisions."),
    (B, "*M11c, the lock-in* (Chapters 8 and 22). The program's most distinctive instrument, with a compact theory."),
    (B, "*M11d, the generator* (Chapters 7 and 29). The stimulus of every measurement, and the most controls of any "
        "page."),
    (P, "**M12. The screenshots' theme.** The pages have a light and a dark theme (Section 165), chosen in the gear "
        "and kept by each browser; the screenshots of M6c are taken in one of them."),
    (B, "*M12a, light,* the pages' default, which also prints well in the PDF."),
    (B, "*M12b, dark,* as the pages look to a user who chose it."),
    (B, "*M12c, both:* each screenshot taken twice, the HTML showing the one that matches the reader's theme, which "
        "needs some HTML beyond pandoc's own, and the PDF the light one; twice the pictures to retake."),
]

ANSWERS = [
    (H, "## 8. The user's choices"),
    (P, "The user answered M1 to M8 as follows; M9 to M12 are asked next. Each line states the choice and what it "
        "means for the manual."),
    (B, "The manual is Markdown in the notes' own form, built by pandoc to a PDF and to HTML (M1c)."),
    (B, "It is one book of four parts (M2a)."),
    (B, "Its equations are numbered globally through the book, as in the design log (M3b). pandoc-crossref makes the "
        "numbers from labels, so an inserted equation renumbers the later ones at the next build; Appendix E maps each "
        "to the design log's number."),
    (B, "The information bubbles stay separate texts (M4a): a feature that changes a page updates its bubble and its "
        "section of the manual."),
    (B, "The manual stays with the notes in the repository and is not shipped with the packages (M5a); it may quote "
        "this computer's measurements and named hardware as the notes do."),
    (B, "Parts I and II have screenshots of the pages, retaken by a script in a headless Edge, and Part III has drawn "
        "figures (M6c)."),
    (B, "Windows, Linux and Android share one text, with a marked paragraph where they differ (M7a); the Android "
        "topics of Section 7 join Chapter 1 and the chapters they concern as such paragraphs, not a chapter of their "
        "own."),
    (B, "The manual is written page by page, each page's chapter of Part II with its chapters of Part III (M8b)."),
]

ROW_AFTER = "| `manual_outline/notes_choices.py` |"
ROW = ("| `manual_outline/notes_choices_round2.py` | The outline after the user's first two rounds of answers: choices "
       "M10 to M12 added to Section 6 (the built PDF and HTML in the repository, the first page, the screenshots' "
       "theme) and Section 8 with the answers M1c, M2a, M3b, M4a, M5a, M6c, M7a and M8b; and the commit through a "
       "temporary index. `--preview OUT.md` writes the outline alone. | Historical |\n")

MESSAGE = (
    "Manual outline: the user's answers to choices M1 to M8 in a new Section 8 (Markdown built by pandoc, one book, "
    "global numbering, the bubbles separate, the repository only, screenshots and drawn figures, one text with "
    "platform notes, page by page), and choices M10 to M12 that they raise (the built PDF and HTML, the first page, "
    "the screenshots' theme) added to Section 6 before asking"
)

UNSAFE_START = re.compile(r"^(\d+[.)] |[-+*] |#|>|\|)")


def wrap(text, first="", rest=""):
    for width in range(WIDTH, WIDTH - 10, -1):
        lines = textwrap.wrap(text, width=width, initial_indent=first, subsequent_indent=rest,
                              break_long_words=False, break_on_hyphens=False)
        if not any(UNSAFE_START.match(line[len(rest):]) for line in lines[1:]):
            return lines
    raise SystemExit("no safe wrapping found")


def render(blocks):
    out, last = [], None
    for kind, text in blocks:
        if out and not (kind == B and last == B):
            out.append("")
        if kind == H:
            out.append(text)
        elif kind == P:
            out.extend(wrap(text))
        else:
            out.extend(wrap(text, "- ", "  "))
        last = kind
    return "\n".join(out) + "\n"


def edit_outline(text):
    if "**M10. The built PDF and HTML" in text:
        return text
    head7 = "\n## 7. The design log's Sections 149 to 173"
    assert text.count(head7) == 1 and text.count("*M9c, at each release.*") == 1, "Sections 6 and 7 not as expected"
    cut = text.index(head7)
    text = text[:cut].rstrip("\n") + "\n\n" + render(MORE_CHOICES) + text[cut:]
    return text.rstrip("\n") + "\n\n" + render(ANSWERS)


def edit_index(text):
    if "`manual_outline/notes_choices_round2.py`" in text:
        return text
    assert text.count(ROW_AFTER) == 1, "the row of notes_choices.py is not as expected"
    start = text.index(ROW_AFTER)
    end = text.index("\n", start) + 1
    return text[:end] + ROW + text[end:]


SHARED = {OUTLINE: edit_outline, INDEX: edit_index}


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
    meant = {SELF: content(SELF)}
    for path, edit in SHARED.items():
        meant[path] = edit(git("show", f"{head}:{path}").decode("utf-8")).encode("utf-8")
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
    for path, edit in SHARED.items():  # the working files after the commit, other sessions' lines kept
        edit_working(path, edit)
    git("reset", "-q", "--", *meant)
    bad = [p for p in meant if git("cat-file", "blob", f"{commit}:{p}") != meant[p]]
    changed = git("diff", "--name-only", head, commit).decode().split()
    print(f"main {head[:8]} -> {commit[:8]}; {len(meant)} paths, {len(changed)} changed; committed unlike meant: "
          f"{bad or 'none'}; outside the list: {sorted(set(changed) - set(meant)) or 'none'}")
    for path in meant:
        print(f"{path}: the working file equals the committed version: {content(path) == meant[path]}")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--preview":
        new = edit_outline(git("show", f"HEAD:{OUTLINE}").decode("utf-8"))
        open(sys.argv[2], "w", encoding="utf-8", newline="\n").write(new)
        edit_index(git("show", f"HEAD:{INDEX}").decode("utf-8"))
        long = [(i + 1, len(line)) for i, line in enumerate(new.split("\n")) if len(line) > WIDTH]
        print("preview written; lines over", WIDTH, ":", long or "none")
    else:
        main()
