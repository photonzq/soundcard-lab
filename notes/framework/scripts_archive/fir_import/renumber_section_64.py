"""Main gave plan Section 63 to the floor's flicker (Eqs. 239 to 244, Tables 121 to 123, Figures 160 and 161) while
this work waited to merge: its section becomes 64, its equations 245 to 251, its tables 124 to 126 and its figure 162.
The section's text (section64.md, renamed from section63.md) and interfaces Section 32 take the new numbers; every line
this branch added that cites "Section 63" cites 64 (lines found with git diff -U0 against origin/main; every line of
this folder's scripts but the renumbering scripts); the section goes into framework_plan.md before the References and
the scripts' rows into scripts_archive/README.md, as notes_fir_import.py did before the rebase took main's two files.
Run once from the repository's root after the rebase."""
import re
import subprocess
from pathlib import Path

HERE = Path("notes/framework/scripts_archive/fir_import")
EQ = {str(n): str(n + 6) for n in range(239, 246)}


def numbers(s):
    s = re.sub(r"(?<![\d.])(239|24[0-5])(?!\d)", lambda m: EQ[m.group(1)], s)
    s = re.sub(r"Table 12([123])\b", lambda m: f"Table 12{int(m.group(1)) + 3}", s)
    return s.replace("Figure 160", "Figure 162")


def rw(p, fn):
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = fn(raw.replace("\r\n", "\n"))
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("rewrote", p)


# the section's own text: heading, subsections, cross references and numbers
rw(HERE / "section64.md", lambda s: numbers(re.sub(r"(?<![\d.])63\.(?=\d)", "64.", s)
                                            .replace("## 63.", "## 64.").replace("Section 63", "Section 64")))
rw(HERE / "section32_interfaces.md", lambda s: numbers(s.replace("Section 63", "Section 64")))

# lines this branch added that cite Section 63
files = subprocess.run(["git", "diff", "--name-only", "origin/main"], capture_output=True, text=True,
                       check=True).stdout.split()
skip = {"renumber_section_63.py", "renumber_section_64.py", "section64.md", "section32_interfaces.md"}
for rel in files:
    p = Path(rel)
    if not p.exists() or p.name in skip or rel.endswith("framework_plan.md"):
        continue
    raw = p.read_bytes().decode("utf-8", errors="strict") if p.suffix not in {".png", ".pdf", ".json"} else ""
    if "Section 63" not in raw and "section63.md" not in raw:
        continue
    crlf = "\r\n" in raw
    lines = raw.replace("\r\n", "\n").split("\n")
    if rel.startswith(str(HERE).replace("\\", "/") + "/"):
        added = set(range(len(lines)))
    else:
        diff = subprocess.run(["git", "diff", "-U0", "origin/main", "--", rel], capture_output=True, text=True,
                              check=True).stdout
        added = set()
        for m in re.finditer(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@", diff, re.M):
            start, count = int(m.group(1)), int(m.group(2) or "1")
            added.update(range(start - 1, start - 1 + count))
    n = 0
    for i in sorted(added):
        if i < len(lines) and ("Section 63" in lines[i] or "section63.md" in lines[i]):
            lines[i] = lines[i].replace("Section 63", "Section 64").replace("section63.md", "section64.md")
            n += 1
    if n:
        s = "\n".join(lines)
        p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
        print(f"{rel}: {n} lines")

# the numbers in interfaces Section 32 as inserted, and in this folder's figure and notes scripts
def in_section_32(s):
    a = s.index("\n## 32. Filter coefficients designed by other tools\n")
    b = s.index("\n## References\n", a)
    return s[:a] + numbers(s[a:b]) + s[b:]


rw(Path("notes/framework/interfaces.md"), in_section_32)
rw(HERE / "fig_fir_cost.py", numbers)
rw(HERE / "notes_fir_import.py", numbers)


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
    ("renumber_section_63.py", "The first renumbering, from 62 to 63 after main took 62: the lines this work added that cite it, and the two replies of code 91 cut to 31 characters.", "Historical"),
    ("renumber_section_64.py", "The second, from 63 to 64 after main took 63 (equations 245 to 251, tables 124 to 126, figure 162), with the section and these rows inserted again after the rebase.", "Historical"),
    ("fig_fir_cost.py", "Figure 162 of plan Section 64: the time of one FIR output frame against its length for the plain loop and the SSE2 and AVX kernels (Table 125).", "Figure 162, `framework_fir_cost`"),
    ("notes_fir_import.py", "Inserted the plan section and interfaces Section 32 from the two markdown files beside it, updated interfaces Sections 20 and 25, and added these rows (before the second renumbering).", "Historical"),
    ("notes_fir_math_lines.py", "Two inline formulas of the plan section that crossed a line break: the group delay about the centre as a display equation, the roots' form on one line.", "Historical"),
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
