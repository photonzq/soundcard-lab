"""After merging main (one string literal per line in gateway/src/state_defaults.inc, Section 36; new reference data in
gateway/checks/data), the parts of windows_code.py and windows_reference.py that the merge took from main again:
the spectrum's default window in state_defaults.inc's own line, and main_processing.json and main_gateway.json brought
to HFT144D by windows_reference.py. Run from the repository root on main's versions of the three files."""
import sys
from pathlib import Path

ROOT = Path.cwd()
sys.path.insert(0, str(Path(__file__).resolve().parent))
import windows_reference  # noqa: E402

OLD = 'R"json("window":"flattop")json"'
NEW = 'R"json("window":"hft144d")json"'


def main():
    path = ROOT / "gateway" / "src" / "state_defaults.inc"
    text = path.read_bytes().decode("utf-8")
    if text.count(OLD) != 1:
        sys.exit(f"state_defaults.inc: {text.count(OLD)} lines with the flat top as the window, expected 1")
    path.write_bytes(text.replace(OLD, NEW).encode("utf-8"))
    print("state_defaults.inc: the spectrum's window is hft144d")
    windows_reference.processing()
    windows_reference.gateway()


if __name__ == "__main__":
    main()
