"""Figure of plan Section 183 (framework_plan.md): the two bench setups that the benchmarks against commercial lock-in
amplifiers need and that the spectra of notes/lockin_performance.md cannot replace.
  framework_lockin_benchmark_setups: (top) a calibrated source, a generator through a low-pass filter into one input
      of the E2x2, with a true-rms voltmeter across the input: the factor K in volts per full-scale unit at the gain
      under test, the gain's accuracy, the largest clean input and the input's own distortion; a 50 ohm termination in
      place of the source gives the noise and the pickup in volts. (bottom) two tones: the E2x2's own output tone at
      the reference frequency through an attenuator, and a generator's interferer through a notch at the reference
      frequency, summed by a resistive adder into the input: the dynamic reserve and the harmonic rejection.
Diagram with flow_style.py (its layout check must pass); no numbers in the diagram. The PNG goes into figures/, the
PDF into the git-ignored research_records/lockin_benchmarks/local/ (only the PNG the plan embeds is kept in git).
Run:  python fig_lockin_benchmark_setups.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # flow_style.py, in the archive's top folder
import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "lockin_benchmarks" / "local"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "bench": ("Bench instrument", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "passive": ("Passive network", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "hw": ("The E2x2", COLORS["neutral"], "#FFFFFF", "-"),
    "program": ("The program", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
})
flow_style.LINES["data"] = ("Signal",) + flow_style.LINES["data"][1:]


def setups():
    d = Diagram(cols=5, rows=4, cell_w=1.08, cell_h=0.74, gap_x=0.26, gap_y=0.50, margin=0.26, top_extra=0.08,
                bottom_extra=0.14, legend_rows=2, legend_ncol=3)
    # The calibrated source.
    d.block("gen", 0, 0, "Generator", ["a sine at the", "level under test"], role="bench")
    d.block("lpf", 1, 0, "Low-pass filter", ["removes the", "generator's", "harmonics"], role="passive")
    d.block("in1", 2, 0, "E2x2 input", ["at the gain", "under test"], role="hw")
    d.block("prog1", 3, 0, "The program", ["spectrum and", "lock-in"], role="program")
    d.block("dmm", 1, 1, "Voltmeter", ["true rms, across", "the input: the", "level in volts"], role="bench")
    d.block("term", 3, 1, "Termination", ["in the source's", "place: noise and", "pickup in volts"],
            role="passive")
    d.link("gen", "lpf")
    d.link("lpf", "in1")
    d.link("in1", "prog1")
    d.link("lpf", "dmm", sa="b", sb="t")
    d.link("term", "in1", sa="l", sb="b", kind="optional",
           via=[(d.blocks["in1"].side("b")[0], d.blocks["term"].side("l")[1])])
    # The two tones.
    d.block("out", 0, 2, "E2x2 output", ["the weak tone at", "the reference", "frequency"], role="hw")
    d.block("att", 1, 2, "Attenuator", ["a known ratio"], role="passive")
    d.block("add", 2, 2, "Resistive adder", ["sums the", "two tones"], role="passive")
    d.block("in2", 3, 2, "E2x2 input", ["at the gain", "under test"], role="hw")
    d.block("prog2", 4, 2, "The program", ["lock-in on the", "output's own tone"], role="program")
    d.block("gen2", 0, 3, "Generator", ["the interferer,", "off the reference"], role="bench")
    d.block("notch", 1, 3, "Notch filter", ["removes the", "interferer's noise", "at the reference"], role="passive")
    d.link("out", "att")
    d.link("att", "add")
    d.link("add", "in2")
    d.link("in2", "prog2")
    d.link("gen2", "notch")
    d.link("notch", "add", sa="r", sb="b", via=[(d.blocks["add"].side("b")[0], d.blocks["notch"].side("r")[1])])
    d.group(["gen", "lpf", "in1", "prog1", "dmm", "term"], "A calibrated source: the level in volts, the gain's "
            "accuracy, the largest input, the input's distortion", pad=0.21)
    d.group(["out", "att", "add", "in2", "prog2", "gen2", "notch"], "Two tones: the dynamic reserve and the "
            "harmonic rejection", pad=0.21)
    return d


def main():
    d = setups()
    d.legend()
    problems = d.save(LOCAL / "framework_lockin_benchmark_setups")
    png = LOCAL / "framework_lockin_benchmark_setups.png"
    FIG.mkdir(parents=True, exist_ok=True)
    (FIG / png.name).write_bytes(png.read_bytes())
    png.unlink()
    print(f"framework_lockin_benchmark_setups: {len(problems)} layout problems; PNG in {FIG}, PDF in {LOCAL}")


if __name__ == "__main__":
    main()
