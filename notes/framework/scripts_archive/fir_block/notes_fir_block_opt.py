"""Plan Section 71.6: the compiler's optimisation level on the Linux test computer, as the user asked (-O3 tried): the
Release build there was already -O3 (CMake's default for GCC), so it is compared with -O2 and with -O3 -march=native,
each checked and timed three times (research_records/fir_block/linux_O2 and linux_native). Adds the subsection after
71.5, before the plan's References, and this script's row. Run once from the repository's root.
"""
import sys
from pathlib import Path

HERE = Path("notes/framework/scripts_archive/fir_block")
sys.path.insert(0, str(HERE))
from timing_summary import read_run  # noqa: E402

REC = Path("notes/framework/research_records/fir_block")
BUILDS = [("-O2", REC / "linux_O2"), ("-O3", REC / "linux"), ("-O3 -march=native", REC / "linux_native")]
RUNS = {b: [read_run(f) for f in sorted(folder.glob("simd_time_run_*.txt"))] for b, folder in BUILDS}
KERNELS = [("dot scalar", "Plain loop, one output at a time"), ("dot AVX", "AVX dot product (plan Section 64)"),
           ("block SSE2", "Block, SSE2"), ("block AVX", "Block, AVX"),
           ("block AVX with FMA", "Block, AVX with FMA (chosen)")]


def tmin(b, k, t):
    return min(r[(k, t)] for r in RUNS[b] if (k, t) in r)


def cell(k, t):
    return " / ".join(f"{tmin(b, k, t):.3g}" if tmin(b, k, t) < 100 else f"{tmin(b, k, t):.0f}" for b, _ in BUILDS)


rows = ["| Kernel | 31 taps (ns) | 1023 taps (ns) | 4095 taps (ns) |", "|---|---|---|---|"]
rows += [f"| {name} | {cell(k, 31)} | {cell(k, 1023)} | {cell(k, 4095)} |" for k, name in KERNELS]
n2, n3, nn = (len(RUNS[b]) for b, _ in BUILDS)

TEXT = f"""### 71.6 The compiler's optimisation level does not change the chosen kernel

The user asked to try `-O3` on the Linux test computer. Its Release build already compiles with `-O3 -DNDEBUG`, CMake's
default for GCC, so the timings of Table 140 are `-O3`; the engine's diagnostics were built twice more there, with
`-DCMAKE_CXX_FLAGS_RELEASE="-O2 -DNDEBUG"` and with `-DCMAKE_CXX_FLAGS_RELEASE="-O3 -DNDEBUG -march=native"`, which lets GCC
use AVX2 and FMA everywhere instead of only in the kernels chosen at run time. Both built without a warning and passed
`simd_checks` (the 3744 exact cases) and `dsp_checks`, and each was timed {n2} and {nn} times
(`research_records/fir_block/linux_O2`, `linux_native`; {n3} runs of Table 140 for `-O3`).

{chr(10).join(rows)}

*Table 142. The Linux test computer: the time of one FIR output frame under `-O2` / `-O3` / `-O3 -march=native`, the
minimum over the runs.*

The kernel chosen, block AVX with FMA, takes the same time under all three ({cell("block AVX with FMA", 1023)} ns at 1023
taps), as do the block AVX kernel and the dot product up to 1023 taps: they are written with intrinsics, so the
compiler has little left to choose. What it generates itself moves: the plain loop and the SSE2 block kernel are up to
8 % slower under `-O2`, and under `-march=native` the dot product at 4095 taps is faster
({tmin("-O3", "dot AVX", 4095):.0f} against {tmin("-O3 -march=native", "dot AVX", 4095):.0f} ns); why was not examined, since
the filters no longer use it. `-march=native` also makes a program that stops
with an illegal instruction on a processor without this one's instructions, so the release builds keep their present
flags: `-O3` with GCC and `/O2` with MSVC, the kernels chosen at run time."""


def rewrite(rel, fn):
    p = Path(rel)
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = fn(raw.replace("\r\n", "\n"))
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", rel)


def plan(s):
    a = s.index("\n### 71.5 The checks\n")
    k = s.index("\n## References\n", a)
    return s[:k] + "\n" + TEXT + "\n" + s[k:]


rewrite("notes/framework/framework_plan.md", plan)
(HERE / "section71_6.md").write_text(TEXT + "\n", encoding="utf-8")
ROW = ("| `fir_block/notes_fir_block_opt.py` | Plan Section 71.6 and Table 142: the Linux build's -O3 (already the "
       "Release default) against -O2 and -O3 -march=native, checked and timed; the text as inserted in "
       "`section71_6.md`. | Plan |")
rewrite("notes/framework/scripts_archive/README.md", lambda s: s.rstrip("\n") + "\n" + ROW + "\n")
