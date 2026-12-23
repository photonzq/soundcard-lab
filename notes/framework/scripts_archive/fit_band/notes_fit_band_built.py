"""Plan Section 146.6, the curve fit over a band as built; interfaces.md, Section 13.8 (the entry Add to the list makes
and a fit's band on the page) and Section 30.6 (Delete taking a measurement's fits); the render check's entry in
frontend/README.md; and this folder's new rows in the archive README. Each edit is a function of the text, applied here
to the files of the checkout it runs in (the branch fit-band); the merge into main carries them.

Run from the repository's root:  python notes/framework/scripts_archive/fit_band/notes_fit_band_built.py
                                  (--preview OUT.md writes the subsection and the interfaces texts alone)
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pz_fit"))
from notes_pzfit_auto import bullets, wrap  # noqa: E402

HEAD = "### 146.6 The curve fit over a band as built"

S_A = (
    "Built from the user's choices of Section 146.5 in `frontend/web/fra_fit.js`, `fra.js` and `fra_history.js`; "
    "interfaces.md, Sections 13.8 and 30.6, give the data and the buttons."
)

ITEMS = [
    "**From the view and Zoom to band.** The Region row of the curve fit dialog holds From the view, which puts the "
    "frequency plots' zoomed view into From and to at four significant digits, or empties both when they are not "
    "zoomed, and changes no view; and Zoom to band, which zooms the frequency plots to the band of the table shown "
    "with a tenth of its log span either side, as one more step of their Undo (`zoomFrequencies` in `fra.js`). A zoom "
    "taken for a band is undone after the fit as any zoom is.",
    "**Each band's fit in the list.** Add to the list keeps in the entry's `synthesized` the measurement's number and "
    "id, the table, the band (the reply's `f_lo` and `f_hi`, the ends of the points fitted), the `shown_db`, the fit's "
    "outcome and its reference, and names it by its band: \"fit of #1, 201.6 to 446.1 Hz\". The new entry is picked "
    "at once, which Section 146.5 did not say, so that its band shows and the dialog shows its table. A table without "
    "a band, one begun empty with roots typed in, keeps none.",
    "**Drawn by its band.** On the magnitude, phase and group-delay plots and in the Nyquist pop-up, a fit's entry is "
    "drawn solid inside its band, with its markers, and outside it dashed without markers while Fits dashed outside "
    "their band is ticked (the dialog's new switch, ticked at first and kept with the dialog's view), else not at all. "
    "The dashed parts set no range of the plot, so that a model straying far outside its band does not stretch the "
    "axis, and the readout gives one value per fit: the whole curve's while the dashed parts are drawn, else the "
    "band's alone.",
    "**The band shaded.** While a fit's entry is the one picked last, its band is shaded across the magnitude, phase "
    "and group-delay plots in the entry's colour at 13 % with its edges at 55 %, behind the curves; so is the band of "
    "the dialog's own table, in the text's colour, while that table is drawn on the plots. A band holding every "
    "frequency of its measurement is not shaded.",
    "**The dialog with a fit picked.** `fitMeasurement` gives the dialog the measurement a picked fit's entry was "
    "fitted from, with the entry as `picked`: the Fit view shows the entry's table, read only (Refine and Add to the "
    "list off; Copy to a table, Save .m and Save .py on), and Fit fits the measurement, which the page picks again "
    "when the fit comes back, so that its new fit is the one shown. An entry added before this change, which names its "
    "measurement by number only, leaves nothing to fit.",
    "**Delete.** `FraHistory.remove` deletes a measurement's fits of the list with it and returns their numbers, and "
    "the note line says \"Deleted #1 and its fit, #2\" until the next action in the list. A fit deleted alone takes "
    "nothing else. `FraHistory.pick` shows an entry and picks it last.",
    "**Checks.** `fra_fit_check.js` (60 checks, 16 new): the band in words, the region from a view, the view around a "
    "band, an entry's band and a curve split at its band. `fra_page_check.js` (421, 19 new), whose stand-in elements "
    "now call capture listeners first, as a browser does: the dialog's measurement for a picked fit, its band shaded "
    "in its colour, its curve split with the rules of the readout and the range, no band for a measurement or for a "
    "table over the whole span, an older entry leaving nothing to fit, Zoom to band and Undo, a fit deleted alone, and "
    "Delete taking the measurement's fit with the note line. `frontend/checks/fit_band_render_check.py` (16) in a "
    "headless Microsoft Edge, with a stand-in gateway answering with the gateway's own reply for the made-up response "
    "of Section 146.2: a zoom rectangle drawn with the mouse, From the view, Fit, Add to the list, Undo, the band's "
    "pixels in the entry's colour at 300 Hz and the plot's own at 120 Hz, the switch, Zoom to band and Delete; its "
    "screenshots were looked at. The Nyquist pop-up's checks and `fra_export_check.js` still pass.",
]


def subsection():
    return "\n\n".join([HEAD, wrap(S_A), bullets(ITEMS)])


def edit_plan(text):
    assert "\n### 146.6" not in text
    start = text.index("\n### 146.5 The user's choices, and a measurement's fits deleted with it\n")
    nxt = text.find("\n## 147.", start)
    block = "\n" + subsection() + "\n"
    if nxt < 0:
        return text.rstrip("\n") + "\n" + block
    return text[:nxt].rstrip("\n") + "\n" + block + text[nxt:]


OLD_138 = (
    "over a reference; one begun empty takes those of the data shown then. Add to the list makes an entry whose "
    "`result` is a\nstepped `fra_result` with `stored_only` true: the table's response at the measurement's "
    "frequencies, less its `shown_db`\nand times the reference as measured for a table with `relative_to`, in `rows`, "
    "and `synthesized`,\n`{name, from, table, relative_to}`.\n"
)
NEW_138_TAIL = (
    "Add to the list makes an entry whose `result` is a stepped `fra_result` with `stored_only` true: the table's "
    "response at the measurement's frequencies, less its `shown_db` and times the reference as measured for a table "
    "with `relative_to`, in `rows`, and `synthesized`, `{name, from, from_id, table, region, shown_db, outcome, "
    "relative_to}`: the name with the band (\"fit of #1, 201.6 to 446.1 Hz\"), the measurement's number and id, the "
    "table, the band the table was fitted over (`[f_lo, f_hi]`, left out for a table without one), its `shown_db`, for "
    "the measurement's own fit `{why, free_poles, free_zeros, chi2_nu, steps, cancelled, signature, made_at}`, and the "
    "reference. The new entry is picked at once."
)
BAND_138 = (
    "**A fit's band on the page** (framework_plan.md, Sections 146.5 and 146.6). The dialog's Region row holds "
    "`#fra-fit-from-view`, which puts the frequency plots' zoomed view (the response plots' shared x view) into From "
    "and to at four significant digits, or empties both when they are not zoomed, and `#fra-fit-zoom-band`, which "
    "zooms them to the band of the table shown with a tenth of its log span either side, as one more Undo step. "
    "`#fra-fit-beyond` (Fits dashed outside their band, ticked at first, kept as `beyond` in `scm-ui:/fra:fit-view`) "
    "draws each fit's entry outside its band dashed, else not at all; inside its band an entry is drawn as a "
    "measurement is, its dashed parts setting no range and leaving the readout to the solid part. While a fit's entry "
    "is the one picked last its band is shaded on the magnitude, phase and group-delay plots in its colour, and the "
    "dialog's own table's band in the text's colour while that table is drawn on the plots. With a fit's entry picked "
    "last, the dialog shows its table in the Fit view, read only, and fits the measurement the entry names by "
    "`from_id`, picking that measurement again when the fit comes back; an entry without `from_id` leaves nothing to "
    "fit."
)


def edit_interfaces(text):
    assert "#fra-fit-from-view" not in text
    i = text.index(OLD_138)
    head = "over a reference; one begun empty takes those of the data shown then. "
    para_start = text.rindex("\n\n", 0, i) + 2
    para = text[para_start:i] + head
    new_para = wrap(" ".join((para + NEW_138_TAIL).split())) + "\n\n" + wrap(BAND_138) + "\n"
    text = text[:para_start] + new_para + text[i + len(OLD_138):]
    old_del = "`#fra-hist-del` (Delete) removes it for good;"
    assert text.count(old_del) == 1
    j = text.index(old_del)
    p0 = text.rindex("\n\n", 0, j) + 2
    p1 = text.index("\n\n", j)
    para = text[p0:p1].replace(old_del, "`#fra-hist-del` (Delete) removes it for good, and a measurement's fits of the "
                                        "list with it (the entries whose `result.synthesized.from_id` names it, "
                                        "Section 13.8), the note line naming them until the next action in the list;")
    return text[:p0] + wrap(" ".join(para.split())) + text[p1:]


README_CHECK = (
    "```powershell\n"
    "& \"C:\\ProgramData\\anaconda3\\python.exe\" frontend\\checks\\fit_band_render_check.py\n"
    "```\n\n"
    + wrap(
        "checks the curve fit over a band on the FRA page (plan Section 146.5) in a headless Microsoft Edge without an "
        "engine or a gateway: a zoom rectangle drawn with the mouse, From the view, a fit answered with the gateway's "
        "own reply, Add to the list, the band's pixels, the switch for the fits outside their bands, Zoom to band and "
        "Delete taking a measurement's fits; screenshots in a new temporary folder, or `--out`."
    )
    + "\n\n"
)


def edit_frontend_readme(text):
    assert "fit_band_render_check.py" not in text
    anchor = "```powershell\nnode frontend\\checks\\nyquist_popup_check.js\n```"
    i = text.index(anchor)
    return text[:i] + README_CHECK + text[i:]


ROWS = [
    ("`fit_band/notes_fit_band_built.py`",
     "Plan Section 146.6, the curve fit over a band as built; interfaces.md, Sections 13.8 and 30.6; the render "
     "check's entry in `frontend/README.md`; these rows. Each edit a function of the text, applied in the checkout it "
     "runs in. `--preview OUT.md` writes the texts alone.",
     "Historical"),
    ("`fit_band/debug_fit_band_zoom.py`",
     "Opens the FRA page with the render check's stand-in in a headless Edge, opens Fit… and prints the dialog's "
     "place, whether the magnitude plot's Zoom is on after a click on its button, and the view after a rectangle: it "
     "showed that the open dialog covers that button. Takes the repository's root as its argument.",
     "Historical"),
]


def edit_archive_readme(text):
    assert "fit_band/notes_fit_band_built.py" not in text
    anchor = "| `fit_band/commit_fit_band_choices.py` |"
    i = text.index(anchor)
    j = text.index("\n", i)
    rows = "".join(f"| {a} | {b} | {c} |\n" for a, b, c in ROWS)
    return text[:j + 1] + rows + text[j + 1:]


EDITS = {
    "notes/framework/framework_plan.md": edit_plan,
    "notes/framework/interfaces.md": edit_interfaces,
    "frontend/README.md": edit_frontend_readme,
    "notes/framework/scripts_archive/README.md": edit_archive_readme,
}


def main():
    for path, edit in EDITS.items():
        raw = open(path, "rb").read()
        text = raw.decode("utf-8")
        crlf = "\r\n" in text
        new = edit(text.replace("\r\n", "\n"))
        open(path, "wb").write((new.replace("\n", "\r\n") if crlf else new).encode("utf-8"))
        print(f"{path}: edited")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--preview":
        Path(sys.argv[2]).write_text(subsection() + "\n\n" + wrap(NEW_138_TAIL) + "\n\n" + wrap(BAND_138) + "\n",
                                     encoding="utf-8", newline="\n")
        print("preview written")
    else:
        main()
