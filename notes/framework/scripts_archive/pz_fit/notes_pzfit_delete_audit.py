"""Plan Section 117, the audit of deleting a root from a curve fit's table (the user's question whether a large change
is intrinsic or the implementation's): what a deletion does to Eq. 449 (Eqs. 472 and 473), every row of six fits
deleted as the dialog does it, with the band's level kept and refined (Table 296, Figure 368;
pzfit_delete_audit.py, research_records/pz_fit/delete_audit.txt), the verdict and the options for the user; the
archive README's rows. Each edit of a shared file is a function of its text, so that commit_pzfit_delete_audit.py
applies the same edits to the committed versions; the working files get them right before the commit.

Run:  python notes_pzfit_delete_audit.py
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
FW = HERE.parents[1]
PLAN = FW / "framework_plan.md"
README = FW / "scripts_archive" / "README.md"
WIDTH = 120


def wrap(text, first="", cont=""):
    """Fill to WIDTH characters, never breaking inside inline math or code."""
    tokens, cur, math, code = [], "", False, False
    for c in text:
        if c == "`" and not math:
            code = not code
        elif c == "$" and not code:
            math = not math
        if c == " " and not math and not code:
            if cur:
                tokens.append(cur)
            cur = ""
        else:
            cur += c
    if cur:
        tokens.append(cur)
    lines, line, prefix = [], "", first
    for t in tokens:
        if not line:
            line = prefix + t
        elif len(line) + 1 + len(t) <= WIDTH:
            line += " " + t
        else:
            lines.append(line)
            prefix = cont
            line = prefix + t
    lines.append(line)
    return "\n".join(lines)


def bullets(items):
    return "\n".join(wrap(i, "- ", "  ") for i in items)


INTRO = (
    "The user asked: \"i feel it's suprising that deleting any pole/zero would cause significant change in the "
    "result, is it intriniscally not stable (need to delete a pair), or implementation issues?\". Both, in measured "
    "parts. A root inside the band or below it shapes the band, and a near-cancelling pole and zero must go together; "
    "but most of the jump that the dialog shows on deleting a root above the band is its own: it leaves the gain "
    "uncorrected for any root closer than ten times the band's top. This section derives what a deletion does, "
    "measures it on every row of six real fits, and sets out the changes for the user to choose from."
)

S1171_A = (
    "Deleting a pole $p$ from Eq. 449 with $K$ kept multiplies the response by the pole's own factor, which has two "
    "limits:"
)

EQ472 = "\n".join([
    "$$",
    "\\frac{H_\\mathrm{new}(f)}{H(f)} = jf - p \\;\\approx\\;",
    "\\begin{cases}",
    "-p, & \\lvert f \\rvert \\ll \\lvert p \\rvert, \\\\",
    "jf, & \\lvert f \\rvert \\gg \\lvert p \\rvert.",
    "\\end{cases} \\tag{472}",
    "$$",
])

S1171_B = [
    "Deleting a zero $z$ divides the response by $jf - z$ in the same way, and a pair's row multiplies or divides by "
    "the product of its two factors, $\\lvert p \\rvert^2$ in the first limit. With $f$ in hertz, as Eq. 449 has it, "
    "the first limit is the root's modulus itself.",
    "A root above the band acts in it as the constant $-p$: deleting it moves the level by $20 \\log_{10} \\lvert p "
    "\\rvert$ and nothing else to first order. The pole at $-258.9$ kHz of a live fit gives "
    "$20 \\log_{10} 258898 = 108.3$ dB. Eq. 464 divides that out, but only for a root beyond ten times the band's top "
    "(`deleteRoot` in `fra_fit.js`, its constant `FAR`).",
    "A root below the band acts in it as $jf$: a slope of 20 dB per decade and 90 degrees, which no constant undoes. "
    "In the band it is a root at 0 Hz.",
    "A root inside the band changes the level, the slope and the shape near its own frequency.",
]

S1171_C = (
    "A doublet, a pole $p$ and a zero $z$ close together, nearly cancels: $(jf - z)/(jf - p) = 1 + (p - z)/(jf - p)$, "
    "and $\\lvert jf - p \\rvert \\ge \\lvert \\mathrm{Re}\\,p \\rvert$ at every frequency, so deleting both changes "
    "the gain by at most"
)

EQ473 = "\n".join([
    "$$",
    "\\Delta L_\\mathrm{max} = 20 \\log_{10}\\!\\left(1 +",
    "\\frac{\\lvert p - z \\rvert}{\\lvert \\mathrm{Re}\\,p \\rvert}\\right)\\ \\mathrm{dB}, \\tag{473}",
    "$$",
])

S1171_D = (
    "twice that for a doublet of pairs. For the live fit's doublet at $p = -59.5429$ Hz and $z = -59.4952$ Hz, "
    "$\\lvert p - z \\rvert = 0.0476$ Hz, so $\\Delta L_\\mathrm{max} = 20 \\log_{10}(1 + 0.0476/59.5429) = 20 "
    "\\log_{10}(1.000800) = 0.0069$ dB, the change measured below. Deleting one member alone instead leaves the other's "
    "factor, Eq. 472, as large a change as any root in the band."
)

S1172_PARA = (
    "`scripts_archive/pz_fit/pzfit_delete_audit.py` deletes each row of six fits in turn: response A's fit of Section "
    "111.3 and five live fits of the E2x2's analog loop of Section 111.16, from 4 to 27 rows "
    "(`research_records/pz_fit/delete_audit.txt` lists every row). For each it measures, over the fit's own region, "
    "the largest change of the gain and of the phase against the fit: as the dialog deletes the row; with the band's "
    "level kept instead, the real constant that best keeps the gain in dB (its sign the one that keeps the phase "
    "nearest), which leaves the change of shape alone; and after the dialog's Refine, the remaining roots fitted again "
    "by the gateway's own code, its $\\chi^2_\\nu$ against the fit's and its model against the data. Then it deletes "
    "each doublet's pole and zero together. Table 296 gives one row of each kind, and Figure 368 shows four of them "
    "across the band."
)

TABLE296 = "\n".join([
    wrap("*Table 296. A row deleted from a fit's table: as the dialog deletes it, with the band's level kept, and "
         "refined; each change the largest over the fit's region, of the gain in dB and the phase in degrees. "
         "\"Top\" is the region's top; m_ names the live fits of Section 111.16.*"),
    "",
    "| Row deleted | Fit, where the root lies | As the dialog deletes it | Level kept | Refined: $\\chi^2_\\nu$ "
    "(the fit's), against the data |",
    "|---|---|---|---|---|",
    "| Pole at +321.4 kHz, right half-plane | m_max_50k_fl3, 6.6 times the top | 110 dB, 180° | 0.093 dB, 8.6° | "
    "0.946 (0.958); 0.014 dB, 0.10° |",
    "| Pole pair at $-38.3 \\pm 83.3j$ kHz | m_max_50k_fl3, 1.9 times the top | 198 dB, 31.5° | 1.38 dB, 31.5° | 49.5 "
    "(0.958); 0.21 dB, 1.5° |",
    "| Pole at $-258.9$ kHz | m_max_50k, 5.3 times the top | 108 dB, 10.6° | 0.14 dB, 10.6° | 9.95 (1.11); 0.0030 "
    "dB, 0.050° |",
    "| Zero at +1.48 MHz | m_max_50k_fl2, 30.6 times the top | 0.0046 dB, 1.9° (Eq. 464; 123 dB without) | "
    "0.0044 dB, 1.9° | 0.066 (0.067); 0.017 dB, 0.67° |",
    "| High-pass pole at $-1.669$ Hz | m_max_50k, in the band | 93.7 dB, 90° | 46.4 dB, 90° | $3.5 \\times 10^{4}$ "
    "(1.11); 5.7 dB, 21° |",
    "| One of four zeros fixed at 0 Hz | m_fixed_4_0o4_1k_fl3, below | 59.8 dB, 90° | 35.7 dB, 90° | "
    "$1.1 \\times 10^{6}$ (1.13); 138 dB, 90° |",
    "| Zero at +0.083 Hz | A, below | 86 dB, 90° | 30 dB, 90° | 4389 (0.829); 20.7 dB, 177° |",
    "| Pole pair at $-100 \\pm 994.8j$ Hz | A, in the band | 172 dB, 179° | 42.3 dB, 179° | 8122 (0.829); 46.3 dB, "
    "79° |",
    "| Pole at $-59.54$ Hz, one member of a doublet | m_max_50k, in the band | 93.7 dB, 89.9° | 39.6 dB, 89.9° | "
    "$5.7 \\times 10^{5}$ (1.11); 6.2 dB, 34° |",
    "| That doublet, pole and zero at $-59.50$ Hz together | m_max_50k, in the band | 0.0070 dB, 0.023° | "
    "0.0043 dB, 0.023° | 3.89 (1.11); 0.0096 dB, 0.083° |",
    "| A doublet of pairs, $-5080 \\pm 5249j$ and $-5094 \\pm 5255j$ Hz together | m_max_50k, in the band | 0.035 dB, "
    "0.16° | 0.028 dB, 0.16° | 2006 (1.11); 0.021 dB, 0.049° |",
])

FIG368 = "\n".join([
    "![Figure 368](figures/framework_pzfit_delete.png)",
    "",
    wrap("*Figure 368. The change of the gain across the region when one row is deleted from the live fit of the E2x2's "
         "loop with 14 pole rows and 13 zero rows (Section 111.16): the pole at $-258.9$ kHz as the dialog deletes it "
         "(dashed) and with the band's level kept; the high-pass pole at $-1.669$ Hz and the pole at $-59.54$ Hz, one "
         "member of a doublet, each with the level kept; and that doublet's pole and zero deleted together "
         "(`scripts_archive/pz_fit/fig_pzfit_delete.py`).*"),
])

S1173_ITEMS = [
    "The implementation's part, the bulk of the jumps above the band. Eq. 464 corrects the gain only for a root beyond "
    "ten times the band's top. Four of the five live fits of the loop hold two or three rows between the top and ten "
    "times it: the converters' edge and the right-half-plane roots that shape its phase. The dialog deletes them with "
    "$K$ kept, and the band jumps by 98 to 206 dB, while their shape changes by 0.09 to 9.3 dB once the level is kept, "
    "and Refine "
    "recovers the fit, for the pole at +321.4 kHz to a $\\chi^2_\\nu$ of 0.946 against the fit's 0.958.",
    "The implementation's part in the table: it greys a root far below the band as far, as it greys one far above, "
    "although only the second is nearly free to delete. A root below the band acts in it as a root at 0 Hz; A's zero "
    "at 0.083 Hz is greyed, and deleting it changes the band by 86 dB, 30 dB with the level kept.",
    "The implementation's part in the actions: no action deletes a doublet as one, so its two members must be deleted "
    "one after the other, the first leaving a change as large as any in the band. In the gateway, Fixed Order with "
    "Cancel pairs removes such pairs and fits again (Section 111.15).",
    "Intrinsic: a root in the band or below it shapes the band. No constant undoes its deletion (28 to 127 dB and 90° "
    "with the level kept), and Refine cannot make up for it where the data need it ($\\chi^2_\\nu$ from 700 to "
    "$2 \\times 10^{10}$): every high-pass pole of the loop, the zeros at 0 Hz and A's roots.",
    "Intrinsic, and the user's guess: a doublet must go as a pair. Each member alone changes the band by 94 to 187 dB, "
    "6 to 44 dB with the level kept; the two together by 0.003 to 0.037 dB (Eq. 473). Refined, the fit stays within "
    "0.021 dB of the data. Its $\\chi^2_\\nu$ rises from 1.11 to 3.9 to 5.5 for the real doublets and to 188 to 3972 "
    "for the doublets of pairs, as with the floor at 0 the doublets fit the converters' ripple of about 0.01 dB against "
    "a smaller noise (Section 111.16); the Max Order fit with the floor at 0 holds eight of them.",
    "Nothing wrong was found in Eq. 464's signs: a real right-half-plane root gets a negative factor, as $-p$ requires, "
    "and a pair $\\lvert p \\rvert^2$. The normalization of Section 115 plays no part: a deletion keeps a table's "
    "`shown_db` and `relative_to`, and the overlay follows them.",
]

S1174_INTRO = (
    "The cases for the user, each with what it does and what can follow; none is built. They concern the dialog only; "
    "the gateway's fit is not changed."
)

S1174_ITEMS = [
    "O1, the level kept for every deletion: Delete multiplies $K$ by the real constant that keeps the band's gain best "
    "(least squares in dB over the region, the sign that keeps the phase nearest), for every row, so that Eq. 464 "
    "becomes its limit far above the band. The table's line then says how much the shape changed, as \"the band's "
    "shape changes by at most 0.093 dB and 8.6°\". A root above the band then deletes as Table 296's level column "
    "shows; a root in the band still changes the band, now with its level kept; $K$ stops meaning \"as fitted\" after "
    "any deletion, as it already does beyond ten times the top.",
    "O2, the level kept at one frequency: as O1, but keeping the gain at the region's geometric centre only. Simpler to "
    "say; for a root near that frequency the rest of the band moves more than with O1.",
    "O3, greying: only a root far above the band is greyed; a root far below gets a title saying that in the band it "
    "acts as a root at 0 Hz, and is drawn as the roots in the band are.",
    "O4, doublets: a row whose root has a partner of the other kind within 1 % (as $\\lvert p - z \\rvert / \\lvert p "
    "\\rvert$) gets the button Delete both beside Delete, which deletes the two with the level kept and says by how "
    "much the band changed (Eq. 473 bounds it). A single Delete stays possible.",
    "O5, Refine after a deletion: the dialog refines at once after Delete. One click less, but the user no longer sees "
    "what the deletion alone did.",
]

S1174_END = (
    "The suggestion is O1, O3 and O4, with Refine left to the user: the deletion then shows the root's true weight "
    "in the band, the table no longer hides the roots that act as 0 Hz, and a doublet goes in one step."
)


def section117():
    parts = [
        "## 117. Deleting a root from a curve fit's table: what is intrinsic and what the dialog adds",
        wrap(INTRO),
        "### 117.1 A deleted root leaves its own factor, a constant above the band and a slope below it",
        wrap(S1171_A),
        EQ472,
        bullets(S1171_B),
        wrap(S1171_C),
        EQ473,
        wrap(S1171_D),
        "### 117.2 Every row of six fits deleted as the dialog does it, with the level kept, and refined",
        wrap(S1172_PARA),
        TABLE296,
        FIG368,
        "### 117.3 Most of the jump above the band is the dialog's; in the band and for a doublet's single member it "
        "is intrinsic",
        bullets(S1173_ITEMS),
        "### 117.4 What could change",
        wrap(S1174_INTRO),
        bullets(S1174_ITEMS),
        wrap(S1174_END),
    ]
    return "\n\n".join(parts)


def edit_plan(text):
    for item in ("\n## 117.", "\\tag{472}", "\\tag{473}", "*Table 296.", "*Figure 368."):
        assert item not in text, item
    return text.rstrip("\n") + "\n\n" + section117() + "\n"


ROWS = [
    ("`pz_fit/pzfit_delete_audit.py`",
     "Plan Section 117: each row of response A's fit and of five live fits of the E2x2's loop deleted in turn, as the "
     "dialog deletes it, with the band's level kept and refined by `pzfit_check --reply`, then each doublet deleted "
     "as a pair; the largest change of gain and phase over the region, chi2/nu and the refined model against the "
     "data. Arguments: the `pzfit_check` program and the output text; the live fits' requests and replies from the "
     "ignored `research_records/pz_fit/local/`.", "Check"),
    ("`pz_fit/fig_pzfit_delete.py`",
     "Plan Figure 368: the change of the gain across the region when one row is deleted from the live fit with 14 pole "
     "rows and 13 zero rows, as the dialog deletes it and with the level kept, and a doublet deleted alone and as a "
     "pair; the PDF to the ignored `research_records/pz_fit/local/`.", "Plan"),
    ("`pz_fit/notes_pzfit_delete_audit.py`",
     "Plan Section 117 (Eqs. 472 and 473, Table 296, Figure 368) and these rows; each edit a function of the text, which "
     "the commit applies to the committed versions.", "Historical"),
    ("`pz_fit/commit_pzfit_delete_audit.py`",
     "The commit of the audit, its scripts, record and figure through a temporary index; the plan and this README as "
     "their committed versions with these edits alone.", "Historical"),
]


def edit_readme(text):
    lines = text.split("\n")
    at = [i for i, ln in enumerate(lines) if ln.startswith("| `pz_fit/commit_pzfit_relative.py` |")]
    assert len(at) == 1 and not any(ln.startswith("| " + ROWS[0][0]) for ln in lines)
    lines[at[0] + 1:at[0] + 1] = [f"| {a} | {b} | {c} |" for a, b, c in ROWS]
    return "\n".join(lines)


def edited(path, fn):
    raw = path.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    new = fn(raw.replace("\r\n", "\n"))
    return (new.replace("\n", "\r\n") if crlf else new).encode("utf-8")


def main():
    out = {path: edited(path, fn) for path, fn in ((PLAN, edit_plan), (README, edit_readme))}
    for path, data in out.items():
        path.write_bytes(data)
    text = PLAN.read_bytes().decode("utf-8").replace("\r\n", "\n")
    sec = text[text.index("\n## 117."):]
    over = [ln for ln in sec.split("\n") if len(ln) > WIDTH and not ln.startswith("|")]
    print(f"Section 117 placed and the README rows written; lines over {WIDTH} outside tables: {len(over)}")
    for ln in over:
        print("  " + ln)


if __name__ == "__main__":
    main()
