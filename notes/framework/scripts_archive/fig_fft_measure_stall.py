"""Figures of the plan's section on a long FFT's first measurement holding the engine's loop (framework_plan.md,
Section 98): one flow diagram for the design as it is and for each way out that the section weighs.
  framework_fftm_now: the measured plan made in the control loop, which waits for FFTW's measurement (bad: the loop
      answers nothing, beats no heartbeat and publishes nothing while it measures).
  framework_fftm_estimate: lengths above a set length planned by FFTW's estimate, never measured (good: no wait at a
      long length; its transforms run a little slower).
  framework_fftm_timelimit: FFTW's planning time limit (bad: a measurement cut short gives the estimated plan, after
      waiting for the limit).
  framework_fftm_thread: an estimated plan at once, a measuring thread, the measured plan swapped in later (limited:
      every other plan waits for FFTW's one planner while it measures).
  framework_fftm_process: an estimated plan at once, the engine started again as a measuring helper that writes the
      wisdom, the length planned from it later (good: nothing waits; a helper process and its hand-over to build).
  framework_fftm_ahead: every length measured ahead, at a step the user starts (limited: a length used before it
      still waits).
  framework_fftm_beat: a heartbeat from a thread of its own (bad: the gateway sees a beat while the loop answers
      nothing and loses input).
  framework_fftm_tool: the design built (98.8): fft_wisdom, run by the launcher and the start scripts before the
      engine, measures the lengths the wisdom file lacks; the engine and the gateway plan from the file and estimate a
      length it lacks (good, chosen).
Diagrams with flow_style.py (the layout check must pass); no numbers in the diagrams. The PNGs go into figures/, the
PDFs are removed (only the PNG a note embeds is kept).
Run:  python fig_fft_measure_stall.py [figure name ...]   (all of them without a name)
"""
import sys
from pathlib import Path

import flow_style
from flow_style import COLORS, Diagram, _tint

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "gw": ("Gateway", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "loop": ("Engine's control loop", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "fftw": ("FFTW's planner and wisdom", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "other": ("Another thread or process", COLORS["brown_accent"], _tint(COLORS["brown_accent"], 0.86), "-"),
    "limit": ("Where the design is limited", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("Commands, plans or wisdom",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Waiting or timing",) + flow_style.LINES["control"][1:]

# a legend of two columns: three columns leave the canvas of a diagram four cells wide
GRID = dict(cell_w=1.08, cell_h=0.86, gap_x=0.34, gap_y=0.46, legend_rows=3, legend_ncol=2, top_extra=0.06)


def now():
    d = Diagram(cols=4, rows=2, verdict="As built: the loop waits for the whole measurement, once per length on a "
                "computer", verdict_kind="bad", **GRID)
    d.block("gw", 0, 0, "Gateway", ["sends a new", "FFT length"], role="gw")
    d.block("loop", 1, 0, "Control loop", ["the spectrum", "asks for a", "measured plan"], role="loop")
    d.block("plan", 2, 0, "FFTW measures", ["times the", "candidate", "algorithms"], role="fftw")
    d.block("wis", 3, 0, "Wisdom file", ["the plan kept", "for every later", "use and run"], role="fftw")
    d.block("stop", 1, 1, "Loop held", ["no replies, no", "heartbeat, no", "results"], role="limit")
    d.block("lost", 2, 1, "Input ring", ["overwritten past", "its length: a", "gap in the views"], role="limit")
    d.link("gw", "loop", sa="r", sb="l")
    d.link("loop", "plan", sa="r", sb="l")
    d.link("plan", "wis", sa="r", sb="l")
    d.link("loop", "stop", sa="b", sb="t", kind="control")
    d.link("stop", "lost", sa="r", sb="l", kind="control")
    return d


def estimate():
    d = Diagram(cols=4, rows=2, verdict="Good: no wait at a long length; its transforms run a little slower",
                verdict_kind="good", **GRID)
    d.block("gw", 0, 0, "Gateway", ["sends a new", "FFT length"], role="gw")
    d.block("loop", 1, 0, "Control loop", ["the length set", "against the", "longest measured"], role="loop")
    d.block("est", 2, 0, "Estimated plan", ["made at once", "from FFTW's", "model"], role="fftw")
    d.block("run", 3, 0, "Spectrum runs", ["at once, its", "transforms a", "little slower"], role="loop")
    d.block("meas", 2, 1, "Measured plan", ["only for a", "short length:", "a short wait"], role="fftw")
    d.link("gw", "loop", sa="r", sb="l")
    d.link("loop", "est", sa="r", sb="l", label="long")
    d.link("est", "run", sa="r", sb="l")
    d.link("loop", "meas", sa="b", sb="l", label="short", label_side="below")
    d.link("meas", "run", sa="r", sb="b")
    return d


def timelimit():
    d = Diagram(cols=4, rows=2, verdict="Bad: cut short, the measurement gives the estimated plan, after waiting for "
                "the limit", verdict_kind="bad", **GRID)
    d.block("gw", 0, 0, "Gateway", ["sends a new", "FFT length"], role="gw")
    d.block("loop", 1, 0, "Control loop", ["asks for a", "measured plan", "with a limit"], role="loop")
    d.block("plan", 2, 0, "FFTW measures", ["until the", "limit"], role="fftw")
    d.block("same", 3, 0, "Estimated plan", ["what FFTW", "returns when", "cut short"], role="limit")
    d.block("wait", 1, 1, "Loop held", ["for the limit,", "as before but", "shorter"], role="limit")
    d.link("gw", "loop", sa="r", sb="l")
    d.link("loop", "plan", sa="r", sb="l")
    d.link("plan", "same", sa="r", sb="l")
    d.link("loop", "wait", sa="b", sb="t", kind="control")
    return d


def thread():
    d = Diagram(cols=4, rows=2, verdict="Limited: the loop runs on, but every other plan waits for FFTW's one planner "
                "while it measures", verdict_kind="limited", **GRID)
    d.block("gw", 0, 0, "Gateway", ["sends a new", "FFT length"], role="gw")
    d.block("loop", 1, 0, "Control loop", ["an estimated", "plan at once;", "spectrum runs"], role="loop")
    d.block("thr", 2, 0, "Measuring thread", ["measures the", "length, then", "hands it over"], role="other")
    d.block("swap", 3, 0, "Plan swapped", ["by the loop", "between two", "polls"], role="loop")
    d.block("lock", 2, 1, "FFTW's planner", ["one lock: any", "other plan", "waits for it"], role="limit")
    d.block("cmds", 1, 1, "Other commands", ["an FRA run, a", "generator table,", "a filter"], role="limit")
    d.link("gw", "loop", sa="r", sb="l")
    d.link("loop", "thr", sa="r", sb="l")
    d.link("thr", "swap", sa="r", sb="l")
    d.link("thr", "lock", sa="b", sb="t", kind="control")
    d.link("cmds", "lock", sa="r", sb="l", kind="control")
    return d


def process():
    d = Diagram(cols=5, rows=2, verdict="Good: nothing waits; a helper process and its hand-over to build",
                verdict_kind="good", **GRID)
    d.block("gw", 0, 0, "Gateway", ["sends a new", "FFT length"], role="gw")
    d.block("loop", 1, 0, "Control loop", ["an estimated", "plan at once;", "spectrum runs"], role="loop")
    d.block("help", 2, 0, "Helper process", ["the engine with", "a measuring", "option"], role="other")
    d.block("wis", 3, 0, "Wisdom file", ["the helper's", "measurement,", "written whole"], role="fftw")
    d.block("swap", 4, 0, "Wisdom plan", ["imported and", "swapped in by", "the loop"], role="loop")
    d.block("done", 2, 1, "Loop checks", ["whether the", "helper ended,", "each pass"], role="loop")
    d.link("gw", "loop", sa="r", sb="l")
    d.link("loop", "help", sa="r", sb="l", label="starts")
    d.link("help", "wis", sa="r", sb="l")
    d.link("wis", "swap", sa="r", sb="l")
    d.link("done", "help", sa="t", sb="b", kind="control")
    return d


def ahead():
    d = Diagram(cols=4, rows=2, verdict="Limited: the wait moves to a step the user starts; a length used before it "
                "still waits", verdict_kind="limited", **GRID)
    d.block("user", 0, 0, "A step the user", ["starts: an option", "or a button"], role="gw")
    d.block("meas", 1, 0, "Every length", ["of the spectrum", "measured once"], role="fftw")
    d.block("wis", 2, 0, "Wisdom file", ["holds them all"], role="fftw")
    d.block("later", 3, 0, "Every later use", ["planned from", "the wisdom", "at once"], role="loop")
    d.block("before", 2, 1, "A length used", ["before that step:", "the loop waits", "as now"], role="limit")
    d.link("user", "meas", sa="r", sb="l")
    d.link("meas", "wis", sa="r", sb="l")
    d.link("wis", "later", sa="r", sb="l")
    return d


def beat():
    d = Diagram(cols=4, rows=2, verdict="Bad: the gateway sees a beat while the loop answers nothing and loses input",
                verdict_kind="bad", **GRID)
    d.block("thr", 0, 0, "Beat thread", ["beats on its", "own"], role="other")
    d.block("gw", 1, 0, "Gateway", ["sees the", "engine alive"], role="gw")
    d.block("loop", 1, 1, "Control loop", ["held in the", "measurement"], role="loop")
    d.block("stop", 2, 1, "Nothing else", ["no replies, no", "results, input", "lost past the ring"], role="limit")
    d.block("cmd", 2, 0, "A command", ["waits for", "its reply"], role="limit")
    d.link("thr", "gw", sa="r", sb="l")
    d.link("loop", "stop", sa="r", sb="l", kind="control")
    d.link("gw", "cmd", sa="r", sb="l")
    return d


def tool():
    flow_style.ROLES["run"] = ("Launcher or start script", COLORS["grey_accent"], _tint(COLORS["grey_accent"], 0.86), "-")
    d = Diagram(cols=5, rows=2, verdict="Chosen: only fft_wisdom measures, before the engine starts; nothing measures "
                "while the programs run", verdict_kind="good", **GRID)
    d.block("run", 0, 0, "Launcher or", ["start script", "runs fft_wisdom", "first"], role="run")
    d.block("tool", 1, 0, "fft_wisdom", ["measures each", "length the file", "lacks, says so"], role="other")
    d.block("wis", 2, 0, "Wisdom file", ["every length", "the pages offer"], role="fftw")
    d.block("eng", 3, 0, "Engine", ["plans from the", "file at once"], role="loop")
    d.block("gwy", 3, 1, "Gateway", ["plans from the", "same file"], role="gw")
    d.block("miss", 4, 0, "A length missing", ["estimated at once,", "said on the", "console"], role="fftw",
            rowspan=2)
    d.link("run", "tool", sa="r", sb="l")
    d.link("tool", "wis", sa="r", sb="l")
    d.link("wis", "eng", sa="r", sb="l")
    d.link("wis", "gwy", sa="b", sb="l")
    # the centres of the two rows on the block two rows high, as fractions of its height from its bottom: straight arrows
    h2 = 2 * GRID["cell_h"] + GRID["gap_y"]
    d.link("eng", "miss", sa="r", sb="l", kind="control", fb=(1.5 * GRID["cell_h"] + GRID["gap_y"]) / h2)
    d.link("gwy", "miss", sa="r", sb="l", kind="control", fb=0.5 * GRID["cell_h"] / h2)
    return d


FIGURES = {"framework_fftm_now": now, "framework_fftm_estimate": estimate, "framework_fftm_timelimit": timelimit,
           "framework_fftm_thread": thread, "framework_fftm_process": process, "framework_fftm_ahead": ahead,
           "framework_fftm_beat": beat, "framework_fftm_tool": tool}

if __name__ == "__main__":
    names = sys.argv[1:] or list(FIGURES)
    for name in names:
        print(name)
        FIGURES[name]().save(FIG / name)
        pdf = FIG / f"{name}.pdf"
        if pdf.exists():
            pdf.unlink()
