"""Re-render the three slip figures of the frame-drops note (e2x2_frame_drops.md) whose drawn text names a section, an
equation or a figure: Figure 6 (framework_e2x2_slip_windows), Figure 8 (framework_e2x2_slip_decay) and Figure 9
(framework_e2x2_playback_first). The arguments below are the ones that reproduce the figures as committed before the
move pixel for pixel, apart from the changed text; they were recovered by comparing re-renders with those PNGs. The
Windows figure's group names are the labels drawn at the left of its rows.

    python rerender_slip_figures.py            # writes PNG and PDF into the note's figures/ folder
    python rerender_slip_figures.py OUTDIR     # writes them into OUTDIR instead, for a comparison first"""
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FRAMEWORK = HERE.parent.parent
DATA = FRAMEWORK / "research_records" / "e2x2_link" / "slip_test"
RATE = HERE.parent / "e2x2_rate"

RUNS = [
    ("fig_slip_windows.py", [
        "--linux", "slip_results_NOextpowerconnected_typeCcbl_NUC.jsonl", "slip_results_extpowerconnected_typeCcbl_NUC.jsonl",
        "--windows", "Both off=windows/slip_results.jsonl",
        "Standby and safe mode=windows/slip_results_stby_bsmon.jsonl,windows/slip_results_ason_freshpluggingin.jsonl",
        "Safe mode=windows/slip_results_bsmon.jsonl,windows/slip_results_bsmon_freshpluggingin.jsonl",
        "--replugged", "windows/slip_results_bsmon_freshpluggingin.jsonl", "windows/slip_results_ason_freshpluggingin.jsonl"]),
    ("fig_slip_decay.py", [
        "linux_500s/slip_results_all64.jsonl", "linux_1200s/slip_results_first19.jsonl", "linux_1200s/decay_fit.json",
        "--control", "linux_control/slip_results_control.jsonl", "--refit", "linux_control/analysis.json"]),
    ("fig_slip_playback_first.py", [
        "linux_playback_first/slip_results_playback_first.jsonl", "linux_500s/slip_results_all64.jsonl",
        "linux_1200s/slip_results_all20.jsonl", "linux_playback_first/analysis.json",
        "--control", "linux_control/slip_results_control.jsonl", "--control-json", "linux_control/analysis.json",
        "--sequenced", "linux_sequenced/slip_results_sequenced.jsonl", "--sequenced-json", "linux_sequenced/analysis.json"]),
]


def main():
    out = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else None
    for script, args in RUNS:
        if out is None:
            cmd = [sys.executable, str(RATE / script)] + args
        else:
            cmd = [sys.executable, str(HERE / "render_figure_to.py"), str(out), str(RATE / script)] + args
        print(">", script)
        subprocess.run(cmd, cwd=DATA, check=True, env=dict(os.environ))


if __name__ == "__main__":
    main()
