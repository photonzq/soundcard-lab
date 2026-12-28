"""Add the rows of the pz_expm port (plan Section 167.7) to the citation_check section of the scripts archive index
(README.md), after the row of readme_citation_measured.py, keeping its CRLF line ends. Argument: the index path."""
import sys
path = sys.argv[1]
ANCHOR = ("| `citation_check/readme_citation_measured.py` | These rows and the figure's, after `readme_citation_expm.py`'s. "
          "Argument: this index's path. | Historical |\n")
ROWS = (
    "| `citation_check/expm_port_code.cpp.txt` | The C++ of `pz_expm` as inserted into `gateway/src/pz_fit.cpp`: the "
    "helpers (product, norm, power-iteration step, the choice of degree and squarings, the solve, the Padé approximant) "
    "before its `//@@PUBLIC@@` line and the public function after it. | Note |\n"
    "| `citation_check/expm_port_edit.py` | Section 167.7: replaces `mat_mul_sq` and `mat_expm` in `pz_fit.cpp` by the "
    "helpers of `expm_port_code.cpp.txt`, puts `pz_expm` before `pz_time_response`, whose two calls it takes over, "
    "includes `<cfloat>` and declares `pz_expm` in `pz_fit.h`. Argument: the repository root. | Historical |\n"
    "| `pz_fit/expm_reference.py` | Section 167.7: recomputes SciPy's constants (the $u/|c_{2m+1}|$ literals are float32 "
    "roundings; the $b_j$ exact); mirrors SciPy's C code with its BLAS and LAPACK calls, whose 1.18.1 variant reproduces "
    "the installed `scipy.linalg.expm` bit for bit; and writes `gateway/checks/data/expm_reference.json` from the main "
    "variant with a 50-digit reference for 39 matrices. Argument: the repository root. | Reference data |\n"
    "| `citation_check/build_expm_checks.ps1` | Builds the gateway, `expm_check` and `pzfit_check` in the msvc-release "
    "preset with Visual Studio's tools, as `build.ps1` does, and runs both checks. Argument: `-Root`, the repository "
    "root. | Check |\n"
    "| `citation_check/fma_bench.cpp` | Section 167.7: a 13 x 13 matrix product with a plain multiply-add and with "
    "`std::fma`, and the 1000-sample march, timed as the gateway is compiled (MSVC /O2, no /arch) and with /arch:AVX2. "
    "| Check |\n"
    "| `citation_check/section167_port.py` | Section 167.7 and the new closing sentence of 167.6, in the plan and in "
    "`section167.md` alike. Arguments: the plan's path, then `section167.md`'s path. | Historical |\n"
    "| `citation_check/readme_citation_port.py` | These rows, after `readme_citation_measured.py`'s. Argument: this "
    "index's path. | Historical |\n"
)
with open(path, encoding="utf-8", newline="") as f:
    text = f.read()
crlf = "\r\n" in text
body = text.replace("\r\n", "\n")
if body.count(ANCHOR) != 1:
    sys.exit("refused: anchor")
if "`citation_check/expm_port_edit.py`" in body:
    sys.exit("refused: rows already there")
body = body.replace(ANCHOR, ANCHOR + ROWS)
with open(path, "w", encoding="utf-8", newline="") as f:
    f.write(body.replace("\n", "\r\n") if crlf else body)
print("added rows")
