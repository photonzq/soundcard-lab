"""Builds the calibration-panel mocks (impedance_panel_mock.js) and screenshots them in a headless Microsoft Edge with a
fresh temporary profile, into ../figures/impedance_panel_series.png and impedance_panel_shunt.png.

    python impedance_panel_shots.py <path to katex.min.js>
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIG = HERE.parent / "figures"
EDGE = Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")) / "Microsoft" / "Edge" / "Application" / \
    "msedge.exe"
SHOTS = [("impedance_panel_series_short_skipped.html", "impedance_panel_series.png"),
         ("impedance_panel_shunt_thru_skipped.html", "impedance_panel_shunt.png")]


def main(katex_js):
    work = Path(tempfile.mkdtemp(prefix="impedance-mock-"))
    profile = Path(tempfile.mkdtemp(prefix="impedance-edge-"))
    try:
        subprocess.run(["node", str(HERE / "impedance_panel_mock.js"), katex_js, str(work)], check=True)
        for page, png in SHOTS:
            subprocess.run([str(EDGE), "--headless=new", "--disable-gpu", "--no-first-run", f"--user-data-dir={profile}",
                            "--window-size=800,530", "--hide-scrollbars", f"--screenshot={FIG / png}",
                            (work / page).as_uri()], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            print(f"wrote {FIG / png}")
    finally:
        shutil.rmtree(work, ignore_errors=True)
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    main(sys.argv[1])
