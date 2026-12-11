"""The Meters page's panel heads take the Settings glyph (U+E713, titled "Settings") again instead of the text
"Settings…", so that a panel's title has its room (ui_audit.md, SHR-18; the user's choice after the renames cut the
titles to "Ch 1 · Peak t…"). The "×" that removes the panel stays. Edits meters.js, the head's rule in meters.html and
the two checks that read the buttons, each by exact text replacement in the file's own line endings.
Run from the repository root:

    python notes/framework/scripts_archive/ui_fixes/meter_heads_glyph.py
"""
import sys

EDITS = {
    "frontend/web/meters.js": [
        ('    // buttons: "Settings…" as text, and "×" with the title "Remove …" for removing the panel, as an item is removed\n'
         '    // on every page; the Close glyph is only for closing a plot panel (ui_audit.md, SHR-18).\n',
         '    // buttons: the Settings glyph (U+E713, titled "Settings"), which leaves the title its room, and "×" with the\n'
         '    // title "Remove …" for removing the panel, as an item is removed on every page; the Close glyph is only for\n'
         '    // closing a plot panel (ui_audit.md, SHR-18).\n'),
        ('<button type="button" class="meter-set" title="Settings">Settings…</button>',
         '<button type="button" class="meter-set" title="Settings" aria-label="Settings">&#xE713;</button>'),
    ],
    "frontend/web/meters.html": [
        ('/* The head\'s "Settings…" and "×" (ui_audit.md, SHR-18) in the small text, 22 px tall as the caption buttons were, so\n'
         '   that the head keeps its height; the title gives way with its ellipsis. */\n'
         '.meter-buttons { flex: none; display: flex; gap: 4px; }\n'
         '.meter-buttons button, .trace-remove { font-size: 12px; line-height: 16px; min-width: 28px; }\n',
         '/* The head\'s Settings glyph and "×" (ui_audit.md, SHR-18), 22 px tall as the plot panels\' caption buttons, so that\n'
         '   the head keeps its height: the glyph in the icon font, as on those buttons, the "×" in the small text. */\n'
         '.meter-buttons { flex: none; display: flex; gap: 4px; }\n'
         '.meter-buttons button, .trace-remove { font-size: 12px; line-height: 16px; min-width: 28px; }\n'
         '.meter-buttons .meter-set { font-family: var(--icons); font-size: 10px; }\n'),
    ],
    "frontend/checks/meters_page_check.js": [
        ("    check(`a panel's buttons: 'Settings…' titled 'Settings', '×' titled 'Remove ${titleOf(p)}' (SHR-18; 1 = yes)`,\n"
         '          set.textContent === "Settings…" && set.title === "Settings" && rm.textContent === "×" &&\n',
         "    check(`a panel's buttons: the Settings glyph titled 'Settings', '×' titled 'Remove ${titleOf(p)}' (SHR-18; 1 = yes)`,\n"
         '          ["\\uE713", "&#xE713;"].includes(set.textContent) && set.title === "Settings" && rm.textContent === "×" &&\n'),
    ],
    "frontend/checks/usability_interactions_check.py": [
        ('    prc.check("a meter\'s buttons: \'Settings…\' as text and \'×\' titled \'Remove …\' (ui_audit.md, SHR-18)",\n'
         '              btn["set"] == "Settings…" and btn["setTitle"] == "Settings" and btn["rm"] == "×" and\n',
         '    prc.check("a meter\'s buttons: the Settings glyph and \'×\' titled \'Remove …\' (ui_audit.md, SHR-18)",\n'
         '              btn["set"] == "\\ue713" and btn["setTitle"] == "Settings" and btn["rm"] == "×" and\n'),
    ],
}


def main():
    texts = {}
    for path, edits in EDITS.items():
        text = open(path, encoding="utf-8", newline="").read()
        eol = "\r\n" if "\r\n" in text else "\n"
        for old, new in edits:
            old, new = old.replace("\n", eol), new.replace("\n", eol)
            if text.count(old) != 1:
                sys.exit(f"{path}: {text.count(old)} matches of {old[:60]!r}; nothing written")
            text = text.replace(old, new)
        texts[path] = text
    for path, text in texts.items():
        open(path, "w", encoding="utf-8", newline="").write(text)
        print(f"{path}: {len(EDITS[path])} edits")


if __name__ == "__main__":
    main()
