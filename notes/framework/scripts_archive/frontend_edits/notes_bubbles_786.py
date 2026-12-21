"""framework_plan.md, Section 78.6 (Table 314): the information bubbles that still scroll, found with bubble_inventory.py
and bubble_render.py; how bubble_tool.py rewrites one keeping its equations; the first rewrite, the FRA page's impulse
response note; and the open question of a note still too tall after its rewrite, as cases. The archive README's rows
for the four scripts, this one and the source folder. With --commit, commits fra.html as read (its only change the
bubble), the plan and the README as HEAD's with only these edits, the scripts and the source, through a temporary
index on top of main (each blob from bytes Python read; update-ref with the old HEAD as guard). Run from the
repository's root:

    python <this file>            (writes the working plan and README)
    python <this file> --commit   (then commits)"""
import os
import re
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

REPO = Path.cwd()
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
PAGE = "frontend/web/fra.html"
FE = "notes/framework/scripts_archive/frontend_edits"
FILES = [f"{FE}/bubble_inventory.py", f"{FE}/bubble_render.py", f"{FE}/bubble_tool.py", f"{FE}/notes_bubbles_786.py",
         f"{FE}/bubbles/fra.html__fra-ir-help.txt"]

# bubble_render.py's run at 66214a24, its panels shown: the 34 that scroll in their 400 px, by how far
SCROLL = [("fra.html", "fra-ir-help", 1142), ("index.html", "cross-help", 937), ("fra.html", "fra-snr-help", 827),
          ("index.html", "m-spec-help", 644), ("meters.html", "mt-help", 559), ("generator.html", "d-kind-help", 431),
          ("index.html", "avg-help", 390), ("index.html", "m-wave-help", 306), ("meters.html", "mt-harm-help", 292),
          ("files.html", "rec-about", 254), ("fra.html", "fra-mag-help", 246),
          ("impedance.html", "imp-coherence-help", 234), ("fra.html", "fra-history-help", 225),
          ("impedance.html", "imp-ts-help", 220), ("lockin.html", "li-demod-help", 172),
          ("fra.html", "fra-dist-help", 168), ("index.html", "m-jtest-help", 142),
          ("index.html", "spec-scale-help", 119), ("generator.html", "gf-kinds", 110), ("fra.html", "fra-sti-help", 94),
          ("waterfall.html", "wf-plot-about", 78), ("zoomspectrum.html", "zs-zoom-about", 78),
          ("fra.html", "fra-room-help", 74), ("fra.html", "fra-polar-help", 56), ("sweeps.html", "sw-p-imd-help", 48),
          ("sweeps.html", "sw-help", 46), ("impedance.html", "imp-fixture-help", 45),
          ("fra.html", "fra-align-help", 39), ("index.html", "persist-help", 30), ("generator.html", "pv-trig-help", 30),
          ("generator.html", "gf-about", 30), ("filters.html", "f-co-about", 30), ("meters.html", "mt-hist-help", 25),
          ("impedance.html", "imp-cal-help", 17)]


def rewrap(par, width=120, first="", rest=""):
    t = " ".join(par.split())
    t = re.sub(r"\$[^$]+\$", lambda m: m.group(0).replace(" ", "\x00"), t)
    t = re.sub(r"`[^`]+`", lambda m: m.group(0).replace(" ", "\x01"), t)
    lines = textwrap.wrap(t, width, initial_indent=first, subsequent_indent=rest, break_long_words=False,
                          break_on_hyphens=False)
    return "\n".join(l.replace("\x00", " ").replace("\x01", " ") for l in lines)


NEXT = "## 79. A web server in front of the gateway adds encryption and a password, and costs the handling of slow links\n"
TABLE = ["*Table 314. The information bubbles that scroll in their 400 px, by how far, at 66214a24: the page, the "
         "bubble's id and the height of the text beyond the bubble's (`scripts_archive/frontend_edits/"
         "bubble_render.py`, 1400 by 900 px, one device pixel per CSS pixel).*", "",
         "| Page | Bubble | Scrolls by (px) |", "|---|---|---|"] + \
        [f"| {p} | `{i}` | {n} |" for p, i, n in SCROLL]
SECTION = "\n".join([
    "### 78.6 The other long information bubbles, one by one",
    "",
    rewrap("""After the PLL note (Section 78.5) the user asked to look at the other bubbles in the same way, one by one.
`scripts_archive/frontend_edits/bubble_inventory.py` lists the 163 bubbles written into the 13 pages, of which 117 hold
600 characters or more. `bubble_render.py` opens each of the 261 bubbles, with those the scripts build, in a headless
Edge without a gateway, the panel shown where the page hides it until a measurement, and measures it: 34 scroll in
their 400 px (Table 314)."""),
    "",
] + TABLE + [
    "",
    rewrap("""**How a bubble is rewritten.** `bubble_tool.py extract` gives a bubble's text with each equation as a
numbered placeholder and a plain-text look at each; the rewrite is a source file, `bubbles/<page>__<id>.txt`, of text
lines, heads and items in the form of Sections 78.4 and 78.5, which `bubble_tool.py apply` turns into the bubble with
the equations' MathML taken unchanged from the commit the source names. It names every equation the source leaves
out, so that none is dropped unseen."""),
    "",
    rewrap("""**The first: the FRA page's impulse response note** (`fra-ir-help`). It was one paragraph of 6094
characters with 67 equations, the longest of all. It now has an opening line with the deconvolution and six heads:
the block that is divided, the plot, H1 to H5, keeping the Impulse gate clear of them, why their place ahead of H1
breaks no causality, and how the harmonic levels are read. The facts are the same, each given once: the equation of
$t_k = t_1 - L\\ln k$, which stood twice, now stands once, so that 66 of the 67 equations are kept. Its text is 1617 px
tall, so it still scrolls in its 400 px, now under heads."""),
    "",
    rewrap("""**Open: what a note still too tall should do.** Some notes hold more than 400 px even when written
tersely, and the 400 px cap was set so that a bubble leaves the plot it explains in view (Section 78.4). The choice is
the user's:"""),
    "",
    rewrap("""Keep the cap: a long note scrolls inside its bubble, its heads showing where each part begins; the plot
stays in view.""", first="1. ", rest="   "),
    rewrap("""Long notes take the bubble class `info-wide`, 640 px tall, as the Settings dialog's do: the impulse
note still scrolls (1617 px), and a note between 400 and 640 px no longer does, but the bubble covers more of the
plot.""", first="2. ", rest="   "),
    rewrap("""Long notes are wider, for example 640 px: lines hold about 40 % more text, so the impulse note's text
would shrink to about 1617 / 1.4 = 1150 px, its display equations keeping their height, roughly 1200 px in all, still
scrolling, and the bubble covers more of the page beside it.""", first="3. ", rest="   "),
    rewrap("""A long note is split: the bubble keeps what the plot shows and how to read it, and the derivations
(for the impulse, why the harmonics' place breaks no causality, and how their levels are read) go behind a second
information icon, on the same heading or on the plot whose numbers they explain (the Distortion plot).""", first="4. ",
           rest="   "),
    "",
    rewrap("""Checks: `fra_page_check.js`, `info_icons_check.js` and `header_check.js` pass; `bubble_render.py --full`
renders the whole note with the cap lifted, looked at by eye."""),
    "",
    "",
])
ROW_AFTER = "| `frontend_edits/notes_pll_bubble.py` |"
ROWS = [
    "| `frontend_edits/bubble_inventory.py` | `../framework_plan.md`, Section 78.6: the information bubbles written into "
    "the pages, each with its length, equations and heads, longest first, as a Markdown table. Run from the "
    "repository's root. | Current |",
    "| `frontend_edits/bubble_render.py` | `../framework_plan.md`, Section 78.6, Table 314: every bubble of the pages "
    "opened in a headless Edge without a gateway, its hidden panel shown, its size and how far it scrolls; `--shots` "
    "pictures, `--full` the whole text with the height cap lifted. Run from `frontend/checks`. | Current |",
    "| `frontend_edits/bubble_tool.py` | `../framework_plan.md`, Section 78.6: `extract` a bubble's text with its "
    "equations numbered, `apply` a rewrite from a source file in `bubbles/`, the equations' MathML taken from the "
    "commit the source names. Run from the repository's root. | Current |",
    "| `frontend_edits/bubbles/` | The rewrites' sources, one file a bubble, `<page>__<id>.txt` (`bubble_tool.py`). | "
    "Current |",
    "| `frontend_edits/notes_bubbles_786.py` | `../framework_plan.md`, Section 78.6 and Table 314, and these rows; with "
    "`--commit` it commits them, `fra.html`, the scripts and the first source. Run from the repository's root. | "
    "Historical |",
]


def plan_text(text):
    if text.count(NEXT) != 1 or "### 78.6 " in text or "*Table 314." in text:
        sys.exit("plan: the anchor not found once, or Section 78.6 or Table 314 exists")
    i = text.index(NEXT)
    return text[:i] + SECTION + text[i:]


def readme_text(text):
    lines = text.split("\n")
    at = [k for k, ln in enumerate(lines) if ln.startswith(ROW_AFTER)]
    if len(at) != 1 or any(r in lines for r in ROWS):
        sys.exit("README: the anchor row not found once, or the rows are in already")
    lines[at[0] + 1:at[0] + 1] = ROWS
    return "\n".join(lines)


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], cwd=REPO, env=env, input=inp, capture_output=True)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def write():
    for path, fn in ((PLAN, plan_text), (README, readme_text)):
        p = REPO / path
        p.write_text(fn(p.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
        print("written", path)


def commit():
    if git("symbolic-ref", "HEAD").decode().strip() != "refs/heads/main":
        sys.exit("not on main")
    head = git("rev-parse", "HEAD").decode().strip()
    numstat = git("diff", "--numstat", head, "--", PAGE).decode().split()
    if numstat[:2] != ["1", "1"]:
        sys.exit(f"{PAGE}: more changed than the bubble's line: {numstat}")
    blobs = {PAGE: (REPO / PAGE).read_bytes()}
    for path, fn, mark in ((PLAN, plan_text, "### 78.6 "), (README, readme_text, ROWS[0])):
        work = (REPO / path).read_bytes().decode("utf-8").replace("\r\n", "\n")
        if mark not in work:
            sys.exit(f"{path}: the working file lacks the edit")
        blobs[path] = fn(git("show", f"{head}:{path}").decode("utf-8")).encode("utf-8")
    for f in FILES:
        blobs[f] = (REPO / f).read_bytes()
    msg = ("FRA page: the impulse response note rewritten under heads; the long information bubbles listed (plan "
           "Section 78.6, Table 314)\n\nThe user asked to look at the other bubbles one by one after the PLL note. "
           "bubble_inventory.py lists the 163 bubbles of the pages, bubble_render.py opens all 261 in a headless Edge "
           "without a gateway: 34 scroll in their 400 px (Table 314). bubble_tool.py rewrites one from a source file, "
           "its equations' MathML kept as committed. First, fra-ir-help: one paragraph of 6094 characters now an "
           "opening line and six heads, the same facts each once (66 of 67 equations, t_k given once); 1617 px tall, "
           "it still scrolls. Open, as cases for the user: what a note still too tall should do. fra_page_check, "
           "info_icons_check and header_check pass.\n")
    fd, idx = tempfile.mkstemp(prefix="scm-index-")
    os.close(fd)
    os.remove(idx)
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    git("read-tree", head, env=env)
    for f, data in blobs.items():
        if b"\0" in data:
            sys.exit(f"{f}: NUL bytes, a stale read")
        sha = git("hash-object", "-w", "--stdin", f"--path={f}", inp=data).decode().strip()
        git("update-index", "--add", "--cacheinfo", f"100644,{sha},{f}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    c = git("commit-tree", tree, "-p", head, "-F", "-", inp=msg.encode()).decode().strip()
    git("update-ref", "-m", "commit: bubbles 78.6", "refs/heads/main", c, head)
    os.remove(idx)
    print(head[:8], "->", c[:8])
    print(git("diff", "--stat", head, c).decode())


if __name__ == "__main__":
    commit() if "--commit" in sys.argv[1:] else write()
