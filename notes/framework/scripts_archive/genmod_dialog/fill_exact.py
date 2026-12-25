"""The modulation dialog filled exactly (interfaces.md, Section 42.4): the own oscillator's frequency and phase were
filled through the page's display rounding, four significant digits, so that a row modulated at 10 007 Hz reopened as
10 010 Hz and Apply sent that back. They are now filled as the numbers' shortest exact text, as the band already was.
Edits genmod.js, its page check (a frequency of 10 007 Hz and a phase of 12.3456 degrees filled and sent back exactly),
interfaces.md Section 42.4 and the archive index, each from HEAD's text: a file whose working copy differs from HEAD
is not touched and the script stops, so that a peer's uncommitted edit is never overwritten. The new texts are
written to the working files (CRLF where the working file had it). Run from the repository root.
"""
import subprocess
import sys
from pathlib import Path

EDITS = {
    "frontend/web/genmod.js": [
        ('        p.freqF.control.value = v && v.freq > 0 ? fmt(v.freq) : (p.key === "am" ? "10" : "5");\n'
         '        p.phaseF.control.value = v && Number.isFinite(v.phase_deg) ? fmt(v.phase_deg) : "0";\n',
         '        // the frequency and the phase exactly as set: a rounded text, fmt\'s four digits, would be sent back by\n'
         '        // Apply (10 007 Hz as 10 010 Hz)\n'
         '        p.freqF.control.value = v && v.freq > 0 ? String(v.freq) : (p.key === "am" ? "10" : "5");\n'
         '        p.phaseF.control.value = v && Number.isFinite(v.phase_deg) ? String(v.phase_deg) : "0";\n'),
    ],
    "frontend/checks/generator_page_check.js": [
        ('    fire(btn("Close"), "click");\n'
         '    deliver(withMod({source2: set3}));\n'
         '\n'
         '    // Escape, and a row that goes\n',
         '    fire(btn("Close"), "click");\n'
         '    // the own oscillator\'s frequency and phase filled exactly, and sent back so by Apply (not 10010 Hz, 12.35 deg)\n'
         '    deliver(withMod({source2: {am: Object.assign(own("am", 0.3, 10007), {phase_deg: 12.3456}), angle: offPart,\n'
         '                               in_engine: true, held_by_sweep: false, warning: "", top_hz: null}}));\n'
         '    fire(mb("Source 3"), "click");\n'
         '    check("AM by the own sine of 10007 Hz at 12.3456 degrees: the fields show 10007 and 12.3456 (1 = yes)",\n'
         '          P.am.freqF.control.value === "10007" && P.am.phaseF.control.value === "12.3456" ? 1 : 0, 1, 0);\n'
         '    fire(btn("Apply"), "click");\n'
         '    gmsg = last("genmod");\n'
         '    check("  Apply without a change sends them back exactly (1 = yes)",\n'
         '          gmsg.am.freq === 10007 && gmsg.am.phase_deg === 12.3456 ? 1 : 0, 1, 0);\n'
         '    fire(btn("Close"), "click");\n'
         '    deliver(withMod({source2: set3}));\n'
         '\n'
         '    // Escape, and a row that goes\n'),
    ],
    "notes/framework/interfaces.md": [
        ("with both parts; Off switches both off. The fields are filled when the dialog opens and are not overwritten while it is\n"
         "open. Under the parts, a line for the reply (a refusal in the error colour, a reservation in the caution colour, a plain\n"
         "confirmation not shown; a page's own \"Not sent: ...\" for a field that is not a number) and a line for the warnings, each\n"
         "keeping its room when empty. Information icons explain the modulation, the modulating signals, the band and the units.\n",
         "with both parts; Off switches both off. The fields are filled when the dialog opens, the own oscillator's frequency\n"
         "and phase and the band exactly as set (a text rounded for display would be sent back by Apply), and are not\n"
         "overwritten while it is open. Under the parts, a line for the reply (a refusal in the error colour, a reservation in\n"
         "the caution colour, a plain confirmation not shown; a page's own \"Not sent: ...\" for a field that is not a number)\n"
         "and a line for the warnings, each keeping its room when empty. Information icons explain the modulation, the modulating\n"
         "signals, the band and the units.\n"),
    ],
    "notes/framework/scripts_archive/README.md": [
        ("## Amplitude modulation of a wave folding back (`am_fold/`, plan Section 129)\n",
         "## The modulation dialog filled exactly (`genmod_dialog/`, interfaces.md Section 42.4)\n"
         "\n"
         "| Script | What it did | Status |\n"
         "|---|---|---|\n"
         "| `genmod_dialog/fill_exact.py` | The own oscillator's frequency and phase filled as exact text, not through the "
         "display's four digits; its page check; interfaces.md Section 42.4 and this row, each from HEAD's text. Run from "
         "the repository root. | Historical |\n"
         "\n"
         "## Amplitude modulation of a wave folding back (`am_fold/`, plan Section 129)\n"),
    ],
}


def head_text(path):
    out = subprocess.run(["git", "--no-optional-locks", "show", f"HEAD:{path}"], capture_output=True, check=True)
    return out.stdout.decode("utf-8").replace("\r\n", "\n")


def main():
    new = {}
    for path, edits in EDITS.items():
        text = head_text(path)
        work = Path(path).read_bytes()
        if b"\x00" in work or work.decode("utf-8").replace("\r\n", "\n") != text:
            sys.exit(f"{path}: the working file differs from HEAD (a peer's edit?); nothing written")
        for old, rep in edits:
            n = text.count(old)
            if n != 1:
                sys.exit(f"{path}: {n} matches for {old[:70]!r}; nothing written")
            text = text.replace(old, rep)
        new[path] = (text, b"\r\n" in work)
    for path, (text, crlf) in new.items():
        Path(path).write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
        print("written", path)


if __name__ == "__main__":
    main()
