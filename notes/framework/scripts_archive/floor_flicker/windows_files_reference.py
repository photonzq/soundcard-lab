"""files_traces.json and files_snapshots.json (gateway/checks/data) for HFT144D as the spectrum's default window
(framework_plan.md, Section 63): the spectrum CSVs record the page's settings, whose window is the default state's, so
their "settings" now name hft144d. The same CSVs' "window" from the stand-in engine's result header (code 3) stays
flattop. Run from the repository root on the files before the change; the text is replaced in place, so the files keep
their layout."""
import sys
from pathlib import Path

ROOT = Path.cwd()
OLD = r'\"settings\": {\"nfft\": 8192, \"window\": \"flattop\"'
NEW = r'\"settings\": {\"nfft\": 8192, \"window\": \"hft144d\"'
EXPECTED = {"files_traces.json": 2, "files_snapshots.json": 4}  # spectrum.csv and its calibrated form; 4 snapshots


def main():
    for name, count in EXPECTED.items():
        path = ROOT / "gateway" / "checks" / "data" / name
        text = path.read_bytes().decode("utf-8")
        n = text.count(OLD)
        if n != count:
            sys.exit(f"{name}: {n} settings with the flat top, expected {count}")
        path.write_bytes(text.replace(OLD, NEW).encode("utf-8"))
        print(f"{name}: {n} settings now name hft144d")


if __name__ == "__main__":
    main()
