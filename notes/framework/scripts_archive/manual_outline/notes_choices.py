"""notes/manual/manual_outline.md before the user's choices: the counts of its first paragraph and of Section 5 brought
up to the design log as it is (173 sections, Eq. 571, Table 399, Figure 498; 180 information bubbles in the pages'
HTML, about 1600 MathML formulas); Section 6's seven choices written out with how each option works and what follows
from it, and two more that the later sections raise (the figures, and the platforms with Android); and a Section 7
naming the chapter each topic of the design log's Sections 149 to 173 joins. Then the commit through a temporary index
(main's tree with these paths alone replaced); main moves only if no other commit came first.

Run from the repository's root:
    python notes/framework/scripts_archive/manual_outline/notes_choices.py               (the commit)
    python notes/framework/scripts_archive/manual_outline/notes_choices.py --preview OUT.md
"""
import os
import re
import subprocess
import sys
import tempfile
import textwrap

OUTLINE = "notes/manual/manual_outline.md"
INDEX = "notes/framework/scripts_archive/README.md"
SELF = "notes/framework/scripts_archive/manual_outline/notes_choices.py"
WIDTH = 120

FIRST = [
    ("148 sections, numbered up to Eq. 530, Table 350, Figure 434",
     "173 sections, numbered up to Eq. 571, Table 399, Figure 498"),
    ("(172 in the pages' HTML, 15 more built by their scripts, about 1500 MathML formulas)",
     "(180 in the pages' HTML, more built by their scripts, about 1600 MathML formulas)"),
    ("nothing here is written yet, and the choices in Section 6 are the user's.",
     "nothing here is written yet, and the choices in Section 6 are the user's. Section 7 names the chapters that the "
     "topics of the design log's later sections join."),
]
SIZE = [
    ("The design log's sections that Part III draws on hold 427 of its numbered equations;",
     "The design log's sections that Part III draws on hold 427 of its numbered equations up to Section 148, and "
     "Sections 149 to 173 add Eq. 531 to 571, some of them to Part III (Section 7);"),
]

B, P, H = "bullet", "paragraph", "heading"

NEW_TAIL = [
    (H, "## 6. Choices for the user"),
    (P, "These are the user's to make. Each is stated with how each option works and what follows from it; the labels "
        "M1 to M9 are for the answers. Where one option is suggested, the reason is given, and the choice stays the "
        "user's."),
    (P, "**M1. The form, and where the source lives.** The manual is written once; the options differ in the format of "
        "that source and in the tools that turn it into what a reader opens."),
    (B, "*M1a, Markdown files in the repository,* one per chapter, with the notes' `$…$` and `$$` math. They read on "
        "GitHub, which renders that math, and in an editor's preview, with no build step. The equations are numbered "
        "by hand with `\\tag{}` as in the notes, cross-references are links, and there is no single printable book."),
    (B, "*M1b, LaTeX built to a PDF.* The best typesetting of some 470 equations, with numbering, cross-references and "
        "the bibliography made by LaTeX itself, in one printable book. It brings a second toolchain, a TeX "
        "distribution whose build has to keep working; GitHub shows the source, not the book; and every passage "
        "compiled from the Markdown notes has to be converted."),
    (B, "*M1c, Markdown as the source, converted by pandoc to a PDF (through LaTeX) and to HTML.* One source in the "
        "notes' own form and both outputs: numbering and cross-references by a pandoc filter (pandoc-crossref), "
        "citations by pandoc's citeproc, and the HTML's math as MathML, which the pages' information bubbles already "
        "use and which the browsers the program supports render without a script. The cost is a converter and its "
        "quirks (tables holding HTML, `\\tag{}` replaced by the filter's labels) and, for the PDF, a TeX distribution "
        "as in M1b."),
    (P, "M1c is suggested if the manual is also to be read from the program (M4b, M4c or M5b), since it gives the HTML "
        "that the gateway can serve and the PDF from one source; M1a otherwise, since it needs nothing the notes do "
        "not already use."),
    (P, "**M2. One book or two.**"),
    (B, "*M2a, one manual of four parts.* Every reading in Part II links to its derivation in Part III within the same "
        "book. The book is long: Part III alone carries some 450 to 480 displayed equations (Section 5)."),
    (B, "*M2b, a user's guide (Parts I, II and IV) and a separate theory volume (Part III).* A user who measures reads "
        "the guide alone, and the theory volume can be cited by itself; the links between them cross volumes, and two "
        "titles carry versions to keep in step."),
    (P, "**M3. The equations' numbering.**"),
    (B, "*M3a, within each chapter,* so that (19.3) is the third equation of Chapter 19. A change in one chapter "
        "renumbers only that chapter, and a number says where its equation stands."),
    (B, "*M3b, global,* one sequence through the book as in the design log. Inserting an equation renumbers every "
        "later one; the design log avoids that by adding new equations only at its end, which a manual ordered by "
        "topic cannot do."),
    (P, "Either way Appendix E maps each equation to the design log's number. With M1b or M1c the numbers are made "
        "from labels by the tools, so the choice can be changed later at no cost; with M1a they are typed. M3a is "
        "suggested, since a manual grows inside its chapters."),
    (P, "**M4. The information bubbles and the manual.** The pages hold 180 information bubbles in their HTML and more "
        "built by their scripts, with about 1600 MathML formulas."),
    (B, "*M4a, separate texts.* The bubbles stay as they are and the manual is written beside them: two places to "
        "update for each feature, which can drift apart."),
    (B, "*M4b, separate texts, each bubble linking to its manual section.* A bubble keeps its short text and gains a "
        "link to the section that says more. The manual then has to be reachable from the pages: an HTML manual served "
        "by the gateway with the pages, as it has served the licences' texts since Section 166, so that the link works "
        "without a network and on the phone. The manual's anchors become part of the pages' interface."),
    (B, "*M4c, one source for both.* Each bubble's text is the short form of its manual section, kept in the manual's "
        "source and copied into the pages by the build: one meaning at two lengths, at the cost of a build step for "
        "the pages and of moving every bubble's text into the manual's source."),
    (P, "M4b is suggested: it keeps the bubbles short and puts the full derivation one click away, without making the "
        "pages' build depend on the manual."),
    (P, "**M5. Who receives the manual.**"),
    (B, "*M5a, with the notes in the repository only.* Its readers are those who read the repository, and the text may "
        "quote this computer's measurements and named hardware as the notes do."),
    (B, "*M5b, shipped with the program,* in the release packages (Windows, Linux and the Android APK) and, with M4b "
        "or M4c, served by the gateway. Every user has the manual of the version they run; the packages grow by the "
        "manual's size, most of it its figures; and the text needs the sweep that published files get, with "
        "measurements of this computer or of named hardware quoted as examples only."),
    (P, "**M6. The figures.**"),
    (B, "*M6a, screenshots of the pages,* taken with the pages' own picture of a plot panel (Section 170), which "
        "writes a bar with the page, the time and the settings. They show what the user sees, but go stale when a page "
        "changes and depend on the window's width and the theme (Section 165)."),
    (B, "*M6b, drawn figures only,* made by scripts as the notes' figures are: block diagrams, flow charts and "
        "computed curves. They are stable and reproducible, but do not show the pages."),
    (B, "*M6c, both:* screenshots in Parts I and II, where a reader looks for a control, and drawn figures in Part "
        "III, where the mathematics is. The screenshots are retaken by a script in a headless Edge, as the pages' "
        "render checks already do, so that one pass renews them all after the pages change."),
    (P, "M6c is suggested, since a user finds a control faster in a picture of the page, and the derivations need "
        "figures that do not age with the pages."),
    (P, "**M7. The platforms.** The program runs on Windows, Linux and, since Section 159, Android, where an app "
        "starts the engine and the gateway and the pages open in a browser on the phone or across the network."),
    (B, "*M7a, one text with platform notes* where the platforms differ (installing, drivers, sample rates, limits), "
        "each topic in one chapter with a marked paragraph for each platform."),
    (B, "*M7b, Windows and Linux in the main text, and the Android app in a chapter of its own* in Part I: the app's "
        "screens and services, the phone's audio path (AAudio, the input's effects, the rates a device reports) and "
        "its limits, which have no counterpart on the computers."),
    (B, "*M7c, a chapter for each platform in Part I,* with the pages' chapters written without reference to the "
        "platform."),
    (P, "M7b is suggested: the pages are the same on every platform, and the Android port, which changes most at "
        "present, keeps its changes in one chapter."),
    (P, "**M8. The order of writing.**"),
    (B, "*M8a, by part, Part III first.* The derivations exist in the design log, and the usage chapters point to "
        "them; the manual helps a user only once Part II follows."),
    (B, "*M8b, by page.* Each page's Part II chapter is written with its Part III chapter, the most used pages first, "
        "so that the manual is useful early; a shared theory chapter is written when the first page needs it."),
    (B, "*M8c, Parts I and II first, Part III after.* A complete user's guide comes early, and its pointers lead to "
        "theory chapters still to be written."),
    (P, "**M9. Keeping the manual current.**"),
    (B, "*M9a, in the same change as the feature,* as the notes are kept now. The manual never lags, and every session "
        "that lands a feature also edits it."),
    (B, "*M9b, a periodic pass from the source map* (Appendix E). Features land without touching the manual, and a "
        "pass brings the sections the map shows as affected up to date; the manual lags between passes."),
    (B, "*M9c, at each release.* The manual is brought up to date for each package released, so that each package "
        "carries the manual of its version (with M5b)."),
    (H, "## 7. The design log's Sections 149 to 173 and the chapters they join"),
    (P, "The table of contents of Section 3 was drawn up when the design log ended at Section 148. The later sections "
        "add the topics below; each joins the chapter named, as the program has it when that chapter is written, with "
        "its row in Appendix E."),
    (B, "Chapter 1, installing and starting: the browsers, Safari 17 or later (P171); several copies started together, "
        "each engine holding its instance's lock (P161); the Android app and its package (P159), or a chapter of its "
        "own (M7)."),
    (B, "Chapter 3, the audio interface: a Bluetooth device under Windows, with its delay, its clock and its codec "
        "(P163)."),
    (B, "Chapter 4, ideas every page shares: low-power drawing with sharp margins (P151, P153); the dark theme chosen "
        "in the gear (P165); the picture of any plot panel, with the settings and the time in its PNG (P170); the "
        "licences shown from the Settings dialog (P166)."),
    (B, "Chapter 5, the main page: the scope's trace between the samples, band-limited (P155); a background subtracted "
        "from the spectrum and the spectrogram (P172)."),
    (B, "Section 6.2, the 3D waterfall: drawn by WebGL2, in perspective (P150, P156, P157)."),
    (B, "Chapter 7, the generator: a knob's step keeps the tone's phase running (P154)."),
    (B, "Chapter 9, the frequency response: the import of FRD and CSV responses (P169); the automatic level's target "
        "in the page's units (P173); the impulse's excitation beyond Start and Stop and the gate's shading "
        "(`fra_impulse_review.md`, finding 1)."),
    (B, "Chapter 11, impedance: a ZMA file in place of the device's sweep (P169)."),
    (B, "Chapter 12, meters: the true peak by oversampling, after ITU-R BS.1770 (P155)."),
    (B, "Chapter 13, correlation: one noise on two inputs, its negative lags, and the mean removal (P149)."),
    (B, "Chapters 16 and 17, files and recording: the normalized copy of a recording for listening (P164)."),
    (B, "Part III: in Section 18.2 the Bluetooth link's delay (P163, Eq. 561 to 563); in Chapter 19 the background's "
        "mean and median and the median's correction (P172, Eq. 568 and 569), the scope's band-limited reconstruction "
        "(P155, Eq. 545 to 553) and the spectrogram's levels in codes of 0.01 dB (P162, Eq. 558 to 560); in Section "
        "20.3 the correlation's audit (P149, Eq. 531 to 535); in Section 23.8 the automatic level in the page's units "
        "(P173, Eq. 570 and 571); in Chapter 27 the true peak (P155); in Section 29.1 the phase-continuous knob step "
        "(P154, Eq. 539 to 544); in Chapter 31 the pass-through's margin under ASIO (P160, Eq. 556 and 557); and in "
        "Appendix D the citations of the DSP code checked against their sources (P167)."),
]

ROW_AFTER = "| `manual_outline/commit_manual_outline.py` |"
ROW = ("| `manual_outline/notes_choices.py` | The outline before the user's choices: its counts brought up to the "
       "design log (173 sections, Eq. 571, Table 399, Figure 498; 180 bubbles, about 1600 MathML formulas), Section "
       "6's choices M1 to M9 with how each option works and what follows (the figures and the platforms added), "
       "Section 7 with the chapters that the topics of Sections 149 to 173 join, and the commit through a temporary "
       "index. `--preview OUT.md` writes the outline alone. | Historical |\n")

MESSAGE = (
    "Manual outline: the choices for the user written out before asking, as M1 to M9 with how each option works and "
    "what follows (the form, one book or two, the numbering, the information bubbles, who receives it, the figures, "
    "the platforms with Android, the order of writing, keeping it current); the counts brought up to the design log; "
    "and a Section 7 with the chapters that the topics of its Sections 149 to 173 join"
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


def paragraph_edit(text, start, pairs):
    lines = text.split("\n")
    first = [i for i, line in enumerate(lines) if line.startswith(start)]
    assert len(first) == 1, f"paragraph {start!r}: found {len(first)} times"
    a = b = first[0]
    while b + 1 < len(lines) and lines[b + 1].strip():
        b += 1
    joined = " ".join(line.strip() for line in lines[a:b + 1])
    for old, new in pairs:
        if new in joined:
            continue
        assert joined.count(old) == 1, f"{old[:50]!r} found {joined.count(old)} times"
        joined = joined.replace(old, new)
    lines[a:b + 1] = wrap(joined)
    return "\n".join(lines)


def edit_outline(text):
    text = paragraph_edit(text, "The program's knowledge is written down", FIRST)
    text = paragraph_edit(text, "The design log's sections that Part III draws on", SIZE)
    head = "## 6. Choices for the user"
    assert text.count(head) == 1, "Section 6 is not as expected"
    if "## 7. The design log's Sections 149 to 173" in text:
        return text
    return text[:text.index(head)] + render(NEW_TAIL)


def edit_index(text):
    if "`manual_outline/notes_choices.py`" in text:
        return text
    assert text.count(ROW_AFTER) == 1, "the row of commit_manual_outline.py is not as expected"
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
