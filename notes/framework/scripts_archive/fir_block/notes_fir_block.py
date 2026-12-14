"""Inserts plan Section 71 (section71.md beside this script, its timing and check tables made below from the runs)
before the plan's References, marks the first choice of performance_review.md's "The choices left to the user" as
built, and adds this folder's rows to scripts_archive/README.md. Run once from the repository's root after
timing_summary.py has written both folders' summaries.
"""
import statistics
import sys
from pathlib import Path

HERE = Path("notes/framework/scripts_archive/fir_block")
sys.path.insert(0, str(HERE))
from timing_summary import LENGTHS, read_run  # noqa: E402

REC = Path("notes/framework/research_records/fir_block")
MACHINES = {"laptop": REC, "linux": REC / "linux"}
RUNS = {m: [read_run(f) for f in sorted(folder.glob("simd_time_run_*.txt"))] for m, folder in MACHINES.items()}


def tmin(m, k, t):
    return min(r[(k, t)] for r in RUNS[m] if (k, t) in r)


def paired(m, k, t, base="dot AVX"):
    return statistics.median(r[(base, t)] / r[(k, t)] for r in RUNS[m] if (k, t) in r and (base, t) in r)


ROWS = [("dot scalar", "Plain loop, one output at a time (before plan Section 64)"),
        ("dot AVX", "AVX dot product, one output at a time (plan Section 64)"),
        ("block SSE2", "Block, SSE2, 16 outputs per pass"),
        ("block AVX", "Block, AVX, 32 outputs per pass"),
        ("block AVX with FMA", "Block, AVX with FMA, 32 outputs per pass (chosen)")]


def fmt(v):
    return f"{v:.3g}" if v < 100 else f"{v:.0f}"


def table(m):
    lines = ["| Kernel | " + " | ".join(f"{t} taps" for t in LENGTHS) + " |", "|---|" + "---|" * len(LENGTHS)]
    for k, name in ROWS:
        lines.append(f"| {name} | " + " | ".join(f"{fmt(tmin(m, k, t))} ({paired(m, k, t):.2f})" for t in LENGTHS)
                     + " |")
    return "\n".join(lines)


B = "block AVX with FMA"
g = {m: {t: paired(m, B, t) for t in LENGTHS} for m in MACHINES}
fma = {m: {t: statistics.median(r[("block AVX", t)] / r[(B, t)] for r in RUNS[m]) for t in LENGTHS} for m in MACHINES}
tl = {m: {t: tmin(m, B, t) for t in LENGTHS} for m in MACHINES}
NL, NX = len(RUNS["laptop"]), len(RUNS["linux"])


def gains(m):
    return ", ".join(f"{g[m][t]:.1f}" for t in LENGTHS[:-1]) + f" and {g[m][LENGTHS[-1]]:.1f}"


def fmas(m):
    return ", ".join(f"{fma[m][t]:.2f}" for t in LENGTHS[:-1]) + f" and {fma[m][LENGTHS[-1]]:.2f}"


TIMING = f"""`engine/diagnostics/simd_checks --time` now times the block kernels beside the dot product: 4096 outputs in blocks
of 256, as the filters run them, one channel, 64-bit floats, the median of seven repetitions after a warm-up. It was run
{NL} times on the development laptop (Intel Core i7-1185G7, Windows, MSVC 19.52) and {NX} times on the Linux test
computer (Intel Core i7-7567U, GCC 13.3), the raw output in `research_records/fir_block/simd_time_run_*.txt` and
`research_records/fir_block/linux/`. The laptop was in use, so the tables give the minimum time over the runs, the
estimate of the time undisturbed by other programs, and the speed relative to Section 64's kernel taken within each
run, where all kernels are timed within seconds of each other, as the median over the runs
(`scripts_archive/fir_block/timing_summary.py`, `summary.txt` in each folder).

{table("laptop")}

*Table 139. The development laptop: the time of one FIR output frame in ns, the minimum over {NL} runs, and in brackets
the speed relative to Section 64's AVX dot product, the median of the ratios taken within each run.*

{table("linux")}

*Table 140. The Linux test computer, as Table 139, over {NX} runs.*

![Figure 172](figures/framework_fir_block.png)

*Figure 172. The time of one FIR output frame against the FIR's length for the kernels of Tables 139 and 140, the
minimum over the runs: (a) the development laptop, (b) the Linux test computer.*

The kernel chosen on both computers, AVX with FMA, is {gains("laptop")} times as fast as Section 64's kernel at 31,
255, 1023 and 4095 taps on the laptop, and {gains("linux")} times on the Linux computer. From 255 taps on this is
in line with the benchmark of performance_review.md (2.3 to 4.6 times on the laptop); at 31 taps the gain is larger
here because the dot product's timing calls the kernel once for every output, which a block does once for 256. FMA's own share, the block AVX row against the block AVX with
FMA row within each run, is {fmas("laptop")} times on the laptop and {fmas("linux")} on the Linux computer. By plan
Eq. (248), $\\eta = t_\\mathrm{{frame}}\\, f_s$, a streaming source with the 1023 taps the streaming kinds allow now takes
${tl["laptop"][1023]:.1f}\\ \\mathrm{{ns}} \\times 48\\,000\\ \\mathrm{{s^{{-1}}}} = {tl["laptop"][1023] * 0.0048:.2f}\\ \\%$
of a core at 48 kHz on the laptop ({tl["laptop"][1023] * 0.0192:.2f} % at 192 kHz), and
${tl["linux"][1023]:.1f}\\ \\mathrm{{ns}} \\times 48\\,000\\ \\mathrm{{s^{{-1}}}} = {tl["linux"][1023] * 0.0048:.2f}\\ \\%$ on the
Linux computer ({tl["linux"][1023] * 0.0192:.2f} % at 192 kHz); an input channel with the input filter's 255 taps takes
{tl["laptop"][255] * 0.0048:.3f} % and {tl["linux"][255] * 0.0048:.3f} % at 48 kHz. The plain loop over blocks (the
scalar kind, which `simd_checks` prints too) is no faster than one output at a time, since without vectors there is
nothing to share; it is the reference only."""

CHECKS = """| Check | What it shows | Result |
|---|---|---|
| `engine/diagnostics/simd_checks` | Every kind of `vk_fir_block` against its exact reference (the plain loop in tap order, or the chain of `std::fma` in tap order for the fused kinds) at 52 lengths from 0 to 4095 taps and 18 block sizes around each group's width; nothing written past the block; a stream of 1500 outputs cut into blocks of 1 to 257 frames | 4 kinds on each computer, 3744 cases, all exact, on Windows (MSVC) and Linux (GCC) |
| `engine/diagnostics/dsp_checks` | A generator stream (sections, a parallel group, 256 taps) run a block at a time, cut into 1 to 8193 frames over 30000 frames, against one frame at a time; `gf_stream_block` against the per-frame formula of Section 31 written out as the reference, with a cross-fade from a 600-tap filter and the source's end after it and inside it | No frame differs, on both computers |
| `engine/diagnostics/input_filter_check.py` | Two channels with a second-order high-pass at 50 Hz and 255 taps through 52 packets of 1 to 4096 frames, against SciPy's sosfilt from the steady state and a direct convolution | Largest error $1.5 \\times 10^{-8}$ against $2 \\times 10^{-7}$ (32-bit output), on both computers |
| The streaming checks of `dsp_checks` (noise, a 256-tap FIR that is not symmetric, a sweep and its free response) and the other engine checks | The render loop's blocks against the offline filter; nothing else changed | All 12 check programs pass on both computers |
| The gateway's 30 check programs and the 24 page checks (laptop) | The engine's header change compiles into the gateway; nothing else changed | All passed |

*Table 141. The checks of the FIR over blocks.*"""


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


section = (HERE / "section71.md").read_text(encoding="utf-8").strip("\n")
section = once(section, "TIMING_TABLE", TIMING)
section = once(section, "CHECKS_TABLE", CHECKS)
(HERE / "section71.md").write_text(section + "\n", encoding="utf-8")


def plan(s):
    k = s.rindex("\n## References\n")
    return s[:k] + "\n" + section + "\n" + s[k:]


rewrite("notes/framework/framework_plan.md", plan)
rewrite("notes/framework/performance_review.md", lambda s: once(
    s, "   kernel, measured; the render and capture loops filter blocks; no added latency; rounding as the plain loop.\n",
    "   kernel, measured; the render and capture loops filter blocks; no added latency; rounding as the plain loop.\n"
    "   Built in both filters (plan Section 71).\n"))

ARCH = [
    ("fir_block/gen_filter_block.py", "The generator's streaming FIR over blocks: a linear history (`kGfHistoryRoom`), "
     "`gf_stream_run_block` and `gf_stream_block`, the per-frame functions through the block form (plan Section 71).",
     "Historical"),
    ("fir_block/generator_block.py", "The render loop hands the streaming filter blocks of up to 256 frames: the "
     "sources of `gen_render` and the stream source.", "Historical"),
    ("fir_block/input_filter_block.py", "The input filter over pieces of up to 256 frames per channel: a linear history "
     "(`kFilterHistoryRoom`), `run_channel_block`, the new `write_range`.", "Historical"),
    ("fir_block/dsp_checks_blocks.py", "`dsp_checks`: a stream a block at a time against one frame at a time, and "
     "`gf_stream_block` against the per-frame formula with a cross-fade and the source's end.", "Historical"),
    ("fir_block/simd_checks_block.py", "`simd_checks`: every kind of `vk_fir_block` against its exact reference, the "
     "same output however a stream is cut, its timings; no contraction for the checks and `gen_filter.cpp` outside "
     "MSVC.", "Historical"),
    ("fir_block/input_filter_check_blocks.py", "`input_filter_check.py`'s case of two channels through packets of 1 to "
     "4096 frames.", "Historical"),
    ("fir_block/timing_summary.py", "The minimum and median FIR times of the `simd_checks --time` runs and each "
     "kernel's speed relative to plan Section 64's, taken within each run.",
     "`../research_records/fir_block/summary.txt`, `linux/summary.txt`"),
    ("fir_block/fig_fir_block.py", "Figure 172 of plan Section 71: the time per output frame against the FIR's length "
     "on the laptop and the Linux computer, for the plain loop, Section 64's kernel and the block kernels.",
     "Figure 172, `framework_fir_block`"),
    ("fir_block/renumber_section_71.py", "The section became 71 (main's last was 70): the lines this work added now "
     "cite 71 instead of 72.", "Historical"),
    ("fir_block/notes_fir_block.py", "Inserts plan Section 71 with Tables 139 to 141, marks the review's first choice "
     "as built, and adds these rows.", "Historical"),
    ("fir_block/section71.md", "The text of plan Section 71, as inserted.", "Plan"),
]


def readme(s):
    return s.rstrip("\n") + "\n" + "\n".join(f"| `{n}` | {d} | {o} |" for n, d, o in ARCH) + "\n"


rewrite("notes/framework/scripts_archive/README.md", readme)
