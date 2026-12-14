"""Inserts the section "The FIR filters' arithmetic, and further ways to speed it up" (section_fir_arithmetic.md beside
this script) into notes/framework/performance_review.md before "Repeating the measurements", adds the benchmark's
commands to that list, a pointer at the end of plan Section 64.6, and this folder's rows to scripts_archive/README.md.
Run once from the repository's root.
"""
from pathlib import Path

HERE = Path("notes/framework/scripts_archive/fir_speed")


def rewrite(rel, fn):
    p = Path(rel)
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = fn(raw.replace("\r\n", "\n"))
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", rel)


def once(s, a, b):
    assert s.count(a) == 1, (s.count(a), a[:70])
    return s.replace(a, b)


SECTION = (HERE / "section_fir_arithmetic.md").read_text(encoding="utf-8").strip("\n")

REPEAT = r"""

The FIR kernels' benchmark ("The FIR filters' arithmetic"), built from a Developer PowerShell, run nine times and
summarised (the summaries go to `research_records/fir_speed/medians.txt`, the figures by `fig_fir_kernels.py`):

```powershell
cl /nologo /O2 /std:c++17 /EHsc notes\framework\scripts_archive\fir_speed\bench_fir.cpp /Fe:bench_fir.exe
```

```powershell
1..9 | ForEach-Object { .\bench_fir.exe | Out-File -Encoding utf8 "notes\framework\research_records\fir_speed\bench_run_$_.txt" }
```

```powershell
& "C:\ProgramData\anaconda3\python.exe" notes\framework\scripts_archive\fir_speed\bench_medians.py
```"""


def review(s):
    s = once(s, "\n## Repeating the measurements\n", "\n" + SECTION + "\n\n## Repeating the measurements\n")
    s = once(s, "\nIt plays a 1 kHz tone at -20 dBFS through the default output.\n",
             "\nIt plays a 1 kHz tone at -20 dBFS through the default output." + REPEAT + "\n")
    return s


rewrite("notes/framework/performance_review.md", review)

rewrite("notes/framework/framework_plan.md", lambda s: once(
    s, "through stand-ins for the engine, not yet with a device playing an imported filter.\n",
    "through stand-ins for the engine, not yet with a device playing an imported filter. Further ways to make the FIR\n"
    "faster, measured on the development laptop (FMA, many outputs per pass, the linear-phase fold, AVX-512), are in\n"
    "performance_review.md, \"The FIR filters' arithmetic, and further ways to speed it up\".\n"))

ROWS = [
    ("fir_speed/bench_fir.cpp", "The FIR kernel benchmark of performance_review.md, \"The FIR filters' arithmetic\": the "
     "plain loop, the engine's AVX kernel, two to eight accumulators without and with FMA, AVX-512, the linear-phase "
     "fold and 32 outputs per pass without and with FMA, timed as `simd_checks --time` and checked against an exact "
     "sum. Stand-alone C++ (needs AVX2 and FMA).", "`../research_records/fir_speed/bench_run_*.txt`"),
    ("fir_speed/bench_medians.py", "The runs' minimum and median times, each variant's speed relative to the engine's "
     "kernel and FMA's gain within each kernel, taken within each run and summarised by the median over the runs.",
     "`../research_records/fir_speed/medians.txt`"),
    ("fir_speed/fig_fir_kernels.py", "Figures 6 and 7 of performance_review.md: the time per output frame against the "
     "FIR's length (minimum of the runs), and FMA's gain within each kernel.",
     "`performance_fir_kernels`, `performance_fir_fma`"),
    ("fir_speed/notes_fir_speed.py", "Inserts the section into performance_review.md with the benchmark's commands, a "
     "pointer at the end of plan Section 64.6, and these rows.", "Historical"),
    ("fir_speed/section_fir_arithmetic.md", "The text of performance_review.md's section \"The FIR filters' arithmetic, "
     "and what else makes it faster\", as inserted.", "Performance review"),
]


def readme(s):
    rows = "\n".join(f"| `{n}` | {d} | {o} |" for n, d, o in ROWS)
    return s.rstrip("\n") + "\n" + rows + "\n"


rewrite("notes/framework/scripts_archive/README.md", readme)
