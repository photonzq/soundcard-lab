"""framework_plan.md, Section 78.5: the Lock-in page's PLL note rewritten in the form of Section 78.4, its two new facts
with their derivations, and the checks; the archive README's rows for lockin_pll_bubble.py,
render_lockin_pll_bubble.py and this script. With --commit, commits lockin.html as read (its only change the
bubble), the plan and the README as HEAD's with only these edits, and the three scripts, through a temporary index on
top of main (each blob from bytes Python read; update-ref with the old HEAD as guard). Run from the repository's root:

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
PAGE = "frontend/web/lockin.html"
FE = "notes/framework/scripts_archive/frontend_edits"
SCRIPTS = [f"{FE}/lockin_pll_bubble.py", f"{FE}/render_lockin_pll_bubble.py", f"{FE}/notes_pll_bubble.py"]


def rewrap(par, width=120, first="", rest=""):
    t = " ".join(par.split())
    t = re.sub(r"\$[^$]+\$", lambda m: m.group(0).replace(" ", "\x00"), t)
    t = re.sub(r"`[^`]+`", lambda m: m.group(0).replace(" ", "\x01"), t)
    lines = textwrap.wrap(t, width, initial_indent=first, subsequent_indent=rest, break_long_words=False,
                          break_on_hyphens=False)
    return "\n".join(l.replace("\x00", " ").replace("\x01", " ") for l in lines)


NEXT = "## 79. A web server in front of the gateway adds encryption and a password, and costs the handling of slow links\n"
SECTION = "\n".join([
    "### 78.5 The Lock-in page's PLL note rewritten the same way",
    "",
    rewrap("""The user found the Lock-in page's PLL note hard to read as well: "the pop up page for PLL shall be
rewritten, current format is hard to read". It was one paragraph of about 5300 characters, its equations inline, that
ran the loop, its start, the PLL line's three values and the lock test together. It is rewritten in the form of Section
78.4, with the same facts checked against `engine/src/pll.cpp` and the PLL line in `lockin.js`, the spans `.info-head`,
`.info-text` and `.info-item` written into `lockin.html` itself
(`scripts_archive/frontend_edits/lockin_pll_bubble.py`):"""),
    "",
    rewrap("""A sentence on what the PLL does, then three heads: The loop (the phase error and its detector, the loop
filter and the Loop bandwidth, the Start frequency and the search when it is 0), The PLL line (its frequency, phase
error and amplitude, each averaged over $1/B_L$, and how the amplitude is shown in dBFS) and Locked (the two conditions
held for $2/B_L$, a failing frame clearing the lock).""", first="- ", rest="  "),
    rewrap("""Two facts are new to the note. The averaged squared phase error starts at 1 rad² when the loop starts
tracking (`pll.cpp`, `start_tracking`) and decays at best as $e^{-B_L t}$, its time constant $1/B_L$; its root falls
below a Lock limit $L$ at $t_1 = 2\\ln(1/L)/B_L$, and the lock needs $2/B_L$ more. With the page's defaults, $L = 0.05$
rad and $B_L = 10$ Hz, $t_\\mathrm{lock} \\ge (2\\ln 20 + 2)/(10\\ \\mathrm{Hz}) = (5.99 + 2)/(10\\ \\mathrm{Hz}) = 0.80$ s.
And the PLL line shows the amplitude $A$ in dBFS for a sine, $20\\log_{10}(\\sqrt{2}A)$, so the default Minimum amplitude
reads $20\\log_{10}(\\sqrt{2} \\times 10^{-4}) = -77.0$ dBFS there.""", first="- ", rest="  "),
    rewrap("""The equations are LaTeX converted to MathML by latex2mathml, as for the other definition bubbles. The
root over $\\langle e^2\\rangle$ in the old note drew taller than its line, so the phase error is now "the rms of $e$".
The bubble keeps the 460 px width of a bubble with equations and stays within the 400 px height: it is 360 px tall and
does not scroll, so the plots stay in view.""", first="- ", rest="  "),
    "",
    rewrap("""Checks: `info_icons_check.js`, `lockin_units_check.js`, `header_check.js` and `page_logic_check.js` pass.
`scripts_archive/frontend_edits/render_lockin_pll_bubble.py` opens the bubble in a headless Edge without a gateway:
460 by 360 px, not scrolling, looked at by eye. The note was not opened against a live engine."""),
    "",
    "",
])
ROW_AFTER = "| `frontend_edits/definition_bubbles.py` |"
ROWS = [
    "| `frontend_edits/lockin_pll_bubble.py` | `../framework_plan.md`, Section 78.5: the Lock-in page's PLL information "
    "bubble (`frontend/web/lockin.html`, `li-pll-help`) rewritten in short items under three heads, its equations LaTeX "
    "converted to MathML by latex2mathml; the lock's earliest time and the default Minimum amplitude in dBFS computed "
    "and checked in the script. Run from the repository's root. | Historical |",
    "| `frontend_edits/render_lockin_pll_bubble.py` | `../framework_plan.md`, Section 78.5: the PLL bubble opened in a "
    "headless Edge without a gateway (the pages served as files, free ports), its size, whether it scrolls, and a "
    "picture. Run from `frontend/checks` with the output folder. | Historical |",
    "| `frontend_edits/notes_pll_bubble.py` | `../framework_plan.md`, Section 78.5, and these rows; with `--commit` it "
    "commits them, `lockin.html` and the scripts through a temporary index. Run from the repository's root. | "
    "Historical |",
]


def plan_text(text):
    if text.count(NEXT) != 1 or "### 78.5 " in text:
        sys.exit("plan: the anchor not found once, or Section 78.5 exists")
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
    for path, fn, mark in ((PLAN, plan_text, "### 78.5 "), (README, readme_text, ROWS[0])):
        work = (REPO / path).read_bytes().decode("utf-8").replace("\r\n", "\n")
        if mark not in work:
            sys.exit(f"{path}: the working file lacks the edit")
        blobs[path] = fn(git("show", f"{head}:{path}").decode("utf-8")).encode("utf-8")
    for f in SCRIPTS:
        blobs[f] = (REPO / f).read_bytes()
    msg = ("Lock-in page: the PLL information bubble rewritten to be read at a glance, as the user asked (\"current "
           "format is hard to read\")\n\nThe same facts, checked against pll.cpp and the PLL line, in short items under "
           "three heads (the loop, the PLL line, locked), with the Settings notes' spans (info-head, info-text, "
           "info-item); added: the lock's earliest time, (2 ln(1/L) + 2)/B_L, 0.8 s with the defaults, and the default "
           "Minimum amplitude 1e-4 FS rms as the line shows it, -77.0 dBFS. 460 by 360 px, no scrolling. Plan Section "
           "78.5; info_icons_check, lockin_units_check, header_check and page_logic_check pass; rendered in a headless "
           "Edge and looked at.\n")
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
    git("update-ref", "-m", "commit: PLL bubble", "refs/heads/main", c, head)
    os.remove(idx)
    print(head[:8], "->", c[:8])
    print(git("diff", "--stat", head, c).decode())


if __name__ == "__main__":
    commit() if "--commit" in sys.argv[1:] else write()
