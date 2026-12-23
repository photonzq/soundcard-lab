"""Plan Section 144.7: the Nyquist pop-up as built on the FRA page and the Impedance page (the user: "build it");
interfaces.md, Section 9.12, the module's accessor; the two checks in frontend/README.md; these scripts' rows in the
archive README; and the commit through a temporary index (main's tree with these paths alone replaced).

The notes are main's versions with these edits, applied to the working files right before the commit. The new files
(the module, its style sheet, its two checks, this script and the debugging script beside it) go in as they are. The
pages and the page checks changed go in as their working files only where every changed hunk against main is this
work's (it names the pop-up, nyquist or colormaps.js); another hunk stops the commit, so that no other session's
unfinished lines go in. Then main moves with its old value as a guard, the real index of these paths is reset to it,
and every committed blob is compared with what was meant.

Run from the repository's root:  python notes/framework/scripts_archive/fra_nyquist/commit_fra_nyquist_built.py
                                  (--preview OUT.md writes the plan's subsection and the interfaces section alone)
"""
import difflib
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pz_fit"))
from notes_pzfit_auto import bullets, wrap  # noqa: E402

SELF = "notes/framework/scripts_archive/fra_nyquist/commit_fra_nyquist_built.py"
DEBUG = "notes/framework/scripts_archive/fra_nyquist/debug_dialog_geometry.py"

# ---- the plan: Section 144.7 ---------------------------------------------------------------------------------------

HEAD = "### 144.7 The pop-up as built, on the FRA page and the Impedance page"

S_A = (
    "The user asked to build the pop-up (\"build it\") with the choices of Sections 144.4 to 144.6. It is one module "
    "of its own, `frontend/web/nyquist_popup.js` with its style sheet `nyquist_popup.css`, which the FRA page and the "
    "Impedance page load after `colormaps.js` and mount once each with an accessor of their own (interfaces.md, "
    "Section 9.12), in place of the `fra_nyquist.js` and the lines of `fra.css` that Sections 144.2 and 144.5 named "
    "for the FRA page alone. Each page draws it with its plots: the FRA page with its loop plot, whenever the history, "
    "a switch, the reference, the fit or the cursor changes and while a run's results arrive; the Impedance page with "
    "its response plots. While it is shut it draws nothing."
)

ITEMS = [
    "**The dialog.** Nyquist… opens it: on the FRA page in the phase plot's heading beside the Loop plot list, on the "
    "Impedance page in the Complex plane panel's heading before its zoom buttons. It is a floating dialog, not modal, "
    "placed under its button and kept inside the window, with the title bar of interfaces.md, Section 9.10, which "
    "takes its Close; Escape shuts it too. Its heading holds the Range list (on the FRA page), the switch Colour by "
    "frequency, the list of colour maps and the zoom's buttons; the line under the plot is the readout. Both headings "
    "with the new button stay on one line in windows 1280 and 1600 px wide.",
    "**The view.** The Range list offers Fitted to the curves first, then Holding the unit circle, ±2, ±5 and ±20, all "
    "on equal scales with the zoom of interfaces.md, Section 9.8. The fitted view centres the box of every point "
    "drawn, takes its scale from the side that needs more units per pixel and adds a tenth, so that the curves span "
    "1/1.1 of that side. Holding the unit circle is the Loop plot panel's All points: a half-width of 1.1 times the "
    "larger of 1.2 and the curves' reach, rounded up to 1, 2 or 5 times a power of ten. Another Range or another unit "
    "drops a zoomed view. The Impedance page has the fitted view alone, and so no Range list. The grid takes one step "
    "along both axes, about four along the shorter side, so that its cells are square on the equal scales. The Loop "
    "plot panel steps each axis apart; on the pop-up that put the labels of the longer axis about 45 px apart, and the "
    "plot left one of them out once the colour scale narrowed it.",
    "**The FRA page's curves.** Every measurement shown in the history, as the magnitude plot draws it: its gain as "
    "the 1k Norm switch shows it, in the gain's units, H2 dashed beside H1 for a stepped run with a reference input, "
    "the one picked last on top; with a measurement marked Ref, each one's H1 over the reference at its own "
    "frequencies. The curve fit's response of the measurement picked last is dashed in the text's colour, as on the "
    "magnitude and phase plots, and a stepped run's H1 has a dot at each point, as on the panel. The unit is the "
    "magnitude plot's on its Linear scale: FS/FS under full scale, the gain's ratio with a calibration, × Ref over a "
    "reference. The unit circle and the critical point follow Loop margins as on the panel, $-1$ or, at Unstable at "
    "0°, $+1$, in every Range.",
    "**The Impedance page's curves.** The corrected impedance, with a dot at each point and a ring in the warning "
    "colour at a flagged point as its panel draws them (the suppression flag, a representation's, left out); the "
    "uncorrected impedance, dashed, while Uncorrected is ticked; and the T/S fit's, dashed, while its overlay is "
    "ticked, as $Z = \\lvert Z \\rvert e^{j \\varphi}$ from the fit's `fit_abs` and `fit_phase_deg`. Both axes are in "
    "ohms with the SI prefix of the view's reach, $\\mathrm{Im}\\,Z$ upward. There is no unit circle and no critical "
    "point.",
    "**The marks of the decades.** A dot marks each decade of frequency on every curve, interpolated against log f "
    "between the two points around it. The curve that the cursor follows (on the FRA page H1 of the measurement "
    "picked last, on the Impedance page the corrected impedance) carries the labels, each at the first of four places "
    "around its dot that lies in the plot area and clear of the labels drawn. Where none is free, as where a curve "
    "stands still over several decades, the dot goes without its label and the readout gives the frequency.",
    "**Colour by frequency.** The switch is off at first, and the list of the six colour maps of `colormaps.js`, "
    "viridis first, is greyed while it is off. On, every curve is drawn in segments, each in the colour of its middle "
    "frequency (the geometric mean of its ends) on a logarithmic scale that spans the frequencies of every curve "
    "drawn. Its dots take their own frequencies' colours, the marks of the decades become rings in the text's colour, "
    "and the scale stands in the right margin, a bar 10 px wide with each decade's frequency beside it. Off, each "
    "curve keeps its colour of the history or of the page's traces.",
    "**The cursor and the readout.** The pointer moves the page's cursor to the main curve's point nearest it on the "
    "screen, which a ring marks, so that every plot of the page reads the same point. On the FRA page the cursor "
    "follows the pointer and goes when the pointer leaves, as on the page's plots and the Loop plot panel; Section "
    "144.5 said that a click would move it, which the page's plots do not do. On the Impedance page a click pins the "
    "cursor and another releases it, as on its plots (ui_audit.md, IMP-32). The FRA page's readout gives the "
    "measurement's number when several are shown, H1 for a run with a reference input, the frequency, the real and "
    "imaginary parts in the axes' unit with four significant digits at the main curve's reach (the same digits at "
    "every point, so that the line holds still), and the point's gain in dB and phase; the render check below read "
    "\"#2 H1 1258.9 Hz, Re -0.00302, Im -0.02101 FS/FS, -33.46 dB, -98.2°\". The Impedance page's readout is its "
    "Complex plane panel's, \"162.2 Hz: 6.5997 Ω, -3.6893 Ω j\", with the stimulus level of a sweep made with the "
    "automatic level.",
    "**What is kept.** The Range, the switch and the map are kept per page across reloads, as every control marked "
    "`data-persist` is (`header.js`). Nothing else is saved from the pop-up.",
]

S_B = (
    "Checks. `frontend/checks/nyquist_popup_check.js` runs the module in Node with `colormaps.js`: the marks of the "
    "decades (interpolated, in any order of the points, with a gap beside a decade), the fitted view and the view "
    "holding the unit circle on equal scales, the views about the origin, the colour maps' ends, the decades' texts, "
    "and each page's order of scripts, style sheet and button; its 44 checks pass. `fra_page_check.js` checks the FRA "
    "page's accessor with stand-in measurements in 22 new checks: H1 and H2 of a run with a reference input and their "
    "real and imaginary parts, the unit, a second measurement on top in its own colour, the readout, the fit's "
    "response, and each measurement over a reference with its readout. `impedance_page_check.js` checks the Impedance "
    "page's accessor in 10: the three curves in their order, the fit's parts, the flags and an empty sweep. Both pass "
    "whole (402 and 259 checks). `frontend/checks/nyquist_popup_render_check.py` opens both pop-ups in a headless "
    "Microsoft Edge, the pages served by a stand-in of its own on free ports with made-up measurements, and checks "
    "the dialog, the Range list, the curves, the views and their equal scales, the critical point at each setting of "
    "Loop margins by the error colour's pixels, the pointer moving the page's cursor with both readouts, the pin, the "
    "colour scale's top in viridis and in magma, Escape and Close, the controls kept across a reload, and both "
    "headings at 1280 and 1600 px; its 43 checks pass, and its screenshots were looked at. The render checks of the "
    "decay views, the automatic level and the negative level fields, and the Node checks of the generator's filter "
    "editor, the replies, the information icons, the header and the main page's logic still pass."
)


def subsection():
    return "\n\n".join([HEAD, wrap(S_A), bullets(ITEMS), wrap(S_B)])


def edit_plan(text):
    assert "\n### 144.7" not in text, "Subsection 144.7 is already in the plan"
    start = text.index("\n### 144.6 The pop-up can serve the Impedance page too")
    nxt = text.find("\n## 145.", start)
    block = "\n" + subsection() + "\n"
    if nxt < 0:
        return text.rstrip("\n") + "\n" + block
    return text[:nxt].rstrip("\n") + "\n" + block + text[nxt:]


# ---- interfaces.md: Section 9.12 -------------------------------------------------------------------------------------

I_HEAD = "### 9.12 The Nyquist pop-up shared by the FRA page and the Impedance page"

I_A = (
    "`frontend/web/nyquist_popup.js` draws curves of the imaginary against the real part in a floating dialog (Section "
    "9.10), on equal scales with the zoom (Section 9.8), with a view fitted to the curves, a dot at each decade of "
    "frequency and, behind a switch, the curves coloured by frequency through a map of `colormaps.js` "
    "(framework_plan.md, Section 144.7). A page loads it after `plot.js`, `units.js` and `colormaps.js`, links "
    "`nyquist_popup.css`, puts a button Nyquist… in a plot's heading and mounts the module once. "
    "`NyquistPopup.mount(o)` builds the dialog and returns `{open, close, draw, isOpen, plot}`; the page calls "
    "`draw()` wherever it draws its plots again, and the pop-up draws only while it is open. Without a document, as in "
    "the Node checks' stand-in pages, it returns a handle that does nothing. Its Range list, switch and map carry "
    "`data-persist`, so that `header.js` keeps them per page. The accessor `o` holds:"
)

I_ITEMS = [
    "**`id`, `title`, `info`, `button`.** The prefix of the dialog's element ids (`fra-nyq`, `imp-nyq`), its title, "
    "the text of its information bubble, and the button that opens it.",
    "**`ranges`.** The Range list's keys: `curves` (fitted to the curves), `circle` (holding the unit circle) and the "
    "half-widths `2`, `5` and `20` on the shorter side. A list of one key is left out.",
    "**`curves()`.** The curves in drawing order, the last on top, each `{f, re, im, colour, dash, dots, flags, main, "
    "labelled}`: the frequencies in Hz, the real and imaginary parts (null where there is none), a CSS colour, a "
    "dashed line, a dot at each point, the points flagged (drawn as rings in the warning colour), whether the page's "
    "cursor counts the curve's points (one curve at most), and whether its marks of the decades carry their "
    "frequencies.",
    "**`unit()` and `labels(unit)`.** `{base, si}`: the unit of both axes and whether an SI prefix is chosen from the "
    "view's reach; and the two axes' names for the unit with its prefix.",
    "**`critical()`.** Null, or `{x, label}`: the critical point on the real axis, drawn with the unit circle.",
    "**`cursor()`, `hover(i)`, `leave()`, `click(i)`.** The page's cursor, an index of the main curve's points or "
    "null; the pointer nearest the main curve's point i, the pointer leaving the plot, and a click there (optional), "
    "each of which the page turns into its own cursor's rules.",
    "**`readout(i, point)` and `empty()`.** The readout's HTML at the cursor, point being `{f, re, im}`; and the "
    "plot's message when no curve has a point.",
]

I_B = (
    "The FRA page gives every measurement shown in the history as its magnitude plot draws it, the curve fit's "
    "response and the critical point of Loop margins; the Impedance page gives the corrected impedance, and the "
    "uncorrected one and the T/S fit's while they are ticked, in ohms with prefixes. Checks: "
    "`frontend/checks/nyquist_popup_check.js`, the two pages' Node checks and "
    "`frontend/checks/nyquist_popup_render_check.py` (framework_plan.md, Section 144.7)."
)


def interfaces_section():
    items = "\n".join(wrap(f"{n}. {t}", "", "   ") for n, t in enumerate(I_ITEMS, 1))
    return "\n\n".join([I_HEAD, wrap(I_A), items, wrap(I_B)])


def edit_interfaces(text):
    assert "\n### 9.12 " not in text, "Section 9.12 is already in interfaces.md"
    anchor = "\n## 10. Results computed by the engine: the results mapping\n"
    i = text.index(anchor)
    return text[:i].rstrip("\n") + "\n\n" + interfaces_section() + "\n" + text[i:]


# ---- frontend/README.md: the two checks ------------------------------------------------------------------------------

README_CHECKS = (
    "```powershell\n"
    "node frontend\\checks\\nyquist_popup_check.js\n"
    "```\n\n"
    "```powershell\n"
    "& \"C:\\ProgramData\\anaconda3\\python.exe\" frontend\\checks\\nyquist_popup_render_check.py\n"
    "```\n\n"
    + wrap(
        "check the Nyquist pop-up of the FRA and Impedance pages (`nyquist_popup.js`; interfaces.md, Section 9.12). "
        "The first runs the module in Node: the marks at each decade, the view fitted to the curves and the one "
        "holding the unit circle on equal scales, the colour maps' ends, the decades' texts and the pages' order of "
        "scripts. The second starts no engine or gateway: it serves the pages itself, gives the FRA page made-up "
        "measurements and the Impedance page a made-up sweep, opens both pop-ups in a headless Microsoft Edge with a "
        "fresh temporary profile, checks what they draw and read, the cursor, the colour scale, Escape, Close and the "
        "controls kept across a reload, and saves screenshots (in a new temporary folder, or `--out`). The pages' "
        "accessors are checked by `fra_page_check.js` and `impedance_page_check.js`."
    )
    + "\n\n"
)


def edit_frontend_readme(text):
    assert "nyquist_popup_check.js" not in text
    anchor = "```powershell\nnode frontend\\checks\\sweeps_page_check.js\n```"
    i = text.index(anchor)
    return text[:i] + README_CHECKS + text[i:]


# ---- the archive README: these scripts' rows -------------------------------------------------------------------------

ROWS = (
    "| `fra_nyquist/commit_fra_nyquist_built.py` | Plan Section 144.7, the pop-up as built on both pages; "
    "interfaces.md, Section 9.12, the module's accessor; the checks in `frontend/README.md`; these rows; and the "
    "commit through a temporary index, the pages and page checks taken only where every hunk is this work's. "
    "`--preview OUT.md` writes the two sections alone. | Historical |\n| `fra_nyquist/debug_dialog_geometry.py` | "
    "Opens the FRA page's pop-up in a headless Edge with the render check's stand-in and prints the dialog's, canvas's "
    "and readout's places, which showed that the dialog's foot was not cut off: `header.js` moves Close into the title "
    "bar. Takes the repository's root as its argument. | Historical |\n"
)


def edit_archive_readme(text):
    assert "fra_nyquist/commit_fra_nyquist_built.py" not in text
    anchor = "| `fra_nyquist/commit_fra_nyquist_impedance_choice.py` |"
    i = text.index(anchor)
    j = text.index("\n", i)
    return text[:j + 1] + ROWS + text[j + 1:]


SHARED = {
    "notes/framework/framework_plan.md": edit_plan,
    "notes/framework/interfaces.md": edit_interfaces,
    "frontend/README.md": edit_frontend_readme,
    "notes/framework/scripts_archive/README.md": edit_archive_readme,
}
NEW = [
    "frontend/web/nyquist_popup.js",
    "frontend/web/nyquist_popup.css",
    "frontend/checks/nyquist_popup_check.js",
    "frontend/checks/nyquist_popup_render_check.py",
    SELF,
    DEBUG,
]
CODE = [
    "frontend/web/fra.html",
    "frontend/web/fra.js",
    "frontend/web/impedance.html",
    "frontend/web/impedance.js",
    "frontend/checks/fra_page_check.js",
    "frontend/checks/impedance_page_check.js",
]
MARKERS = ("nyquist", "colormaps.js")
MESSAGE = (
    "Nyquist pop-up on the FRA and Impedance pages, as built (plan Section 144.7; interfaces.md, Section 9.12): one "
    "module, nyquist_popup.js with nyquist_popup.css, each page mounting it with an accessor and drawing it with its "
    "plots. Nyquist… opens a floating dialog, not modal, with its title bar; Escape and Close shut it. On equal scales "
    "with the zoom it draws, on the FRA page, every measurement shown in the history as the magnitude plot does (1k "
    "Norm, the gain's units, H2 dashed, over the reference when one is marked) with the fit's response of the one "
    "picked last, the Range list offering the view fitted to the curves first, then the unit circle, +-2, +-5 and "
    "+-20, the unit circle and the critical point following Loop margins; on the Impedance page the corrected "
    "impedance, the uncorrected one and the T/S fit's while ticked, in ohms with prefixes, Im Z upward. A dot at each "
    "decade, labelled on the cursor's curve where its label finds room; one grid step on both axes; Colour by "
    "frequency with the six maps, viridis first, and the scale beside the plot. The pointer moves the page's cursor "
    "(on the Impedance page a click pins it) and the readout follows; the Range, the switch and the map are kept per "
    "page. Checks: nyquist_popup_check 44, fra_page_check 402 (22 new), impedance_page_check 259 (10 new), "
    "nyquist_popup_render_check 43 in a headless Edge; the decay, automatic level and negative level render checks and "
    "five other page checks unchanged"
)


def git(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def content(path):
    raw = open(path, "rb").read()
    assert b"\0" not in raw, f"{path}: the working file reads with NUL bytes"
    return raw.replace(b"\r\n", b"\n")


def own_hunks_only(path, head):
    """The working file's changes against main are this work's alone: every changed hunk names the pop-up."""
    old = git("show", f"{head}:{path}").decode("utf-8").split("\n")
    new = content(path).decode("utf-8").split("\n")
    foreign = []
    for tag, a0, a1, b0, b1 in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        hunk = "\n".join(old[a0:a1] + new[b0:b1]).lower()
        if not any(m in hunk for m in MARKERS):
            foreign.append(f"{path}: lines {a0 + 1}-{a1} of main")
    return foreign


def main():
    head = git("rev-parse", "HEAD").decode().strip()
    assert git("symbolic-ref", "HEAD").decode().strip() == "refs/heads/main"
    foreign = [f for path in CODE for f in own_hunks_only(path, head)]
    if foreign:
        raise SystemExit("hunks not of this work, nothing committed:\n" + "\n".join(foreign))
    for path, edit in SHARED.items():  # the working files first, other sessions' lines kept
        raw = open(path, "rb").read()
        assert b"\0" not in raw, f"{path}: the working file reads with NUL bytes"
        text = raw.decode("utf-8")
        crlf = "\r\n" in text
        new = edit(text.replace("\r\n", "\n"))
        open(path, "wb").write((new.replace("\n", "\r\n") if crlf else new).encode("utf-8"))
    meant = {path: content(path) for path in NEW + CODE}
    for path, edit in SHARED.items():
        meant[path] = edit(git("show", f"{head}:{path}").decode("utf-8")).encode("utf-8")
    fd, index = tempfile.mkstemp(prefix="fra-nyquist-built-index-")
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
    git("reset", "-q", "--", *meant)
    bad = [p for p in meant if git("cat-file", "blob", f"{commit}:{p}") != meant[p]]
    changed = git("diff", "--name-only", head, commit).decode().split()
    print(f"main {head[:8]} -> {commit[:8]}; {len(meant)} paths, {len(changed)} changed; committed unlike meant: "
          f"{bad or 'none'}; outside the list: {sorted(set(changed) - set(meant)) or 'none'}")
    for path in list(SHARED) + CODE:
        print(f"{path}: the working file equals the committed version: {content(path) == meant[path]}")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--preview":
        Path(sys.argv[2]).write_text(subsection() + "\n\n" + interfaces_section() + "\n\n" + README_CHECKS,
                                     encoding="utf-8", newline="\n")
        print("preview written")
    else:
        main()
