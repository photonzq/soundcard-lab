"""The scripts archive's index: the rows of fft_wisdom's scripts (framework_plan.md, Section 98.8) after the section's
commit_section98.py row, and the figure script's row naming Figure 259 too. insert_rows(text) works on the index's
text; run as a script it edits the index in place. Run from the repository's root."""
import pathlib

ANCHOR = "| `fft_measure_stall/commit_section98.py` |"
FIG_OLD = "| `fig_fft_measure_stall.py` | Figures 251 to 257 of the plan:"
FIG_NEW = ("| `fig_fft_measure_stall.py` | Figures 251 to 257 and 259 of the plan (259: the design built, `fft_wisdom` "
           "before the engine):")
ROWS = [
    ("edit_fft_wisdom_tool.py", "`fft.cpp` and `fft.h`: nothing measured while a program runs (a reused plan from the wisdom, the file read again once, else estimated with a console line), `fft_measure_lengths` with its console lines; the engine's and the gateway's start lines and help, the gateway reading the engine's file; `fft_wisdom` built with FFTW only and installed in `bin/`. Run from the repository root.", "Historical"),
    ("edit_runners_fft_wisdom.py", "The launcher (Windows and Linux), `start.ps1` and `start.sh` run `fft_wisdom` before the engine when it lies beside it and no engine runs, with the engine's `--fftw-wisdom FILE`, not with `off`; a stop during it starts nothing. Run from the repository root.", "Historical"),
    ("edit_packaging_fft_wisdom.py", "The package checks find `bin/fft_wisdom` and run it before their cases, a second run measuring nothing; `build.ps1` and `build.sh` start it with `--help` with the programs when FFTW is linked. Run from the repository root.", "Historical"),
    ("edit_fft_checks_wisdom.py", "`fft_checks.cpp`: the wisdom checks for the rule that only `fft_measure_lengths` measures. Run from the repository root.", "Historical"),
    ("docs_fft_wisdom.py", "The package READMEs (the first start measures for about a minute; `bin/` holds `fft_wisdom`), `BUILDING.md`'s package, `engine/README.md` and `gateway/README.md` on the wisdom file. Run from the repository root.", "Historical"),
    ("build_launcher_check.ps1", "Compiles the launcher and `fft_wisdom` in the Windows package's build tree (preset `package-windows`), installing and running nothing. Argument: the repository root.", "Kept"),
    ("section98_tail.md", "The text of plan Sections 98.6 to 98.8, as inserted in place of 98.6 and 98.7.", "Plan"),
    ("readme_fft_wisdom.py", "These rows. Run from the repository root.", "Historical"),
    ("commit_fft_wisdom.py", "Commits `fft_wisdom` in two steps, `code` and `notes`, each blob from an ordinary read of the file and keeping its mode, the index as HEAD's plus these rows, through a temporary index. Argument: code or notes. Run from the repository root.", "Historical"),
]


def insert_rows(text):
    if "fft_measure_stall/readme_fft_wisdom.py" in text:
        raise SystemExit("the rows are there already")
    lines = text.split("\n")
    at = [i for i, l in enumerate(lines) if l.startswith(ANCHOR)]
    if len(at) != 1 or sum(1 for l in lines if l.startswith(FIG_OLD)) != 1:
        raise SystemExit("the anchor rows not found once")
    rows = [f"| `fft_measure_stall/{n}` | {w} | {st} |" for n, w, st in ROWS]
    lines = lines[:at[0] + 1] + rows + lines[at[0] + 1:]
    return "\n".join(l.replace(FIG_OLD, FIG_NEW) if l.startswith(FIG_OLD) else l for l in lines)


if __name__ == "__main__":
    p = pathlib.Path("notes/framework/scripts_archive/README.md")
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    t = insert_rows(raw.decode("utf-8").replace("\r\n", "\n"))
    p.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print(len(ROWS), "rows")
