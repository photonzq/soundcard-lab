"""Inserts plan Section 64 from section64.md and interfaces Section 32 from section32_interfaces.md (both beside this
script, before each file's References), updates interfaces Sections 20.1, 20.5, 25.1, 25.3 and 25.4 for code 98, the
imported part and the coefficients block, adds the scripts' rows to scripts_archive/README.md and the parser check to
frontend/README.md. Run once from the repository's root."""
from pathlib import Path

HERE = Path("notes/framework/scripts_archive/fir_import")


def edit(rel, pairs):
    p = Path(rel)
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for a, b in pairs:
        assert s.count(a) == 1, (rel, s.count(a), a[:80])
        s = s.replace(a, b)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", rel)


def before_last_references(rel, text):
    p = Path(rel)
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    k = s.rindex("\n## References\n")
    s = s[:k] + "\n" + text.strip("\n") + "\n" + s[k:]
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("inserted into", rel)


before_last_references("notes/framework/framework_plan.md", (HERE / "section64.md").read_text(encoding="utf-8"))
before_last_references("notes/framework/interfaces.md", (HERE / "section32_interfaces.md").read_text(encoding="utf-8"))

edit("notes/framework/interfaces.md", [
    ("""These codes extend the table of Section 5. The target is the capture stream slot, as for codes 30 to 38. A filter is
staged section by section under a load number, then applied.""",
     """These codes extend the table of Section 5. The target is the capture stream slot, as for codes 30 to 38. A filter is
staged section by section, and imported taps eight at a time (code 98, Section 32.3), under a load number, then
applied."""),
    ("""`args[1]`: the Gaussian FIR's width in samples, 0 for none; `iargs[0]`: the number of sections, 0 to 16""",
     """`args[1]`: the Gaussian FIR's width in samples, 0 for none; `args[2]`: the number of taps staged by code 98, a whole number from 0 to 255, 0 for none (with taps, `args[1]` is 0); `iargs[0]`: the number of sections, 0 to 16"""),
    ("""the parallel group summed after them, then the FIR, whose taps the engine makes from its width ($e^{-k^2/2\\sigma^2}$ for $\\lvert k\\rvert \\le \\lceil 4\\sigma \\rceil$, at most 255 taps, normalised to a sum of 1).""",
     """the parallel group summed after them, then the FIR: the taps staged by code 98, of any shape, or the Gaussian the engine makes from its width ($e^{-k^2/2\\sigma^2}$ for $\\lvert k\\rvert \\le \\lceil 4\\sigma \\rceil$, at most 255 taps, normalised to a sum of 1)."""),
    ("""a section not finite or not stable, a FIR of more than 255 taps; `result_code` 6""",
     """a section not finite or not stable, a FIR of more than 255 taps, a taps' count that is not a whole number from 0 to 255 ("tap count out of range"), a width and taps together ("a Gaussian width and taps"), a tap not staged under the load number ("taps not all staged"), a tap that is not finite; `result_code` 6"""),
    ("""| 92 | `FILTER_OFF` | capture stream slot | `iargs[2]`: channel mask (0: every channel) | as for 91 | No filter on those channels: from the change on, the filtered stream copies their frames |""",
     """| 92 | `FILTER_OFF` | capture stream slot | `iargs[2]`: channel mask (0: every channel) | as for 91 | No filter on those channels: from the change on, the filtered stream copies their frames |
| 98 | `FILTER_TAPS` | capture stream slot | `args[0]` to `args[7]`: eight taps; `iargs[0]`: the first's index, 0 to 254; `iargs[1]`: the load number | `results[0]`: taps staged under this load number | Stages eight taps for code 91, those past index 254 ignored; a new load number starts the staging afresh, as code 90's does (Section 32.3). Refused ("tap number out of range") for a first index outside 0 to 254 |"""),
    ("""`gaussian` (low-pass only)), `channels` (a list of input channels, or absent for every channel) and `time` (false
leaves out the time responses).""",
     """`gaussian` (low-pass only)), `imported` (`on` and coefficients designed elsewhere, Section 32.3), `channels` (a list of
input channels, or absent for every channel) and `time` (false leaves out the time responses)."""),
    ("""`apply` designs and loads the filter (codes 90
and 91), `off` sends code 92.""",
     """`apply` designs and loads the filter (codes 90,
98 and 91), `off` sends code 92."""),
    ("""followed by an optional FIR of at most 4095 taps (an odd number; the gateway combines the FIR blocks into one).""",
     """followed by an optional FIR of at most 4095 taps of any length and shape (the gateway combines the FIR blocks into
one; plan Section 64)."""),
    ("""`iargs[3]` taps $L$ (0, or odd up to 4095)""", """`iargs[3]` taps $L$ (0 to 4095, any shape)"""),
    ("""$P > 8$ or $P > S$, $L$ even or above 4095,""", """$P > 8$ or $P > S$, $L$ above 4095,"""),
    (""""taps: 0 or odd, at most 4095",""", """"taps: 0 to 4095","""),
    ("""Linear-phase FIR as SciPy's `firwin2` makes it: the wanted level, linear in dB against log frequency and held beyond the first and last points, sampled at $k f_s/M$ with $M$ the smallest power of two not below $4L$, transformed back, moved by $(L-1)/2$, cut to $L$ taps and weighted by a symmetric Hann window (plan, Eq. 94) |""",
     """Linear-phase FIR as SciPy's `firwin2` makes it: the wanted level, linear in dB against log frequency and held beyond the first and last points, sampled at $k f_s/M$ with $M$ the smallest power of two not below $4L$, transformed back, moved by $(L-1)/2$, cut to $L$ taps and weighted by a symmetric Hann window (plan, Eq. 94) |
| `coefficients` | `form`, `fs_hz`, `gain`, `label`, and `sos`, `zeros` and `poles`, or `fir` (Section 32.1) | Coefficients designed by another tool at the output's rate: second-order sections, zeros and poles paired into sections as SciPy's `zpk2sos` pairs them, or FIR taps of any length and shape; its sections join the cascade and its taps the FIR (Section 32.2) |"""),
    ("""`delay_ms` (the FIR's, plan Eq. 95),""",
     """`delay_ms` (the FIR's, plan Eq. 95; null for an FIR that is neither symmetric nor antisymmetric, Section 32.2),"""),
    ("""`phase_deg` is the phase less the FIR's constant delay $(L-1)/(2 f_s)$, which `gd_ms` includes.""",
     """`phase_deg` is the phase less a linear-phase FIR's constant delay $(L-1)/(2 f_s)$, which `gd_ms` includes; an FIR that
is not linear phase keeps its own delay in `phase_deg` (Section 32.2)."""),
])

ROWS = [
    ("engine_general_fir.py", "The engine's FIR of any shape: the generator filter's taps of any length up to 4095, the input filter's taps loaded with the new code 98 (`FILTER_TAPS`, their count in `args[2]` of code 91) and `filter_check` without the sum of 1 (plan Section 64.1).", "Historical"),
    ("engine_fir_dot.py", "The dot-product kernels `vk_dot` (plain, SSE2, AVX, NEON, chosen at run time) in `engine/src/vector_kernels.cpp`, used by `gf_stream_run` and the input filter's FIR (Section 64.2).", "Historical"),
    ("simd_checks_dot.py", "`engine/diagnostics/simd_checks`: the dot product of every kernel against the plain loop within Eq. (249), and the FIR timings of Table 125.", "Historical"),
    ("command_checks_taps.py", "`engine/diagnostics/command_checks`: an even FIR refused only as not staged, 4097 taps refused.", "Historical"),
    ("dsp_checks_asym_fir.py", "`engine/diagnostics/dsp_checks`: an FIR of 256 taps that is neither symmetric nor of odd length, its response at the bins and its streaming filter.", "Historical"),
    ("input_filter_raw_taps_check.py", "`filter_feed_tool`'s line `taps` and the raw-taps case of `input_filter_check.py` (six taps summing to 0, not symmetric).", "Historical"),
    ("gateway_coeff_generator.py", "The generator filter's `coefficients` block in `genfilter_design.h`/`.cpp` (reading in `coeff_import.cpp`), `linear_phase` and `delay_ms` null, the plots of an FIR of any shape by Eqs. (245) to (247).", "Historical"),
    ("gateway_coeff_input_filter.py", "The input filter's imported part in `input_filter.h`/`.cpp`: settings, design, response, signal, settling, codes 98 and 91, the preview request and the settings JSON.", "Historical"),
    ("coeff_reference.py", "The reference data of `gateway/checks/coeff_import_check.cpp`: SciPy's designs as another tool hands them over and what the gateway should make of them (maintained, not frozen).", "`gateway/checks/data/coeff_import.json`"),
    ("pages_coeff_import.py", "The pages: the kind `coefficients` in `filterblocks.js`, `genfilter.js`'s rate for a new block and a design without a delay, the Filters page's panel Imported coefficients, `style.css`.", "Historical"),
    ("page_checks_coeff_import.py", "The page checks: nine kinds and the coefficients block in `genfilter_page_check.js`, `coeffparse.js` loaded by the generator checks, `document.createElement` in `filters_page_check.js`.", "Historical"),
    ("filters_check_coeff_import.py", "The Filters page check's part: elements that hold children, and the panel Imported coefficients (off, on, taps, gain, form, Apply, Revert).", "Historical"),
    ("renumber_section_63.py", "Section 62 became 63 after main took 62: the lines this work added that cite it, and the two replies of code 91 cut to 31 characters.", "Historical"),
    ("fig_fir_cost.py", "Figure 162 of plan Section 64: the time of one FIR output frame against its length for the plain loop and the SSE2 and AVX kernels (Table 125).", "Figure 162, `framework_fir_cost`"),
    ("notes_fir_import.py", "Inserts plan Section 64 and interfaces Section 32 from the two markdown files beside it, updates interfaces Sections 20 and 25, and adds these rows.", "Historical"),
    ("section64.md", "The text of plan Section 64, as inserted.", "Plan"),
    ("section32_interfaces.md", "The text of interfaces Section 32, as inserted.", "Interfaces"),
]
rows = "\n".join(f"| `fir_import/{n}` | {d} | {o} |" for n, d, o in ROWS)
rows += ("\n| `gateway/checks/coeff_import_check.cpp` | The checks of plan Section 64 in the gateway: both parts against "
         "SciPy, the refusals, the plots, the input filter's signal and commands. | 184 checks |"
         "\n| `frontend/checks/coeffparse_check.js` | The checks of the coefficients' text parser (Section 64.4). | All passed |")
p = Path("notes/framework/scripts_archive/README.md")
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n").rstrip("\n") + "\n" + rows + "\n"
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("rows added to", p)

edit("frontend/README.md", [
    ("""kind added, edited, bypassed, moved and removed, the preview, apply and off messages with the slot's name, a view
drawn, the filter boxes' text, Revert, the FRA's slot held during a run, and the pages' markup (no filter lines in
the dialogs or on the FRA page).""",
     """kind added, edited, bypassed, moved and removed, the preview, apply and off messages with the slot's name, a view
drawn, the filter boxes' text, Revert, the FRA's slot held during a run, the coefficients block (taps pasted, zeros
and poles as MATLAB shows them, a line that cannot be read, sections with scale values, a design without a constant
delay), and the pages' markup (no filter lines in the dialogs or on the FRA page).

```powershell
node frontend\\checks\\coeffparse_check.js
```

checks the parser of imported coefficients (`coeffparse.js`; interfaces.md, Section 32) on the forms other tools
write them in (SciPy's and NumPy's printouts, Python lists, MATLAB's matrices and exported files, CSV files with commas
or semicolons, complex numbers as Python and MATLAB write them), what it refuses, its limits, and the editor's text
read back to the same numbers."""),
])
