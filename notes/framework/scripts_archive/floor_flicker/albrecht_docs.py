"""framework_plan.md Section 63.8 (Albrecht's minimum-sidelobe 7-term window read from a scan that lost its minus
signs, with the derivation of his formulas and of his Table 2 from his Table 1), the 7-term passages of Sections 63.4
to 63.7 and Tables 123 and 124, the references [A13] and [A16]; interfaces.md's window code 8; the archive's rows; and
the code comments' page of Albrecht's statement on the zeros (Section 2, p. 3082). New paragraphs are wrapped by
windows_docs_wrap.fill. Run from the repository root; each anchor must occur exactly once, and the files keep their
CRLF line ends."""
import sys
from pathlib import Path

ROOT = Path.cwd()
sys.path.insert(0, str(Path(__file__).resolve().parent))
from windows_docs_wrap import fill  # noqa: E402

PLAN = "notes/framework/framework_plan.md"
IFACE = "notes/framework/interfaces.md"


def para(text):
    """One paragraph, written across source lines, filled to 120 characters (no break inside $...$)."""
    return "\n".join(fill(" ".join(text.split()))) + "\n"


S638 = ["### 63.8 Albrecht's minimum-sidelobe 7-term window, read from a scan that lost its minus signs\n"]
S638 += ["\n" + para(p) for p in [
    r"""The 7-term Blackman-Harris coefficients had been credited in the code to Albrecht's 2001 paper [A13], which was
not at hand; the user then supplied it. Its PDF is a scan that prints no minus signs: Eq. (1) reads "( 1)^p A_p",
Eq. (4) "j (1 cos(2πQ))" and "Q² p²", the abstract gives a peak sidelobe level "between 43 dB and 289 dB", and Table 2
prints sidelobe levels and gains as positive numbers. This section reads the paper's formulas with their signs derived
back, checks its tables against those formulas and against Albrecht's later catalog [A14], and shows that the engine's
7-term set is a different window.""",
    r"""Albrecht writes the window as $w(t) = \sum_{p=0}^{G} (-1)^p A_p \cos(2\pi p\,t/T_w)$ for $0 \le t \le T_w$
([A13], Eq. (1), p. 3081), with $G + 1$ terms: Section 63.1's cosine sum with $a_p = A_p$ and $K = G + 1$. Table 1
itself fixes the sign. Every $A_p$ there is positive, and $\sum_p A_p = 1$, Albrecht's normalisation ([A13], Section
3.2, after Eq. (19), p. 3083). With the alternating sign the window is $\sum_p A_p = 1$ at its centre $t = T_w/2$, where
$\cos(\pi p) = (-1)^p$, and $w(0) = \sum_p (-1)^p A_p = 6.33 \times 10^{-8}$ at its ends (Eq. (245)): a window. Without
the sign the same coefficients would give 1 at the ends and $6.33 \times 10^{-8}$ at the centre.""",
    r"""With $Q = f T_w$, the frequency in bins, and $u = t/T_w$, one term transforms as $\int_0^1 \cos(2\pi p u)\,
e^{-j2\pi Q u}\,du = \tfrac{1}{2}\sum_{\pm}\int_0^1 e^{-j2\pi(Q \mp p)u}\,du$. Each integral is $(1 - e^{-j2\pi(Q \mp
p)})/(j2\pi(Q \mp p))$, which equals $(1 - e^{-j2\pi Q})/(j2\pi(Q \mp p))$ for a whole $p$, and $\tfrac{1}{2}[1/(Q - p)
+ 1/(Q + p)] = Q/(Q^2 - p^2)$. With $(1 - e^{-j2\pi Q})/j = \sin(2\pi Q) - j[1 - \cos(2\pi Q)]$ the window's
transform is therefore $W(Q) = \frac{\sin(2\pi Q) - j[1 - \cos(2\pi Q)]}{2\pi}\sum_{p=0}^{G}(-1)^p A_p\frac{Q}{Q^2 -
p^2}$, which is [A13]'s Eq. (4), p. 3081, with its three minus signs. Since $\lvert\sin(2\pi Q) - j[1 - \cos(2\pi
Q)]\rvert = \sqrt{2 - 2\cos(2\pi Q)} = 2\lvert\sin(\pi Q)\rvert$, its magnitude is $\lvert W(Q)\rvert = \lvert
\frac{\sin(\pi Q)}{\pi}\sum_{p}(-1)^p A_p\frac{Q}{Q^2 - p^2}\rvert$, [A13]'s Eq. (6): $A_0$ times Eq. (250) with
$f = Q$ and $c_p = (-1)^p A_p/A_0$. As $Q \to 0$ the term $p = 0$, $A_0/Q$, gives $W(0) = A_0$, [A13]'s Eqs. (5) and
(7). The zeros lie at every whole $Q \ge G + 1$, where $\sin(\pi Q) = 0$ and no denominator vanishes ([A13], Section
2, p. 3082), so the main lobe's half width is $G + 1 = 7$ bins for the 7-term window.""",
    r"""Table 1 gives the 7-term window's coefficients as $A_0 = 2.712203605850388 \times 10^{-1}$, $A_1 =
4.334446123274422 \times 10^{-1}$, $A_2 = 2.180041228929303 \times 10^{-1}$, $A_3 = 6.578534329560609 \times
10^{-2}$, $A_4 = 1.076186730534183 \times 10^{-2}$, $A_5 = 7.700127105808265 \times 10^{-4}$ and $A_6 =
1.368088305992921 \times 10^{-5}$ ([A13], p. 3084), and Table 2 its parameters, which these formulas give back. The
coherent gain, the window's mean over the frame, is $A_0$, so $20\log_{10}0.2712203605850388 = -11.333554$ dB, printed
as 11.33355. Eq. (249) gives the noise bandwidth $(A_0^2 + \tfrac{1}{2}\sum_{p \ge 1}A_p^2)/A_0^2 = 2.6302513$ bins,
printed as 2.63025. The scallop loss, the fall of Eq. (250) half a bin from the peak, $-20\log_{10}(\lvert
W(\tfrac{1}{2})\rvert/A_0)$, is 0.4852272 dB, printed as 0.48523. The 3.0-dB and 6.0-dB bandwidths, twice the offsets
at which Eq. (250) has fallen by 3.0 and 6.0 dB, are 2.4782972 and 3.4909546 bins, printed as 2.47830 and 3.49095. The
highest sidelobe of Eq. (250) beyond the first zero at 7 bins is $-180.46808$ dB, at 11.483 bins, printed as 180.468.
Every printed value is reproduced to its last digit, which also confirms that the scan's digits were read right.""",
    r"""Albrecht's catalog [A14] gives the same window, w-06-00-18046 on its p. 161, to 22 digits, from $A_0 =
2.712203605850387605610 \times 10^{-1}$ on. Table 1's sixteen digits agree with it to a relative $8.7 \times 10^{-16}$
at most: the sixteenth digits differ by up to 5 units, as a computation in double precision and one in extended
precision do. The code stores the coefficients as Table 1 prints them.""",
    r"""The engine's 7-term Blackman-Harris set is a different window. Through the same formulas its highest sidelobe is
$-180.0488$ dB at 7.288 bins, its noise bandwidth 2.6319050 bins, its coherent gain $-11.338967$ dB, its scallop loss
0.4846128 dB, its 3.0-dB and 6.0-dB bandwidths 2.4798617 and 3.4931512 bins, and $w(0) = 5.91 \times 10^{-8}$.
Albrecht cites "the 7-term Blackman-Harris window" as his reference [3] (pp. 3081 and 3083, and Fig. 3), Solomon
[A16], and sets his windows against it. The engine's set is presumably Solomon's, whose paper was not read, and [D9]
remains its cited source.""",
    r"""The user chose to keep that set as code 4 and to add Albrecht's window as code 8, `albrecht7`, listed as
"Albrecht minimum sidelobe, 7 terms": after the 7-term Blackman-Harris window on the main page and in the Generator
page's preview, and after the 4-term window in the spectrogram's list. Its coefficients are stored as Table 1 prints
them, in the engine (`WIN_ALBRECHT7`, `kWindowKinds` = 9), the gateway, the client and `FftDialog.ENBW_BINS`
(2.6302513170971005 bins); Table 123 gives its row. `dsp_checks.cpp` holds its noise bandwidth to Table 2's, and
`processing_checks.py` its noise bandwidth, coherent gain, scallop loss and highest sidelobe, each to half a unit of the
last printed digit. `scripts_archive/floor_flicker/albrecht_check.py` repeats them with the catalog's digits; its
output is in `research_records/floor_flicker/albrecht_check_output.txt`."""]]
SECTION_638 = "".join(S638) + "\n"

OLD_634 = """Three of the sources could not be checked against their primary text. SciPy is the source of its flat top's numbers; its
docstring cites [A15], p. 70, which was not read. The 7-term coefficients are those of [D9], an FPGA project's README,
which prints them with their signs ($a_1 = -0.43329793923448$, ...) and gives "up to 180 dB side lobe level" without
naming a source; they are usually credited to Albrecht's 2001 paper [A13], whose table was not read (no copy at hand).
Albrecht's later catalog [A14] lists a different 7-term set with sidelobes at 180.46 dB, window w-06-00-18046 on its
p. 161 ($a_0 = 0.2712203605850387605610$), which is the one pyfda uses. Eq. (250) gives the engine's set $-180.05$ dB at
7.288 bins, as [D9] says.
"""
NEW_634 = para(r"""Two of the sources could not be checked against their primary text. SciPy is the source of its flat
top's numbers; its docstring cites [A15], p. 70, which was not read. The 7-term Blackman-Harris coefficients are those
of [D9], an FPGA project's README, which prints them with their signs ($a_1 = -0.43329793923448$, ...) and gives "up to
180 dB side lobe level" without naming a source; Eq. (250) gives the set $-180.05$ dB at 7.288 bins, as [D9] says. They
are not Albrecht's minimum-sidelobe window [A13], which Section 63.8 reads and adds as code 8: Albrecht cites "the 7-term
Blackman-Harris window" separately, as his reference [3], Solomon [A16], whose paper was not read. Albrecht's catalog
[A14] lists his window to 22 digits, as window w-06-00-18046, which pyfda also uses.""")

ROW_8 = ("| 8, `albrecht7` | 2.712203605850388e-001, 4.334446123274422e-001, 2.180041228929303e-001, "
         "6.578534329560609e-002, 1.076186730534183e-002, 7.700127105808265e-004, 1.368088305992921e-005 | [A13], "
         "Table 1, p. 3084, \"7-term window\", as printed; [A14], p. 161, to 15 digits | 2.6302513; 2.63025 ([A13], "
         "Table 2) | 7 ([A13], Section 2, p. 3082) | $-180.468$ dB at 11.48 bins (computed; [A13], Table 2) | step "
         "$6.33 \\times 10^{-8}$ |\n")

EDITS = [
    (PLAN, OLD_634, NEW_634),
    (PLAN, "| [D9], lines 45 to 51; usually credited to [A13] (not read) |",
     "| [D9], lines 45 to 51; not [A13]'s window (Section 63.8), which [A13] attributes to [A16] (not read) |"),
    (PLAN, "| continuous; $f^{-3}$ ([A4], p. 47) |\n\nThe flat tops read",
     "| continuous; $f^{-3}$ ([A4], p. 47) |\n" + ROW_8 + "\nThe flat tops read"),
    (PLAN,
     "- **Engine.** Window codes 5, 6 and 7 (`WIN_HFT90D`, `WIN_HFT116D`, `WIN_HFT144D`, `kWindowKinds` = 8 in\n"
     "  `engine/src/spectrum.h`), their coefficients with their sources in `window_fill_d` (`engine/src/spectrum.cpp`), and\n"
     "  command 33 taking codes 0 to 7.\n",
     "- **Engine.** Window codes 5, 6 and 7 (`WIN_HFT90D`, `WIN_HFT116D`, `WIN_HFT144D` in `engine/src/spectrum.h`; with\n"
     "  Section 63.8's code 8, `kWindowKinds` = 9), their coefficients with their sources in `window_fill_d`\n"
     "  (`engine/src/spectrum.cpp`), and command 33 taking codes 0 to 8.\n"),
    (PLAN,
     "Each window's NENBW against [A4]'s printed values to half a unit of the last digit, or Eq. (249)'s for SciPy's flat "
     "top and the 7-term window;",
     "Each window's NENBW against [A4]'s printed values, or [A13]'s Table 2 for Albrecht's window, to half a unit of the "
     "last digit, or Eq. (249)'s for SciPy's flat top and the 7-term Blackman-Harris window;"),
    (PLAN, "and below $-190$ dBFS through HFT144D | 13 of 13 |", "and below $-190$ dBFS through HFT144D | 14 of 14 |"),
    (PLAN,
     "| NENBW against [A4]; the HFT ends; the response of Eq. (250) positive up to the lobe half width and changing sign "
     "there for all eight windows;",
     "| NENBW against [A4]; Albrecht's window's NENBW, coherent gain, scallop loss and highest sidelobe against [A13]'s "
     "Table 2; the HFT ends; the response of Eq. (250) positive up to the lobe half width and changing sign there for all "
     "nine windows;"),
    (PLAN, "\n| The engine against SciPy |",
     "\n| Albrecht's window as read | `scripts_archive/floor_flicker/albrecht_check.py` | Table 1's 7-term digits against "
     "[A14]'s to $8.7 \\times 10^{-16}$; Table 2's highest sidelobe, coherent gain, scallop loss, ENBW and 3.0-dB and "
     "6.0-dB bandwidths from Table 1 through Eqs. (249) and (250), each to half a unit of its last printed digit; "
     "$\\sum_p A_p = 1$ | 0 failed |\n| The engine against SciPy |"),
    (PLAN,
     "HFT144D on the Topping E2x2's analog loop and its digital loopback channels; the user held it back while another project\n"
     "uses that loopback.\n",
     "HFT144D on the Topping E2x2's analog loop and its digital loopback channels; the user held it back while another project\n"
     "uses that loopback. With Albrecht's paper at hand, the user kept the 7-term Blackman-Harris set and added Albrecht's\n"
     "minimum-sidelobe 7-term window as code 8 (Section 63.8).\n"),
    (PLAN, "\n## 64. ", "\n" + SECTION_638 + "## 64. "),
    (PLAN,
     "  vol. 5, pp. 3081–3084. doi:10.1109/ICASSP.2001.940309 (not read; no copy at hand).\n",
     "  vol. 5, pp. 3081–3084. doi:10.1109/ICASSP.2001.940309 (read from a scan that prints no minus signs; Section 63.8).\n"),
    (PLAN,
     "  2006. doi:10.1007/0-387-28666-7 (cited by [D8] for its flat top, p. 70; not read).\n",
     "  2006. doi:10.1007/0-387-28666-7 (cited by [D8] for its flat top, p. 70; not read).\n"
     "- [A16] O. M. Solomon Jr., \"The use of DFT windows in signal-to-noise ratio and harmonic distortion computations\",\n"
     "  IEEE Trans. Instrum. Meas. 43(2), 194–199 (1994). doi:10.1109/19.293419 (cited by [A13] as its reference [3] for\n"
     "  the 7-term Blackman-Harris window; not read).\n"),
    # interfaces.md
    (IFACE,
     "`blackmanharris7` (7 terms), `blackmanharris`, `hann` or `rect`; framework_plan.md, Section 63, Table 123)",
     "`blackmanharris7` (7 terms), `albrecht7` (Albrecht's minimum-sidelobe window, 7 terms), `blackmanharris`, `hann` or "
     "`rect`; framework_plan.md, Section 63, Table 123)"),
    (IFACE,
     "7 HFT144D (Heinzel's flat tops; framework_plan.md, Section 63) |",
     "7 HFT144D (Heinzel's flat tops; framework_plan.md, Section 63), 8 Albrecht's minimum-sidelobe window, 7 terms "
     "(Section 63.8) |"),
    (IFACE, "`iargs[1]` window code (0 to 7)", "`iargs[1]` window code (0 to 8)"),
    (IFACE, "Flat top, HFT144D 4.539 (`FftDialog.ENBW_BINS`",
     "Flat top, HFT144D 4.539, Albrecht minimum sidelobe, 7 terms 2.630 (`FftDialog.ENBW_BINS`"),
    (IFACE, "5 SciPy's flat top, 5, 6 and 7 HFT90D, HFT116D and HFT144D: the first zero of",
     "5 SciPy's flat top, 5, 6 and 7 HFT90D, HFT116D and HFT144D, 7 Albrecht's\n7-term window: the first zero of"),
    # the code comments' page of Albrecht's statement on the zeros
    ("engine/src/spectrum.cpp", "values printed without their minus signs); its zeros lie at every whole Q >= G + 1 = 7 bins ([A], Section 3.1,\n"
     "    // p. 3082).",
     "values printed without their minus signs); its zeros lie at every whole Q >= G + 1 = 7 bins ([A], Section 2,\n"
     "    // p. 3082)."),
    ("gateway/src/processing.cpp", "same, 7, as [A] states (zeros at every whole Q >= G + 1, Section 3.1, p. 3082).",
     "same, 7, as [A] states (zeros at every whole Q >= G + 1, Section 2, p. 3082)."),
    ("frontend/scm_client/processing.py", "# Section 3.1, p. 3082: zeros at every whole Q >= G + 1).",
     "# Section 2, p. 3082: zeros at every whole Q >= G + 1)."),
    # the archive's rows
    ("notes/framework/scripts_archive/README.md",
     "| `floor_flicker/windows_docs.py` | Section 63, Section 60.1's default, the references [A4], [A12] to [A15], [D8] and [D9], `interfaces.md`'s window passages and these rows. | Historical |\n",
     "| `floor_flicker/windows_docs.py` | Section 63, Section 60.1's default, the references [A4], [A12] to [A15], [D8] and [D9], `interfaces.md`'s window passages and these rows. | Historical |\n"
     "| `floor_flicker/windows_docs_wrap.py` | Re-wraps the prose of Section 63 so that no inline math crosses a line and \"Table N\", \"Eq. N\" and the like stay on one line; its `fill` is reused by `albrecht_docs.py`. | Historical |\n"
     "| `floor_flicker/albrecht_check.py` | Plain checks of Albrecht's 7-term minimum-sidelobe window (ICASSP 2001): Table 1's digits against the PTB catalog's, Table 2's highest sidelobe, coherent gain, scallop loss, ENBW and 3.0-dB and 6.0-dB bandwidths derived from Table 1, and the same parameters for the engine's 7-term Blackman-Harris set. Argument: the repository root. | `../research_records/floor_flicker/albrecht_check_output.txt` |\n"
     "| `floor_flicker/albrecht_code.py` | Albrecht's window as window code 8 (`albrecht7`) in the engine, the gateway, the client and the pages, and the 7-term Blackman-Harris set's comments corrected. Run from the repository root. | Historical |\n"
     "| `floor_flicker/albrecht_checks.py` | Albrecht's window in `dsp_checks.cpp`, `processing_checks.py` and `page_logic_check.js`, and in `main_processing.json`. Run from the repository root. | Historical |\n"
     "| `floor_flicker/albrecht_docs.py` | Section 63.8 with the derivation, the 7-term passages of Sections 63.4 to 63.7 and Tables 123 and 124, the references [A13] and [A16], `interfaces.md`'s window code 8, the code comments' page for Albrecht's zeros, and these rows. | Historical |\n"),
]


def main():
    texts = {}
    for path, old, new in EDITS:
        p = ROOT / path
        if path not in texts:
            raw = p.read_bytes().decode("utf-8")
            if "\r\n" not in raw:
                sys.exit(f"{path}: expected CRLF line ends")
            texts[path] = raw
        crlf_old, crlf_new = old.replace("\n", "\r\n"), new.replace("\n", "\r\n")
        n = texts[path].count(crlf_old)
        if n != 1:
            sys.exit(f"{path}: anchor found {n} times: {old[:100]!r}")
        texts[path] = texts[path].replace(crlf_old, crlf_new)
    for path, text in texts.items():
        (ROOT / path).write_bytes(text.encode("utf-8"))
        print("edited", path)


if __name__ == "__main__":
    main()
