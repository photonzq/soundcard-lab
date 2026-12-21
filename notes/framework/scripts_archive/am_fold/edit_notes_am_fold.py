"""Applies the as-built text of the fix for amplitude modulation of a wave folding back (framework_plan.md, Section 129)
to interfaces.md, Section 42 and the message table, and to preset_file_format.md, the generator section's
`modulation`. Each edit replaces text that must occur exactly once; the script stops before writing anything if one
does not. The paragraphs and list items an edit touched are then filled again to 120 characters, a $...$ or `...`
span never split; tables are left as they are. Line endings are kept as each file has them.

    python edit_notes_am_fold.py <notes/framework folder>
"""
import sys
from pathlib import Path

EDITS = {
    "interfaces.md": [
        # the message table
        ("with `am` and `angle`, each with `type`, `source`, `shape`, `depth`, `freq`, `phase_deg`, `row`, `input` and "
         "`ring`; or `action` `off`.",
         "with `am` and `angle`, each with `type`, `source`, `shape`, `depth`, `freq`, `phase_deg`, `row`, `input`, "
         "`ring` and `band_hz`; or `action` `off`."),
        # 42.1, the kinds
        ("needs a carrier phase: a tone, a wave (square, triangle or sawtooth, which plays from its harmonics while its row's\n"
         "angle part is on, as a filtered wave does, Section 25.2) or a table played as one cycle;",
         "needs a carrier phase: a tone, a wave (square, triangle or sawtooth, which plays from its harmonics while its row's\n"
         "angle part is on, as a filtered wave does, Section 25.2, and while its amplitude part is on with a known band, below)\n"
         "or a table played as one cycle;"),
        # 42.1, the own oscillator's band
        ("   gives (the gateway sends $0.45\\,f_s - f_c$ for a row with a carrier $f_c$ and $0.45\\,f_s$ otherwise; the fundamental\n"
         "   is always kept):",
         "   gives (the gateway sends $0.45\\,f_s - f_c$ for a row with a carrier $f_c$ and $0.45\\,f_s$ otherwise, and for a\n"
         "   triangle, square or sawtooth in the amplitude part of a row that plays a wave or a table as one cycle half of\n"
         "   $0.45\\,f_s$, at most $0.45\\,f_s - f_c$; the fundamental is always kept):"),
        # 42.1, room for the sidebands, after the paragraph on frequency modulation
        ("signal becomes a constant frequency offset.\n\n**Changes.**",
         "signal becomes a constant frequency offset.\n\n"
         "**Room for the sidebands.** Under amplitude modulation a wave, or a table played as one cycle, plays from its\n"
         "harmonics (Section 25.2's harmonic mode), those above the fundamental below $0.45\\,f_s - B_m$ and faded by a raised\n"
         "cosine from $0.40\\,f_s - B_m$, so that the product's lines stay below $0.45\\,f_s$ and none folds back about $f_s/2$\n"
         "(framework_plan.md, Eq. 497 and Section 129). $B_m$ is the amplitude part's top line: $f_m$ for an own sine; for an\n"
         "own triangle, square or sawtooth its highest harmonic $K f_m$ when it plays as its series, or its band when the edge\n"
         "kernel band-limits it, its lines then falling to $-140$ dB by 1.107 times the band, still below $f_s/2$ beside the\n"
         "wave; for another row or an input the band the user states, which the engine cannot check (0: none stated, and the\n"
         "wave makes no room). The fundamental is always kept. While a setting fades in, $B_m$ is the larger of the two\n"
         "settings', so the harmonics kept change at the fade's start and end, as they do with the deviation under phase\n"
         "modulation. Other carriers whose lines reach high, periodic noise, a multitone and white noise, play as before (the\n"
         "user's choice).\n\n"
         "**Changes.**"),
        # 42.2, code 88
        ("phase at output frame 0 (rad) and band (Hz; 0: $0.45\\,f_s$), each of the last three for an own oscillator only;",
         "phase at output frame 0 (rad) and band (Hz; for an own oscillator 0 gives $0.45\\,f_s$; for the amplitude part by "
         "another row or an input, the band the user states, 0 for none), the frequency and the phase for an own oscillator "
         "only, the angle part's band too;"),
        ("| Sets the row's modulation; both parts off switch it off. Refused",
         "| Sets the row's modulation; both parts off switch it off. A wave in the row plays from its harmonics while the "
         "angle part is on, or the amplitude part with a known band (an own oscillator, or a stated band). Refused"),
        # 42.3, the message
        ("`sawtooth`), `depth` ($m$ as a fraction, $\\beta$ in rad or $\\Delta f$ in Hz; per FS for a row or an input), `freq` (Hz),\n"
         "`phase_deg` (the own oscillator's phase at output frame 0), `row` (the modulating row's slot), `input` (from 1) and\n"
         "`ring` (`filtered` or `raw`); a part left out is off.",
         "`sawtooth`), `depth` ($m$ as a fraction, $\\beta$ in rad or $\\Delta f$ in Hz; per FS for a row or an input), `freq` (Hz),\n"
         "`phase_deg` (the own oscillator's phase at output frame 0), `row` (the modulating row's slot), `input` (from 1),\n"
         "`ring` (`filtered` or `raw`) and, for the amplitude part by `row` or `input`, `band_hz` (the modulating signal's\n"
         "band in Hz as the user states it; 0 or absent: not stated); a part left out is off."),
        # 42.3, what the gateway checks
        ("an input channel lies within the input stream's channels; the rows' settings take one another in no loop.",
         "an input channel lies within the input stream's channels; the amplitude part's `band_hz` is a number 0 or more;\n"
         "the rows' settings take one another in no loop."),
        # 42.3, the command
        ("(a tone's frequency, a wave's, or a table's played as one cycle), $0.45\\,f_s$ otherwise. It sends a row's setting again",
         "(a tone's frequency, a wave's, or a table's played as one cycle), $0.45\\,f_s$ otherwise. On a row that plays a wave or\n"
         "a table as one cycle, a triangle, square or sawtooth in the amplitude part takes half of $0.45\\,f_s$, at most\n"
         "$0.45\\,f_s - f_c$, and the engine keeps the wave's harmonics below $0.45\\,f_s$ less that part's top line (the user's\n"
         "choice, framework_plan.md, Section 129). For the amplitude part by another row or an input it sends `band_hz`, at\n"
         "most $0.45\\,f_s$, or half of $0.45\\,f_s$ when none is stated. It sends a row's setting again"),
        # 42.3, the band rule
        ("**The band rule** warns and plays (the user's choice, framework_plan.md, Table 235): for a row with a carrier and only\n"
         "own oscillators, the gateway finds the highest line at or above $-140$ dBc of the carrier: for the amplitude part, the\n"
         "sidebands of the series' harmonics, $\\lvert b_k\\rvert m/2$;",
         "**The band rule** warns and plays (the user's choice, framework_plan.md, Table 235): for a row with a carrier whose\n"
         "parts that are on take the own oscillator, or, for the amplitude part, another row or an input with a stated band,\n"
         "the gateway finds the highest line at or above $-140$ dBc of the carrier about its fundamental (the harmonics of a wave, or of a\n"
         "table played as one cycle, stay below $0.45\\,f_s$ less the amplitude part's top line in the engine, Eq. 497): for\n"
         "the amplitude part, the sidebands of the series' harmonics in the band the command gives, $\\lvert b_k\\rvert m/2$,\n"
         "or the stated band of another row or an input;"),
        # 42.3, the state
        ("`top_hz` (the highest line checked, or null where the gateway cannot check: a row or an input as the signal).",
         "`top_hz` (the highest line checked, or null where the gateway cannot check: a row or an input as the angle part's\n"
         "signal, or as the amplitude part's without a stated band)."),
        # 42.3, presets
        ("name, each `{am, angle}` with the message's fields and the modulating row named as the page names it.",
         "name, each `{am, angle}` with the message's fields, `band_hz` included, and the modulating row named as the page\n"
         "names it."),
        # 42.4, the dialog
        ("but this one and the FRA stimulus); for an input the Input and its Signal (filtered or raw); and the depth",
         "but this one and the FRA stimulus); for an input the Input and its Signal (filtered or raw); for another row or an\n"
         "input in the amplitude part, Band (Hz), the signal's band as the user knows it, empty for none stated (its\n"
         "placeholder says that half of $0.45\\,f_s$ is then taken), filled exactly as stated; and the depth"),
        ("Information icons explain the modulation, the\nmodulating signals and the units.",
         "Information icons explain the modulation, the\nmodulating signals, the band and the units."),
        # 42.5, checks
        ("input through the pass block; the modulators' references through the command queue; FM of a sawtooth from its\n"
         "harmonics without an alias. `gateway/checks/genmod_check`: the parts read and refused, the checks of a setting, loops,\n"
         "code 88's arguments and packing, the band rule's highest line against the plan's Table 229, and the message through\n"
         "`gw_handle`.",
         "input through the pass block; the modulators' references through the command queue; FM of a sawtooth from its\n"
         "harmonics without an alias; AM by a square whose edges fall on frames; AM of a square played from its harmonics\n"
         "(framework_plan.md, Section 129): each modulator's top line, the stated band kept for the amplitude part alone, AM\n"
         "by the own sine line by line with nothing else above $-140$ dBc, AM by the own square (by the series and by the\n"
         "kernel) and by another row with a stated band without a line off the products' grid, and no room made without a\n"
         "stated band. `gateway/checks/genmod_check`: the parts read and refused, the checks of a setting, loops, code 88's\n"
         "arguments and packing, the bands on a wave's row and the stated band, the band rule's highest line against the\n"
         "plan's Table 229, on a wave's row and with a stated band, and the message through `gw_handle` with the state's\n"
         "`band_hz`."),
        ("`frontend/checks/generator_page_check.js`: the boxes, the dialog's fields, units and messages, the replies and\n"
         "warnings,",
         "`frontend/checks/generator_page_check.js`: the boxes, the dialog's fields (the Band field among them), units and\n"
         "messages, the replies and warnings,"),
    ],
    "preset_file_format.md": [
        ("`row` (the modulating row, by name), `input` (from 1) and `ring`; a part left out is off,",
         "`row` (the modulating row, by name), `input` (from 1), `ring` and `band_hz` (the stated band of another row or an "
         "input in the amplitude part, Hz; 0 or absent: none stated, framework_plan.md, Section 129); a part left out is off,"),
    ],
}


def tokens(text):
    """Words of a paragraph, a $...$ span or a `...` span kept whole with what touches it."""
    out, cur, math, code = [], "", False, False
    for ch in text:
        if ch == "`" and not math:
            code = not code
        elif ch == "$" and not code:
            math = not math
        if ch == " " and not math and not code:
            if cur:
                out.append(cur)
            cur = ""
        else:
            cur += ch
    if cur:
        out.append(cur)
    return out


def fill(first, rest, words, width=120):
    lines, line, empty = [], first, True  # empty: no word on the line yet
    for w in words:
        cand = line + w if empty else line + " " + w
        if len(cand) > width and not empty:
            lines.append(line)
            line = rest + w
        else:
            line = cand
        empty = False
    lines.append(line)
    return lines


def reflow(text, marks):
    """Reflows to 120 characters each paragraph or list item that holds one of the marks; tables are left alone."""
    import re
    lines = text.split("\n")
    out, i = [], 0
    while i < len(lines):
        if not lines[i].strip() or lines[i].startswith("|") or lines[i].startswith("#") or lines[i].startswith("!"):
            out.append(lines[i])
            i += 1
            continue
        j = i + 1  # an item: up to a blank line, a table, or the next list item
        while j < len(lines) and lines[j].strip() and not lines[j].startswith("|") and \
                not re.match(r"^(\d+\.|-) ", lines[j]):
            j += 1
        block = lines[i:j]
        joined = " ".join(x.strip() for x in block)
        if any(m in joined for m in marks):
            m = re.match(r"^((\d+\.|-) )", block[0])
            first = m.group(1) if m else ""
            rest = " " * len(first) if m else ""
            out.extend(fill(first, rest, tokens(joined[len(first):].strip())))
        else:
            out.extend(block)
        i = j
    return "\n".join(out)


# A few words of each new text, by which the paragraphs to reflow are found.
def marks_of(edits):
    out = []
    for old, new in edits:
        words = new.replace("\n", " ").split()
        out.append(" ".join(words[-6:]))
    return out


def main():
    root = Path(sys.argv[1])
    out = {}
    for name, edits in EDITS.items():
        raw = (root / name).read_bytes().decode("utf-8")
        crlf = "\r\n" in raw
        text = raw.replace("\r\n", "\n")
        for old, new in edits:
            n = text.count(old)
            if n != 1:
                sys.exit(f"{name}: {n} matches for: {old[:80]!r}")
            text = text.replace(old, new)
        text = reflow(text, marks_of(edits))
        out[name] = text.replace("\n", "\r\n") if crlf else text
    for name, text in out.items():
        (root / name).write_bytes(text.encode("utf-8"))
        print(f"{name}: {len(EDITS[name])} edits")


if __name__ == "__main__":
    main()
