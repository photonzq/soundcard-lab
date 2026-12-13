"""Pages on weak computers, the documents beside the review: interfaces.md Section 9.7 gets the rule that a resized
plot is drawn at once, and the archive gets the rows of this work's scripts. Keeps each file's line ends; skips what
is there.

    python weak_pages_docs.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])


def edit(rel, fn):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    t = fn(s)
    if t == s:
        print(f"{rel}: unchanged")
        return
    p.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print(f"{rel}: edited")


RESIZE = ("A plot whose canvas was resized is drawn at once, in the resize observer's callback, rather than in the next "
          "frame the\nsetting allows (`request.now` of the scheduler): a resize empties the canvas, and the browser runs "
          "resize observers\nafter the frame's animation-frame callbacks, so a plot left for the next frame showed empty "
          "for a frame, and for as\nlong as a window or a separator was dragged. Only the resized plot is drawn then.\n")


def interfaces(s):
    if "`request.now`" in s:
        return s
    start = s.index("### 9.7 ")
    end = s.index("\n## 10. ", start)
    return s[:end] + "\n" + RESIZE + s[end:]


ROWS = [
    ("perf/resize_draw_now.py", "display.js's scheduler gets request.now(which), and every page's resize hook draws "
     "the resized plot at once (interfaces.md, Section 9.7). Argument: the frontend folder.", "Historical"),
    ("perf/weak_pages_docs.py", "interfaces.md Section 9.7's rule for a resized plot, and these rows. Argument: the "
     "repository root.", "Historical"),
    ("perf/weak_pages_section.py", "Adds the measured part of \"The pages on weak computers\" to performance_review.md, "
     "at the end of that section, from its draft parts. Refuses when present. Arguments: the repository root and the "
     "parts.", "Historical"),
    ("perf/weak_nuc_runs.sh", "The review's measurements on the Linux mini PC before the changes: every page with the "
     "CPU profile, four pages with the browser's trace, the Lock-in page with a long history, the main page on the GPU, "
     "and the main page at clocks of 4000, 2000, 1200 and 800 MHz. Arguments: the source tree, the engine build, the "
     "gateway program and an output folder.", "Reusable"),
    ("perf/weak_nuc_runs_after.sh", "The same after the changes, with the plots' redraws capped at 30 and 15 a "
     "second, a display of density 2 with and without low-power drawing, the clock sweep with the cap of 15, and the "
     "engine recorded by perf with the persistence on. Same arguments.", "Reusable"),
    ("perf/weak_results_tables.py", "The tables of the review's section from the result folders of weak_nuc_runs.sh "
     "and weak_nuc_runs_after.sh: every page before and after, the main page's display settings, the browser's trace "
     "and the clock sweeps, as markdown. Arguments: the two folders.", "Reusable"),
    ("perf/fig_weak_clocks.py", "Figure 3 of performance_review.md: the main page on the Linux mini PC with the "
     "processor's clock capped at 4000, 2000, 1200 and 800 MHz, the renderer's main thread and the browser's processes "
     "before the changes, after them and after them with at most 15 redraws a second. Arguments: the three summary.json "
     "files perf_matrix.py wrote, then the figures folder.", "Reusable"),
    ("perf/engine_perf_record.sh", "The engine's time by function with Linux's perf while perf_profile.py measures a "
     "page (needs kernel.perf_event_paranoid at 1 or less). Arguments: the source tree, the engine build, the gateway "
     "program, an output folder, a name, then perf_profile.py's options.", "Reusable"),
    ("perf/engine_simd_bench.cpp", "The first timing of the persistence encoding (as built, written to vectorise, "
     "with the peak kept) and of the lock-in's exact oscillator against a rotator, with the bytes and sums compared; "
     "engine_diagnostics/simd_checks.cpp times the engine's own kernels. Arguments: width and height.", "Historical"),
    ("perf/engine_simd_bench.sh", "Builds engine_simd_bench.cpp with the release flags, with -fno-math-errno and with "
     "-march=x86-64-v3, runs each, and lists which loops of persistence.cpp the compiler vectorised. Arguments: the "
     "engine folder, an output folder, width and height.", "Historical"),
]


def archive_readme(s):
    new = [f"| `{n}` | {d} | {kind} |" for n, d, kind in ROWS if f"| `{n}` |" not in s]
    if not new:
        return s
    lines = s.split("\n")
    last = max(i for i, line in enumerate(lines) if line.startswith("| `perf/"))
    return "\n".join(lines[:last + 1] + new + lines[last + 1:])


edit("notes/framework/interfaces.md", interfaces)
edit("notes/framework/scripts_archive/README.md", archive_readme)
