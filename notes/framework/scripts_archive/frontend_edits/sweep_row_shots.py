"""Screenshots of the Generator page while a sweep of the Sweeps page holds a row (sweep_row_label.py): the render
check's stand-in gateway (frontend/checks/generator_render_check.py, headless Edge, no engine) with a `sweep` record
added to its state. The render check's own checks are printed too; those about the tone generator's name expect no
sweep and may fail here.
Usage: python sweep_row_shots.py <repository root> <out dir> <slot: tone0, or source0 to source5 for two tones>
"""
import importlib.util
import json
import sys
from pathlib import Path


def main():
    root, out, slot = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
    sys.path.insert(0, str(root / "frontend" / "checks"))
    spec = importlib.util.spec_from_file_location("generator_render_check",
                                                  root / "frontend" / "checks" / "generator_render_check.py")
    grc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(grc)
    plain = grc.state_message
    one_tone = slot == "tone0"

    def with_sweep():
        s = json.loads(plain())
        s["sweep"] = {"running": True, "run": 3, "phase": "measuring", "done": 4, "total": 12, "slot": slot,
                      "stimulus": "tone" if one_tone else "ccif", "outputs": 3 if one_tone else 1,
                      "level_dbfs": -14.0 if one_tone else -12.0, "freq_hz": 1000.0 if one_tone else 19000.0}
        return json.dumps(s)

    grc.state_message = with_sweep
    sys.argv = [sys.argv[0], "--out", out, "--port", "8791"]
    grc.main()


if __name__ == "__main__":
    main()
