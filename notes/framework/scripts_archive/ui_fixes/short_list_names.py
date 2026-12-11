"""Shorter names for the options that a closed list cut in the 150 px form columns (ui_audit.md, SWP-14, SHR-4, MAIN-17b;
the user chose shorter names over wider columns). Measured with ui_fixes/select_fit.py: the main page's averaging modes
(132 to 182 px of text in 128 px of room), the Lock-in fast demodulator's filter (149 px) and the Units lists' sound
pressure (132 px), which a calibration adds. The new names measure 84 to 113 px there; each shortened option keeps its
full meaning as its title. The Units list's fixed width follows its new longest option, "Pascals (dB SPL, Pa)" at 8.57 em
of text in Segoe UI and Selawik alike (fontTools): 8.57 x 1.06 (Noto Sans) + 1.9 em of arrow and padding is 11 em.
Each edit is an exact text replacement in the file's own line endings. Run from the repository root:

    python notes/framework/scripts_archive/ui_fixes/short_list_names.py
"""
import sys

EDITS = {
    "frontend/web/index.html": [
        ('<option value="linear:count">Linear, number of FFT frames</option>',
         '<option value="linear:count" title="Linear, over a number of FFT frames">Linear, FFT frames</option>'),
        ('<option value="exponential:count">Exponential, time constant in FFT frames</option>',
         '<option value="exponential:count" title="Exponential, with a time constant in FFT frames">Exponential, FFT frames'
         '</option>'),
        ('<option value="exponential:seconds">Exponential, time constant in seconds</option>',
         '<option value="exponential:seconds" title="Exponential, with a time constant in seconds">Exponential, seconds'
         '</option>'),
    ],
    "frontend/web/lockin.html": [
        ('<option value="1">one section</option><option value="2">one-period mean and one section</option>',
         '<option value="1">One section</option><option value="2" title="A mean over one period of the demodulation '
         'frequency, then one section">Period mean, one section</option>'),
    ],
    "frontend/web/units.js": [
        ('spl: {label: "Sound pressure (dB SPL, Pa)",', 'spl: {label: "Pascals (dB SPL, Pa)",'),
        ('    // The list\'s width, fixed in em so that it does not change when "Sound pressure (dB SPL, Pa)" is offered or goes\n'
         '    // (ui_audit.md, SHR-4): 15 em at the list\'s own type size holds that longest option with the list\'s arrow and\n'
         '    // padding in Segoe UI (171 px of text at 14 px) and in a font up to about 6 % wider (Selawik, Noto Sans). In a\n'
         '    // form\'s column narrower than that (the .form grids\' 150 px) the column decides (max-width), as it did before.\n'
         '    const LIST_WIDTH = "15em";\n',
         '    // The list\'s width, fixed in em so that it does not change when "Pascals (dB SPL, Pa)" is offered or goes\n'
         '    // (ui_audit.md, SHR-4): 11 em at the list\'s own type size holds that longest option (8.57 em of text in Segoe UI\n'
         '    // and Selawik) with the list\'s arrow and padding (about 1.9 em) in a font up to about 6 % wider (Noto Sans). In a\n'
         '    // form\'s column narrower than that (the .form grids\' 150 px) the column decides (max-width); every option fits\n'
         '    // there since the shorter names (ui_fixes/select_fit.py measures them).\n'
         '    const LIST_WIDTH = "11em";\n'),
    ],
    "frontend/web/meters.html": [
        ('/* The Units list as wide as its longest option, "Sound pressure (dB SPL, Pa)" (12.3 em of text in Segoe UI and\n'
         '   Selawik, with the list\'s arrow and padding; about 6 % more in Noto Sans), whatever the options offered now, so that a\n'
         '   calibration adding an option does not move the toolbar (ui_audit.md, MTR-7). */\n'
         '#mt-units { width: 15em; }\n',
         '/* The Units list as wide as its longest option, "Pascals (dB SPL, Pa)" (8.57 em of text in Segoe UI and Selawik,\n'
         '   with the list\'s arrow and padding; about 6 % more in Noto Sans), whatever the options offered now, so that a\n'
         '   calibration adding an option does not move the toolbar (ui_audit.md, MTR-7). */\n'
         '#mt-units { width: 11em; }\n'),
    ],
    "frontend/checks/meters_page_check.js": [
        ('    // MTR-7: the Units list\'s width holds its longest option. "Sound pressure (dB SPL, Pa)" measures 12.29 em of text\n',
         '    // MTR-7: the Units list\'s width holds its longest option. "Pascals (dB SPL, Pa)" measures 8.565 em of text\n'),
        ('    check("MTR-7: the Units list has a fixed width in em (em)", w ? parseFloat(w[1]) : NaN, 15, 0);\n'
         '    check("MTR-7: it holds the longest option in Noto Sans with the list\'s own parts (em, 12.29 x 1.06 + 1.9 <= width)",\n'
         '          Math.min(12.29 * 1.06 + 1.9, w ? parseFloat(w[1]) : 0), 12.29 * 1.06 + 1.9, 1e-9);\n',
         '    check("MTR-7: the Units list has a fixed width in em (em)", w ? parseFloat(w[1]) : NaN, 11, 0);\n'
         '    check("MTR-7: it holds the longest option in Noto Sans with the list\'s own parts (em, 8.565 x 1.06 + 1.9 <= width)",\n'
         '          Math.min(8.565 * 1.06 + 1.9, w ? parseFloat(w[1]) : 0), 8.565 * 1.06 + 1.9, 1e-9);\n'),
    ],
    "frontend/checks/calibration_page_check.js": [
        ('    check(`SHR-4: the Units list\'s width (${sel.style.width}, at most ${sel.style.maxWidth}) stays as "Sound pressure ` +\n'
         '          `(dB SPL, Pa)" is offered (${sel.options.length} options) (1 = 15em, 100%)`,\n'
         '          sel.style.width === "15em" && before === "15em" && sel.style.maxWidth === "100%" && sel.options.length === 4 ? 1 : 0,\n',
         '    check(`SHR-4: the Units list\'s width (${sel.style.width}, at most ${sel.style.maxWidth}) stays as "Pascals ` +\n'
         '          `(dB SPL, Pa)" is offered (${sel.options.length} options) (1 = 11em, 100%)`,\n'
         '          sel.style.width === "11em" && before === "11em" && sel.style.maxWidth === "100%" && sel.options.length === 4 ? 1 : 0,\n'),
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
                sys.exit(f"{path}: {text.count(old)} matches of {old[:70]!r}; nothing written")
            text = text.replace(old, new)
        texts[path] = text
    for path, text in texts.items():
        open(path, "w", encoding="utf-8", newline="").write(text)
        print(f"{path}: {len(EDITS[path])} edits")


if __name__ == "__main__":
    main()
