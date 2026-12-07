"""Copy the outputs of the first FFT-demo runs into ../research_records/first_build/, without the raw frames and
without the endpoint identifier (a machine-specific string), and run the two checks on them.

For each run folder given (made with fft_demo --out DIR --blocks --raw) it copies spectrum.csv, blocks.csv,
console.txt (with the output folder's path replaced) and summary.json (with device_id removed), runs
welch_reference_check.py on the original folder (which needs frames.f32) and position_diagnostics.py on the copies,
and saves both outputs as text next to the copies.

Run:  python archive_first_build.py SOURCE_FOLDER RUN [RUN ...]
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
HERE = Path(__file__).resolve().parent
DEST = HERE.parent / "research_records" / "first_build"
ENGINE_CHECK = HERE.parents[2] / "engine" / "checks" / "welch_reference_check.py"


def main(source, runs):
    DEST.mkdir(parents=True, exist_ok=True)
    for run in runs:
        src, dst = Path(source) / run, DEST / run
        dst.mkdir(exist_ok=True)
        for name in ("spectrum.csv", "blocks.csv"):
            shutil.copyfile(src / name, dst / name)
        # The console names the output folder, a local path: replace it with the run's name.
        console = (src / "console.txt").read_text(encoding="utf-8", errors="replace")
        (dst / "console.txt").write_text(console.replace(str(src), run), encoding="utf-8")
        s = json.loads((src / "summary.json").read_text(encoding="utf-8"))
        s.pop("device_id", None)
        (dst / "summary.json").write_text(json.dumps(s, indent=2), encoding="utf-8")
        ref = subprocess.run([sys.executable, str(ENGINE_CHECK), str(src)], capture_output=True, text=True)
        (dst / "welch_reference_check_output.txt").write_text(ref.stdout.replace(str(src), run), encoding="utf-8")
        print(run, "copied; reference check:", "passed" if ref.returncode == 0 else "FAILED")
    diag = subprocess.run([sys.executable, str(HERE / "position_diagnostics.py"), *[str(DEST / r) for r in runs],
                           "--json", str(DEST / "position_diagnostics.json")], capture_output=True, text=True)
    (DEST / "position_diagnostics_output.txt").write_text(diag.stdout.replace(str(DEST) + "\\", ""),
                                                          encoding="utf-8")
    print(diag.stdout)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2:])
