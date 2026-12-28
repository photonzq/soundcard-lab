"""The rows of the gateway fixes' scripts, after gen_mod_coeffs_check.py's row, in the scripts index. Applied to the
working index and to a copy of HEAD's index, so that the commit holds HEAD plus these rows and the working file keeps
any other session's uncommitted rows. Refuses unless the anchor row occurs once and the rows are not there yet; keeps
each file's line ends. Arguments: the paths of the indexes to change.
"""
import sys

ROWS = [
    "| `dsp_comments/commit_paths_content.py` | Adds `PATH=FILE` to `commit_paths.py`: a path's text taken from "
    "another file (a shared file as HEAD plus one's own rows, or one fix of several in a file), left out of the "
    "repository's index and verified against that file. Argument: the repository's root. | Historical |",
    "| `dsp_comments/dim_peak.py` | The DIM 30 and DIM 100 presets' largest sample before `arb_preset` scales the "
    "table to a peak of 1: 1.28 to 1.43 for the fallback table and native tables at 44.1 to 192 kHz. No arguments. | "
    "Historical |",
    "| `dsp_comments/enbw_reference.py` | Every `enbw_hz` in `gateway/checks/data/filter_analysis.json` and "
    "`filter_messages.json` from the Python twin `input_filter.py`, after the noise-bandwidth integral kept its 0 Hz "
    "point, each old value first reproduced by the old integral; nothing else changes. Argument: the repository's "
    "root. | Historical |",
    "| `dsp_comments/fra_wav_reference.py` | `impulse.wav_b64` in `gateway/checks/data/fra_calc.json` after the fmt "
    "chunk became 18 bytes with cbSize = 0, made by inserting cbSize and by `fra.py`'s `ImpulseResponse.wav`, which "
    "must agree. Argument: the repository's root. | Historical |",
    "| `dsp_comments/gw_fix_bessel_order_bound.py` | `filter_design.cpp`: `kBesselMaxOrder` (16) bounds the Bessel "
    "coefficient arrays and `bessel_zeros` refuses a larger order; `bessel_polynomial_zeros` exposes the zeros. "
    "Argument: the repository's root. | Historical |",
    "| `dsp_comments/gw_fix_bessel_shared_zeros.py` | `genfilter_design.cpp`'s besselap takes "
    "`bessel_polynomial_zeros` (double-double polish) instead of its own plain-double copy. Argument: the "
    "repository's root. | Historical |",
    "| `dsp_comments/gw_fix_bessel_tidy.py` | Removes the copy's now unused `polyval_inc` and updates two mentions. "
    "Argument: the repository's root. | Historical |",
    "| `dsp_comments/gw_fix_small_three.py` | The 2.83 V sensitivity with 2.83^2 (`ts_params`), the duplicate "
    "declaration in `calibration_calc.h`, and the impulse WAV's 18-byte fmt chunk (`fra_calc.cpp`, `fra.py`). "
    "Argument: the repository's root. | Historical |",
    "| `dsp_comments/gw_fix_small_rewrap.py` | Rewraps two comment lines of the previous script to 120 columns. "
    "Argument: the repository's root. | Historical |",
    "| `dsp_comments/gw_arb_split.py` | `arb_table.cpp` with only the recording-file fix, the DIM block as HEAD has "
    "it, for its own commit before the DIM fix. Arguments: the repository's root, the output file. | Historical |",
    "| `dsp_comments/readme_gateway_fixes.py` | These rows. Arguments: the paths of the indexes to change. | "
    "Historical |",
]
KEY = "| `dsp_comments/gen_mod_coeffs_check.py` |"
for p in sys.argv[1:]:
    t = open(p, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in t else "\n"
    if t.count(KEY) != 1 or "dsp_comments/readme_gateway_fixes.py" in t:
        sys.exit(f"refused for {p}: the anchor row is not there once, or the rows are already there")
    end = t.index(nl, t.index(KEY)) + len(nl)
    t = t[:end] + nl.join(ROWS) + nl + t[end:]
    with open(p, "w", encoding="utf-8", newline="") as f:
        f.write(t)
    print(f"rows added to {p}")
