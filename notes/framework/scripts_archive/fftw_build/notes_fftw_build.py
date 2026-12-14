"""Inserts framework_plan.md Section 73 (section73.md beside this script, its tables from
research_records/fftw_build/summary.txt, which fftw_summary.py writes) at the plan's end, marks the choices of
performance_review.md's "The FFT engines and zlib on the Linux computer" as decided and built, and adds this folder's
rows to scripts_archive/README.md. Run from the repository's root; it refuses to run twice.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = Path("notes/framework/framework_plan.md")
REVIEW = Path("notes/framework/performance_review.md")
README = Path("notes/framework/scripts_archive/README.md")
SUMMARY = Path("notes/framework/research_records/fftw_build/summary.txt")

REVIEW_ANCHOR = """3. The snapshots' deflate. HDF5's deflate filter calls zlib's interface (`H5Pset_deflate` at level 4 in
   `gateway/src/files_data.cpp`; the recorder writes its files without compression). zlib-ng built with its
   zlib-compatible interface could stand in for zlib there; libdeflate, which codes whole buffers through its own
   interface only (`libdeflate.h`), could not. Neither was measured on snapshot data, and a snapshot is written once,
   not continuously.
"""
REVIEW_ADDED = """
The user decided: FFTW in the engine and the gateway, its GPL being no problem for the releases, with measured plans
kept in a wisdom file and its SSE2 and AVX2 code; zlib-ng 2.2.4 at level 1 after the zero-run coding, slightly larger
pictures than libdeflate's being fine; the snapshots left as they are for now. Both are built (framework_plan.md,
Section 73): the engine's spectrum segment takes 1.8 to 2.0 times less time, and a default persistence picture is
sent in about half the bytes.
"""

ROWS = """| `fftw_build/fftwvar.cpp` | FFTW's planners compared (plan Section 73.1): for each length the time to plan with FFTW_ESTIMATE and FFTW_MEASURE, the time of a transform with each plan, and the difference of their outputs; FFTW_TIMELIMIT sets the planning time limit. | `../research_records/fftw_build/fftwvar_runs/run-*.txt` |
| `fftw_build/fftwvar.sh` | Builds FFTW 3.3.10 with CMake in four SIMD variants (none, SSE2, SSE2 and AVX2, SSE2, AVX and AVX2), records the library's size and the size it adds to a stripped program, and builds `fftwvar` against each. | `../research_records/fftw_build/fftwvar_runs/sizes.txt` |
| `fftw_build/welchbench_fftw.cpp` | The engine's spectrum segment (`welch_feed`, two channels) timed against its transforms alone, planned as the engine plans (measured with a wisdom file, or estimated with `off`), with the time of each length's first `welch_init`. | `../research_records/fftw_build/fftw_engine/welch_*.txt` |
| `fftw_build/measure_fftw_engine.sh` | On the Linux computer: builds the programs without FFTW and zlib-ng beside those with them and records both sizes; builds `welchbench_fftw` with pocketfft and with FFTW and runs it (pocketfft, FFTW without wisdom, from the wisdom, estimated). | `../research_records/fftw_build/fftw_engine/` |
| `fftw_build/fftw_summary.py` | Tables 147 to 149 of plan Section 73 from those runs (the medians of three runs). Argument: the records' folder. | `../research_records/fftw_build/summary.txt` |
| `fftw_build/fig_fftw_engine.py` | Figure 174 of plan Section 73: the spectrum segment's time over its length against the length, pocketfft and FFTW. | Figure 174, `framework_fftw_segment` |
| `fftw_build/notes_fftw_build.py` | Inserts plan Section 73 with its tables, marks the performance review's choices as decided and built, and adds these rows. | Historical |
| `fftw_build/section73.md` | The text of plan Section 73, as inserted (its tables as placeholders filled from `summary.txt`). | Plan |
"""


def main():
    plan = PLAN.read_text(encoding="utf-8")
    if "## 73. FFTW for the double-precision transforms" in plan:
        raise SystemExit("Section 73 is there already")
    tables = SUMMARY.read_text(encoding="utf-8").strip().split("\n\n")
    assert len(tables) == 3, "summary.txt: three tables expected"
    section = (HERE / "section73.md").read_text(encoding="utf-8").strip("\n")
    for key, table in zip(("TABLE_VARIANTS", "TABLE_SEGMENTS", "TABLE_SIZES"), tables):
        assert section.count(key) == 1, key
        section = section.replace(key, table.strip())
    PLAN.write_bytes((plan.rstrip("\n") + "\n\n" + section + "\n").encode("utf-8"))

    review = REVIEW.read_text(encoding="utf-8")
    assert review.count(REVIEW_ANCHOR) == 1, "the review's third choice"
    REVIEW.write_bytes(review.replace(REVIEW_ANCHOR, REVIEW_ANCHOR + REVIEW_ADDED).encode("utf-8"))

    readme = README.read_text(encoding="utf-8")
    assert "fftw_build/" not in readme
    README.write_bytes((readme.rstrip("\n") + "\n" + ROWS).encode("utf-8"))
    print("Section 73 inserted, the review's choices marked, and", ROWS.count("\n"), "rows added")


if __name__ == "__main__":
    main()
