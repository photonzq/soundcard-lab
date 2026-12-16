"""Plan Section 85 (Eqs. 318 to 322, Table 192, Figure 215): appends section85.md to framework_plan.md, adds the
reference [X1] after [WB3], and adds this folder's rows to scripts_archive/README.md. Each file keeps its own line
endings. Refuses to run twice.

Run:  python notes_cross_gain.py <repository root>
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent

X1 = ('- [X1] E. Rubiola, F. Vernotte, "The cross-spectrum experimental method", arXiv:1003.0113v1 (2010): Section 6.2.1\n'
      '  (the magnitude of the averaged cross-spectrum for uncorrelated noise, $\\sqrt{\\pi/(4m)}\\sqrt{G_{aa}G_{bb}}$).\n'
      '  https://arxiv.org/abs/1003.0113\n')

README = """
## Inputs of unequal gain or opposite polarity in the cross-spectrum (`cross_spectrum/`, plan Section 85)

| Script | What it did | Status |
|---|---|---|
| `cross_spectrum/cross_gain_polarity.py` | Two inputs 10 dB apart in gain, the second in phase or inverted, on synthetic float32 frames through the program's formulas: the averaged cross-spectrum of `spectrum.cpp` against `scipy.signal.csd`, the cross row's magnitude and real part of `live.cpp`, the page's cross offset (`crossOffset`), the residue against Eq. (321), the correlation and phase transform of `welch_correlation` and the gateway's peak finder (`meas_correlation_peak`); prints Table 192 and 16 checks, draws Figure 215. | `framework_cross_gain` |
| `cross_spectrum/section85.md` | The text of plan Section 85, as inserted. | Plan |
| `cross_spectrum/display_blocks_s85.py` | Rewrote `section85.md`'s display equations as blocks with `$$` on their own lines, the wide ones split with `aligned` or `gathered`; run before the insertion. | Historical |
| `cross_spectrum/notes_cross_gain.py` | Inserts plan Section 85 from `section85.md`, the reference [X1] and these rows. Argument: the repository root. | Historical |
"""


def read(path):
    raw = path.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in raw else "\n"
    return raw.replace("\r\n", "\n"), nl


def write(path, text, nl):
    path.write_bytes(text.replace("\n", nl).encode("utf-8"))


def main():
    root = Path(sys.argv[1])
    plan_path = root / "notes" / "framework" / "framework_plan.md"
    readme_path = root / "notes" / "framework" / "scripts_archive" / "README.md"
    section = (HERE / "section85.md").read_text(encoding="utf-8").replace("\r\n", "\n")

    plan, nl = read(plan_path)
    if "\n## 85. " in plan or "- [X1] " in plan:
        sys.exit("Section 85 or [X1] is already in the plan")
    wb3 = plan.index("\n- [WB3] ")
    end = plan.index("\n\n", wb3 + 1)  # the entry ends at the blank line before the next heading
    plan = plan[:end + 1] + X1 + plan[end + 1:]
    plan = plan.rstrip("\n") + "\n\n" + section.rstrip("\n") + "\n"
    write(plan_path, plan, nl)

    readme, rnl = read(readme_path)
    if "`cross_spectrum/" in readme:
        sys.exit("the README already has the rows")
    readme = readme.rstrip("\n") + "\n" + README
    write(readme_path, readme, rnl)
    print("Section 85, [X1] and the README rows inserted")


if __name__ == "__main__":
    main()
