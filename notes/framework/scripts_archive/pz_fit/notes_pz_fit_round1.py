"""Plan Section 111 after the user's first answers: the 3563A's paragraph in Section 111.1 (from its manual, Volume II,
chapters 16 and 17) with reference [H16] after [H15]; decision D13 (the z domain) in Table 282; Section 111.12, the first
decisions (D2 to D8 answered, D1 kept open); Section 111.13, the JavaScript libraries for a fit in the page (from
section111_js.md) with references [JS1] to [JS8]; D1's row, Figure 355's caption and the end of Section 111.8
updated by it; hp_dsa_comparison.md's 3563A pages. Refuses unless the plan's highest section, equation, table and
figure are 111, 464, 282 and 355, so that nothing else was added since Section 111. Writes the same text into
section111.md, which holds plan Section 111 as it stands. Files keep their own line endings.

Run once:  python notes_pz_fit_round1.py      (with --dry-run: every change made in memory, nothing written)
"""
import re
import sys
from pathlib import Path

import rewrap_section111

HERE = Path(__file__).resolve().parent
NOTES = HERE.parent.parent
PLAN = NOTES / "framework_plan.md"
COMPARE = NOTES / "hp_dsa_comparison.md"
README = HERE.parent / "README.md"
SECTION = HERE / "section111.md"
ROUND1 = HERE / "section111_round1.md"
JS = HERE / "section111_js.md"
DRY = "--dry-run" in sys.argv

H16 = """- [H16] Hewlett-Packard, HP 3563A Control Systems Analyzer Operating Manual, Volume II, 03563-90000, February
  1990, chapter 16, "Curve Fit", and chapter 17, "Synthesis", read from a scanned copy.
  https://docs.ampnuts.ru/eevblog.docs/HP_Agilent_Keysight/03563-90000%203563A%20Operating%20V2%20Feb90.pdf
"""

DECISIONS = r"""
### 111.12 The first decisions: the fitter, the orders, the tests, the reduction, the cancellation, the weights and the delay; where the fit runs waits for a look at JavaScript's libraries

The user answered seven of the decisions of Table 282 and asked for D1 to be examined further.

- D2 is (a): the reweighted fit in orthonormal polynomials, followed every time by the maximum-likelihood refinement of
  Eq. 454, with a second start from the largest peaks when the reweighting ends without a good fit.
- D3 is (a): at most 20 poles and 20 zeros.
- D4 is a setting rather than a choice: the fit's settings offer both tests, Eq. 456 with its margin $k$ and Eq. 457
  with its $S_0$, and the user picks the test and its value.
- D5 is (a): after a good fit, one zero fewer at a time, each fitted again, while the fit stays good.
- D6 is (a): a pole-zero pair is cancelled when the fit without it still passes the chosen test, in Max Order and as a
  button in Fixed Order.
- D7 is (a) with the floor $\epsilon$ of Eq. 459 at 0 by default: the weights come from each point's SNR alone, uniform
  and relative weights are selectable, and the floor is a setting.
- D8 is (b): the delay is none, entered, or fitted from Eq. 460's start by the refinement.

D1 stays open: before choosing between the gateway and the page, the user asked whether ready-made linear-algebra
routines exist in JavaScript, which Section 111.13 examines. D9 to D13 remain to be answered.
"""


JS_REFS = """- [JS1] mljs, ml-matrix 6.15.1 (19 October 2026), MIT licence: `src/dc/evd.js` (`EigenvalueDecomposition`, with
  `orthes`, `hqr2`, `tred2` and `tql2`), `src/dc/svd.js` (`SingularValueDecomposition`) and the browser file
  `matrix.umd.js` (70 407 bytes); read 20 December 2026. https://github.com/mljs/matrix and
  https://cdn.jsdelivr.net/npm/ml-matrix@6.15.1/matrix.umd.js
- [JS2] mljs, ml-levenberg-marquardt 5.1.0 (31 July 2026, ES modules only), MIT licence, and the "ML" bundle 8.0.0
  (21 October 2024), which holds version 4; read 20 December 2026. https://github.com/mljs/levenberg-marquardt and
  https://www.lactame.com/lib/ml/8.0.0/ml.min.js
- [JS3] Pyodide 314.0.8 (13 November 2026), MPL-2.0, with NumPy 2.4.6 and SciPy 1.18.0; read 20 December 2026.
  https://cdn.jsdelivr.net/pyodide/v314.0.8/full/pyodide.js
- [JS4] mathjs 15.3.0 (23 November 2026), Apache-2.0: `eigs`, for general matrices since version 9.4.0 (16 May 2021);
  read 20 December 2026. https://github.com/josdejong/mathjs
- [JS5] S. Loisel, numeric.js 1.2.6 (20 December 2012), MIT licence; read 20 December 2026.
  https://github.com/sloisel/numeric
- [JS6] R. Reusser, blahpack 0.1.2 (19 December 2026), MIT licence with the BSD notice of reference LAPACK 3.12.1:
  `dgeev`, `dgesvd` and `dgeqp3` as ES modules, labelled experimental; read 20 December 2026.
  https://github.com/rreusser/blahpack
- [JS7] stdlib, `@stdlib/lapack` 0.2.1 (5 June 2026), Apache-2.0: auxiliary routines only; read 20 December 2026.
  https://github.com/stdlib-js/stdlib
- [JS8] eigen-js 0.2.2 (13 April 2023): Eigen compiled to WebAssembly; read 20 December 2026.
  https://github.com/BertrandBev/eigen-js
"""

D1_OLD = ("| D1. Where the fit runs | (a) the gateway, in C++ (Figure 354); (b) the page's script (Figure 355) | (a) one fit for "
          "the page, the Python library and the program interface, checked in C++, with a message each way and a port of "
          "the Hessenberg QR eigenvalues; (b) no message, but the linear algebra written again in the page and checked in "
          "Node only | (a) |")
D1_NEW = ("| D1. Where the fit runs | (a) the gateway, in C++ (Figure 354); (b) the page, with ml-matrix for the eigenvalues "
          "and the singular value decomposition and the least squares written in JavaScript (Figure 355, Section 111.13); "
          "(c) the page, with Pyodide's NumPy and SciPy | (a) one fit for the page, the REST interface and the Python "
          "library, checked in C++, with a message each way and a port of the Hessenberg QR eigenvalues; (b) no message "
          "and a small MIT library, but the least squares written in JavaScript, a Web Worker, and the fit for the page "
          "alone; (c) the least numerical code, at about 29 MB loaded and some seconds to start | (a) if programs other "
          "than the page are to fit; (b) for the page alone |")
CAP_OLD = ("*Figure 355. The alternative: the page's script fits the measurement it holds, with no message, but with its own "
           "copy of\nthe linear algebra and checks in Node apart from the gateway's.")
CAP_NEW = ("*Figure 355. The alternative: the page's script fits the measurement it holds in a Web Worker, with no message, "
           "the\neigenvalues and the singular value decomposition from ml-matrix and the least squares written in "
           "JavaScript\n(Section 111.13), and checks in Node apart from the gateway's.")
P8_OLD = "apart from any fit a script outside\nthe page wants."
P8_NEW = ("apart from any fit a script outside\nthe page wants. Section 111.13 looks at the libraries the page could take "
          "these from.")


README_ROWS = (
    "| `pz_fit/section111_round1.md` | The 3563A's paragraph of Section 111.1 and decision D13 (the z domain), as placed "
    "after the user's first answers. | Historical |\n"
    "| `pz_fit/section111_js.md` | The text of Section 111.13, the JavaScript libraries for a fit in the page, as placed. "
    "| Historical |\n"
    "| `pz_fit/notes_pz_fit_round1.py` | Places the 3563A's paragraph with [H16], D13, Section 111.12 (D2 to D8 "
    "answered, D1 kept open) and Section 111.13, the comparison note's 3563A pages, these rows; keeps section111.md equal "
    "to the plan's Section 111. | Historical |\n"
    "| `pz_fit/commit_round1.py` | The commit of this round through a temporary index, the shared files as the committed "
    "versions with these changes alone. | Historical |\n"
)


def read(path):
    raw = path.read_bytes()
    return raw.decode("utf-8").replace("\r\n", "\n"), b"\r\n" in raw


def write(path, text, crlf):
    if DRY:
        print(f"   (dry run) {path.name}: not written")
        return
    path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))


def replace_once(text, old, new, what):
    n = text.count(old)
    if n != 1:
        sys.exit(f"{what}: found {n} times, expected once")
    return text.replace(old, new)


def blocks():
    src = ROUND1.read_text(encoding="utf-8")
    parts = re.split(r"<!-- block: [^>]*-->\n", src)
    para, d13 = parts[1].strip("\n"), parts[2].strip("\n")
    return para, d13


def highest(text):
    secs = [int(x) for x in re.findall(r"^## (\d+)\.", text, re.M)]
    eqs = [int(x) for x in re.findall(r"\\tag\{(\d+)\}", text)]
    tabs = [int(x) for x in re.findall(r"^\*Table (\d+)\.", text, re.M)]
    figs = [int(x) for x in re.findall(r"^\*Figure (\d+)\.", text, re.M)]
    return max(secs), max(eqs), max(tabs), max(figs)


def edit_section(text, para, d13, js):
    text = replace_once(text, "Table 274 lists these features side by side",
                        para + "\n\nTable 274 lists these features side by side", "the 3563A's place in Section 111.1")
    row12 = re.search(r"^\| D12\. The forms and the map \|.*\|$", text, re.M)
    if not row12:
        sys.exit("Table 282's row D12 not found")
    text = text[:row12.end()] + "\n" + d13 + text[row12.end():]
    checks = re.search(r"^### 111\.11 The checks when it is built\n\n(?:.+\n)+", text, re.M)
    if not checks:
        sys.exit("Section 111.11 not found")
    return text[:checks.end()] + DECISIONS + "\n" + js.strip("\n") + "\n" + text[checks.end():]


def main():
    para, d13 = blocks()
    if not JS.exists():
        sys.exit("section111_js.md (Section 111.13) is not written yet")
    js = JS.read_text(encoding="utf-8")
    plan, plan_crlf = read(PLAN)
    got = highest(plan)
    if got != (111, 464, 282, 355):
        sys.exit(f"the plan's highest section, equation, table and figure are {got}, not (111, 464, 282, 355)")
    if "[H16]" in plan or "[JS1]" in plan:
        sys.exit("[H16] or [JS1] already in the plan")
    start = plan.index("## 111. A curve fit of poles and zeros")
    tail = plan[start:]
    end = re.search(r"^## \d+\. ", tail[10:], re.M)
    sec_old = tail if end is None else tail[:end.start() + 10]
    sec_new = edit_section(sec_old, para, d13, js)
    sec_new = replace_once(sec_new, D1_OLD, D1_NEW, "Table 282's row D1")
    for old_text, new_text, what in [(CAP_OLD, CAP_NEW, "Figure 355's caption"), (P8_OLD, P8_NEW, "Section 111.8's end")]:
        pattern = re.compile(r"\s+".join(re.escape(w) for w in old_text.split()))
        m = pattern.search(sec_new)
        if not m:
            sys.exit(f"{what} not found")
        sec_new = sec_new[:m.start()] + new_text + sec_new[m.end():]
    sec_new = rewrap_section111.rewrap_text(sec_new)
    if not sec_new.endswith("\n"):
        sec_new += "\n"
    plan = plan[:start] + sec_new + plan[start + len(sec_old):]
    i = plan.index("\n- [H15]") + 1
    j = plan.index("\n- [", i + 2) + 1
    plan = plan[:j] + H16 + plan[j:]
    i = plan.index("\n- [MP13]") + 1
    j = plan.index("\n- [", i + 2) + 1
    plan = plan[:j] + JS_REFS + plan[j:]
    write(PLAN, plan, plan_crlf)
    print("framework_plan.md: the 3563A's paragraph, D13, Sections 111.12 and 111.13, [H16]")
    if not DRY:
        SECTION.write_text(sec_new, encoding="utf-8")
        print("section111.md: Section 111 as it now stands")

    cmp_text, cmp_crlf = read(COMPARE)
    cmp_text = replace_once(cmp_text, "3563A (D11 pp. 16-2 to 16-3, chapter 17)",
                            "3563A (D11 pp. 16-2 to 16-4, 16-36 to 16-37 and 16-48; chapter 17)",
                            "the comparison row's 3563A pages")
    cmp_text = replace_once(cmp_text, "kept in the 3563A (D11\n   pp. 16-2 to 16-3)",
                            "kept in the 3563A (D11\n   pp. 16-2 to 16-4 and 16-36 to 16-37)", "item 3's 3563A pages")
    write(COMPARE, cmp_text, cmp_crlf)
    print("hp_dsa_comparison.md: the 3563A's pages")

    rd, rd_crlf = read(README)
    anchor = "| `pz_fit/commit_section111.py` |"
    i = rd.index(anchor)
    j = rd.index("\n", i) + 1
    rd = rd[:j] + README_ROWS + rd[j:]
    write(README, rd, rd_crlf)
    print("README.md: the rows of this round")


if __name__ == "__main__":
    main()
