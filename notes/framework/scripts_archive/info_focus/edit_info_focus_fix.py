"""One-off edit: the user's choice A for the information bubble that opened with seven dialogs (ui_audit.md, the
section on it): the title of each of the seven takes the opening focus (tabindex="-1" and autofocus), as in the
dialogs that already do so, so that the opening focus is not on an information icon, whose focus shows its bubble
(header.js).

  settings.js       Settings (every page): the title span.
  index.html        the knob and FFT length and window dialogs: their title spans (the openers then focus the chosen
  generator.html    digit or row, as before).
  lockin.html       the knob dialog: its title span.
  refine_ui.js      Automatic refinement (FRA and Sweeps pages): the h2 gains a span that carries the title's id.
  fra_decay.js      Decay views: autofocus beside its tabindex.
  nyquist_popup.js  the Nyquist popup: autofocus beside its tabindex.
  fra_fit.js        Curve fit: the h2 gains a span that carries the title's id.
  info_icons_check.js  no dialog of a page's markup opens with the focus on an information icon; a script that builds
                    a floating dialog with information icons names an element with autofocus.
  interfaces.md     Section 9.3, item 4, and Section 9.10, item 4.

Arguments: the repository root and, optionally, keys (the edits applied in place, in the order given; with no keys
every key in the order of FILES), or --file PATH KEY to apply one key to the file at PATH, for the commit, built from
HEAD's text. Each old text must occur exactly once.
"""
import sys
import textwrap
from pathlib import Path

NOTE = ("the title takes the focus when the dialog opens (autofocus), not the information icon after it, whose bubble "
        "header.js shows on focus (ui_audit.md, the bubble that opened with seven dialogs)")


def comment(indent):
    """NOTE as comment lines at the indent given, each at most 120 characters."""
    pre = " " * indent + "// "
    return "".join(pre + line + "\n" for line in textwrap.wrap(NOTE, 120 - len(pre)))

SETTINGS = [
    ("""            '<h2><span id="hdr-settings-title">Settings</span></h2>' +
""", comment(12) + """            '<h2><span id="hdr-settings-title" tabindex="-1" autofocus>Settings</span></h2>' +
"""),
]

KNOB = ("""    <h2><span id="knob-title">Frequency</span>""", """    <h2><span id="knob-title" tabindex="-1" autofocus>Frequency</span>""")
FFT = ("""    <h2><span id="fft-title">FFT length and window</span>""",
       """    <h2><span id="fft-title" tabindex="-1" autofocus>FFT length and window</span>""")

REFINE = [
    ("""            `<h2 id="${id("title")}">Automatic refinement</h2>` +
""", comment(12) + """            `<h2><span id="${id("title")}" tabindex="-1" autofocus>Automatic refinement</span></h2>` +
"""),
]

DECAY = [
    ("""            `<h2><span id="${id("title")}" tabindex="-1">Decay views</span>${info("help",
""", comment(12) + """            `<h2><span id="${id("title")}" tabindex="-1" autofocus>Decay views</span>${info("help",
"""),
]

NYQUIST = [
    ("""            `<h2><span id="${id("title")}" tabindex="-1">${o.title}</span>` +
""", comment(12) + """            `<h2><span id="${id("title")}" tabindex="-1" autofocus>${o.title}</span>` +
"""),
]

FIT = [
    ("""        const head = node("h2", {id: "fra-fit-title", textContent: "Curve fit"}, dlg);
""", """        const head = node("h2", {}, dlg);
""" + comment(8) + """        node("span", {id: "fra-fit-title", textContent: "Curve fit", tabIndex: -1, autofocus: true}, head);
"""),
]

CHECK = [
    ("""// elsewhere or Escape closes it, a second click on the icon closes it, another icon's bubble replaces it, and a click
// on an icon does not fold the box of a summary it sits in. No browser, gateway or engine is used.
""", """// elsewhere or Escape closes it, a second click on the icon closes it, another icon's bubble replaces it, and a click
// on an icon does not fold the box of a summary it sits in. No dialog opens with the focus on an icon, whose bubble
// would then show (interfaces.md, Section 9.10, item 4): in a page's markup, a dialog's element with autofocus or,
// without one, its first element that Tab reaches is not an icon; a script that builds a floating dialog holding icons
// names an element with autofocus (a reading of its source, which this check does not run). No browser, gateway or
// engine is used.
"""),
    ("""        if (pop && !pop[3].trim() && pop[4] === "/") check(`${a.id}: empty bubble, icon hidden at first (1 yes)`, a.hidden ? 1 : 0, 1, 0);
    }
}
""", """        if (pop && !pop[3].trim() && pop[4] === "/") check(`${a.id}: empty bubble, icon hidden at first (1 yes)`, a.hidden ? 1 : 0, 1, 0);
    }
    // A dialog opens with the focus on its element with autofocus or, without one, on its first element that Tab
    // reaches (HTML, the dialog focusing steps and the focus delegate): not hidden, disabled or out of the order
    // (tabindex="-1"). That element is not an information icon (ui_audit.md, the bubble that opened with seven
    // dialogs).
    for (const [, da, body] of html.matchAll(/<dialog\\b([^>]*)>([\\s\\S]*?)<\\/dialog>/g)) {
        const d = attrs(da);
        const auto = /<[\\w-]+\\b[^>]*\\bautofocus\\b/.test(body);
        let first = null;
        for (const [, tag, ta] of body.matchAll(/<(button|select|input|textarea|summary|a)\\b([^>]*)>/g)) {
            const a = attrs(ta);
            if (a.hidden || a.disabled || a.tabindex === "-1" || (tag === "input" && a.type === "hidden") ||
                (tag === "a" && !a.href)) continue;
            first = {tag, a};
            break;
        }
        const onIcon = !auto && !!first && first.tag === "button" && String(first.a.class).split(" ").includes("info");
        const where = auto ? "its element with autofocus" : first ? first.a.id || first.tag : "the dialog itself";
        check(`${d.id}: opens with the focus on ${where}, not on an information icon (1 yes)`, onIcon ? 0 : 1, 1, 0);
    }
}

// ---- the dialogs that scripts build ---------------------------------------------------------------------------------
// A script that builds a floating dialog holding information icons names an element with autofocus, the title where
// the dialog's first element that Tab reaches would be an icon: a reading of the script's source.
console.log("scripts that build floating dialogs with information icons");
for (const file of fs.readdirSync(WEB).filter(f => f.endsWith(".js")).sort()) {
    const js = fs.readFileSync(path.join(WEB, file), "utf8");
    const builds = /<dialog\\b[^>]*\\bclass="[^"]*\\bfloating\\b/.test(js) ||
        /node\\("dialog",\\s*\\{[^}]*className:\\s*"floating\\b/.test(js);
    const icons = /class="info"|className:\\s*"info"|\\binfoIcon\\(/.test(js);
    if (!builds || !icons) continue;
    check(`${file}: names an element with autofocus (1 yes)`, /\\bautofocus\\b/.test(js) ? 1 : 0, 1, 0);
}
"""),
]

INTERFACES = [
    ("""   `<span>`. `frontend/checks/info_icons_check.js` checks the markup of every page and the behaviour.
""", """   `<span>`. `frontend/checks/info_icons_check.js` checks the markup of every page and the behaviour, and that no
   dialog opens with the focus on an icon (Section 9.10, item 4).
"""),
    ("""   gave it to Close at its foot. Opening Settings focuses its first information icon, which shows its bubble; it did
   so before.
""", """   gave it to Close at its foot. An information icon shows its bubble while it has the focus (Section 9.3), so a dialog
   whose first such control would be an icon gives its title the opening focus, with `tabindex="-1"` and `autofocus`
   on the title: Settings, the knob, FFT length and window, Automatic refinement, Decay views, the Nyquist popup and
   Curve fit, as STI levels, Source, Tone generator, Gain and microphone, the Meters page's peaks and the modulation
   editor do (the filter editor gives it to its Kind list). The knob and FFT dialogs then move the focus to the chosen
   digit or row, as before. `info_icons_check.js` checks the pages' dialogs and the scripts that build dialogs for it
   (ui_audit.md, the section on the bubble that opened with seven dialogs).
"""),
]

# In the order of the commit: the seven titles, their check, the interface's note.
FILES = {"settings": ("frontend/web/settings.js", SETTINGS),
         "index": ("frontend/web/index.html", [KNOB, FFT]),
         "generator": ("frontend/web/generator.html", [KNOB, FFT]),
         "lockin": ("frontend/web/lockin.html", [KNOB]),
         "refine": ("frontend/web/refine_ui.js", REFINE),
         "decay": ("frontend/web/fra_decay.js", DECAY),
         "nyquist": ("frontend/web/nyquist_popup.js", NYQUIST),
         "fit": ("frontend/web/fra_fit.js", FIT),
         "check": ("frontend/checks/info_icons_check.js", CHECK),
         "interfaces": ("notes/framework/interfaces.md", INTERFACES)}


def edit(path, pairs):
    raw = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in raw else "\n"
    t = raw.replace("\r\n", "\n")
    for a, b in pairs:
        if t.count(a) != 1:
            sys.exit(f"{path}: not once ({t.count(a)}): {a[:70]}")
        t = t.replace(a, b)
    open(path, "w", encoding="utf-8", newline="").write(t.replace("\n", nl))
    print("edited", path)


def main():
    if sys.argv[1] == "--file":
        edit(sys.argv[2], FILES[sys.argv[3]][1])
        return
    root = Path(sys.argv[1])
    for key in sys.argv[2:] or list(FILES):
        rel, pairs = FILES[key]
        edit(root / rel, pairs)


if __name__ == "__main__":
    main()
