"""Inserts performance_review.md's section "The FFT engines and zlib on the Linux computer" (the text in
section_fft_zlib.md beside this script) before "## Repeating the measurements", adds the benchmarks' commands at the end
of that section, and adds this folder's rows to scripts_archive/README.md. Run from the repository's root; it refuses
to run twice.
"""
from pathlib import Path

HERE = Path(__file__).resolve().parent
REVIEW = Path("notes/framework/performance_review.md")
README = Path("notes/framework/scripts_archive/README.md")

COMMANDS = r"""
The FFT and compression benchmarks ("The FFT engines and zlib on the Linux computer") run on a Linux computer, in a
folder holding the downloaded sources (`src/`), their installed builds (`inst/`), the files of
`scripts_archive/fft_zlib_bench` and the pictures (`pictures/`, written by `pictures_to_raw.py` from what
`persist_measure.py --save-pictures` kept), with a clone of the repository in `$HOME/scm-linux`; the comments of
`build_fftbench.sh` and `build_compbench.sh` give the libraries' build options. Three runs of each:

```sh
sh build_fftbench.sh && for i in 1 2 3; do MKL_THREADING_LAYER=SEQUENTIAL MKL_NUM_THREADS=1 ./bin/fftbench 8 22 > fft_run_$i.txt; MKL_THREADING_LAYER=SEQUENTIAL MKL_NUM_THREADS=1 ./bin/fftbench 4 7 > fft_small_$i.txt; done
```

```sh
sh build_compbench.sh && for k in 1 2 3; do for b in zero_runs zlib_system zlib_conda zng207 zng224 libdeflate brotli zstd lz4; do ./bin/comp_$b pictures > comp_run_${k}_$b.txt; done; done
```

```sh
g++ -O3 -DNDEBUG -std=c++17 -I$HOME/scm-linux/engine/src -I$HOME/scm-linux/engine/third_party/pocketfft welchbench.cpp $HOME/scm-linux/engine/src/spectrum.cpp $HOME/scm-linux/engine/src/fft.cpp -o bin/welchbench && for i in 1 2 3; do ./bin/welchbench > welch_run_$i.txt; done
```

With the outputs in `research_records/fft_zlib_bench`, the summaries, the tables and Figures 8 and 9:

```powershell
& "C:\ProgramData\anaconda3\python.exe" notes\framework\scripts_archive\fft_zlib_bench\fft_summary.py notes\framework\research_records\fft_zlib_bench
```

```powershell
& "C:\ProgramData\anaconda3\python.exe" notes\framework\scripts_archive\fft_zlib_bench\comp_summary.py notes\framework\research_records\fft_zlib_bench
```

```powershell
& "C:\ProgramData\anaconda3\python.exe" notes\framework\scripts_archive\fft_zlib_bench\make_tables.py notes\framework\research_records\fft_zlib_bench
```

```powershell
& "C:\ProgramData\anaconda3\python.exe" notes\framework\scripts_archive\fft_zlib_bench\fig_fft_zlib.py
```
"""

ROWS = """| `fft_zlib_bench/fftbench.cpp` | The FFT benchmark of performance_review.md, "The FFT engines and zlib on the Linux computer": the forward real transform of N doubles, one thread, N = 2^4 to 2^22, through pocketfft as the engine calls it (and without the reordering), FFTW 3.3.10, PFFFT, KissFFT and MKL 2025.0, each checked against pocketfft. | `../research_records/fft_zlib_bench/fft_run_*.txt`, `fft_small_*.txt` |
| `fft_zlib_bench/build_fftbench.sh` | Builds `fftbench` on the Linux computer against the engine's `fft.cpp`, the static FFTW and PFFFT, KissFFT compiled for double and Anaconda's MKL; its comments give the libraries' build options. | Reusable |
| `fft_zlib_bench/compbench.cpp` | The persistence pictures' coding: the gateway's zero-run coder against deflate (zlib, zlib-ng, libdeflate), brotli, zstd and LZ4, each on the raw picture and after the zero-run coding, every coding decoded and compared; one library per build. | `../research_records/fft_zlib_bench/comp_run_*.txt` |
| `fft_zlib_bench/build_compbench.sh` | Builds `compbench` once per library (Ubuntu's zlib 1.3, Anaconda's zlib 1.3.2, zlib-ng 2.0.7, libdeflate 1.22, brotli 1.2.0, zstd 1.5.7 and LZ4 1.9.4, and zlib-ng 2.2.4 built for it). | Reusable |
| `fft_zlib_bench/pictures_to_raw.py` | Writes the pictures that `persist_measure.py --save-pictures` kept (`.npz`) as raw bytes with an index, as `compbench` reads them. Arguments: the folder of `.npz`, the output folder. | Reusable |
| `fft_zlib_bench/welchbench.cpp` | The time of one segment of the engine's Welch spectrum (`welch_feed`, two channels, HFT144D, with and without the vector average) against its transforms alone. | `../research_records/fft_zlib_bench/welch_run_*.txt` |
| `fft_zlib_bench/fft_summary.py` | The FFT runs' medians, spreads and speeds against pocketfft, and the share of a core the transforms take for the spectrum's and the spectrogram's settings. Argument: the records' folder. | `../research_records/fft_zlib_bench/summary.txt` |
| `fft_zlib_bench/comp_summary.py` | The compression runs' medians for every case, library, level and input, with the sizes against the zero-run coding's and the share of a core at 10 pictures a second. Argument: the records' folder. | `../research_records/fft_zlib_bench/comp_summary.txt` |
| `fft_zlib_bench/make_tables.py` | The section's FFT, coding and spectrum-segment tables as markdown, from the runs, so that no number is copied by hand. Argument: the records' folder. | Performance review |
| `fft_zlib_bench/fig_fft_zlib.py` | Figures 8 and 9 of performance_review.md: the FFT libraries' time over N log2 N against N, and the coded picture against the time to code it. | `performance_fft_engines`, `performance_picture_coding` |
| `fft_zlib_bench/notes_fft_zlib.py` | Inserts the section, its commands under "Repeating the measurements" and these rows. | Historical |
| `fft_zlib_bench/section_fft_zlib.md` | The text of the section "The FFT engines and zlib on the Linux computer", as inserted. | Performance review |
"""


def main():
    review = REVIEW.read_text(encoding="utf-8")
    if "## The FFT engines and zlib on the Linux computer" in review:
        raise SystemExit("the section is there already")
    section = (HERE / "section_fft_zlib.md").read_text(encoding="utf-8").strip("\n")
    anchor = "## Repeating the measurements"
    assert review.count(anchor) == 1
    review = review.replace(anchor, section + "\n\n" + anchor)
    review = review.rstrip("\n") + "\n" + COMMANDS
    REVIEW.write_bytes(review.encode("utf-8"))
    readme = README.read_text(encoding="utf-8")
    assert "fft_zlib_bench/" not in readme
    readme = readme.rstrip("\n") + "\n" + ROWS
    README.write_bytes(readme.encode("utf-8"))
    print("inserted the section, the commands and", ROWS.count("\n"), "rows")


if __name__ == "__main__":
    main()
