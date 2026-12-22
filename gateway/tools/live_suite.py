"""Runs the live checks of frontend/checks one after the other against the gateway (the preset build, or
SCM_GATEWAY_BIN; gateway_cmd.py), each with its own engine, and prints one summary line per check (its last line, or
why it stopped) and the lines of failed checks. The engine is SCM_ENGINE_BIN. The checks play quiet tones on the
default output and record the default input, so they need a pass-through from the output to the input: a cable
from output 1 to input 1, split with a Y-cable to input 2 as well, at a loop gain of at least -40 dB at 1 kHz
that does not clip the inputs (or, for the checks written for a laptop, its speakers and microphone in a quiet
room). Without it the checks that look for the tone fail. Nothing else may use the engine meanwhile.

    python gateway/tools/live_suite.py [--gateway-bin PATH] [--only NAME ...] [--log FILE]"""
import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CHECKS = ["end_to_end_check.py", "counters_reset_check.py", "tone_bin_lock_check.py", "delta_end_to_end_check.py",
          "lockin_end_to_end_check.py", "feedback_end_to_end_check.py", "input_filter_end_to_end_check.py",
          "input_processing_check.py", "calibration_end_to_end_check.py", "sweeper_live_check.py",
          "page_render_check.py", "lockin_page_render_check.py", "persistence_render_check.py", "fra_live_check.py",
          "files_live_check.py", "meters_live_check.py", "histogram_live_check.py", "generator_live_check.py",
          "all_pages_render_check.py"]


def engine_running():
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq engine.exe"], capture_output=True, text=True).stdout
    return "engine.exe" in out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gateway-bin", default="", help="the gateway.exe to run (default: gateway_cmd.py's)")
    ap.add_argument("--only", nargs="*", default=None, help="check file names to run (default: all)")
    ap.add_argument("--log", default="", help="also write the summary to this file")
    ap.add_argument("--timeout", type=float, default=420.0)
    ap.add_argument("--dbfs", type=float, default=None,
                    help="the tone level for every check that takes --dbfs (the feedback check at most -22)")
    a = ap.parse_args()
    env = dict(os.environ)
    if a.gateway_bin:
        env["SCM_GATEWAY_BIN"] = a.gateway_bin
    which = a.gateway_bin or env.get("SCM_GATEWAY_BIN") or "the preset build of gateway.exe"
    lines = [f"live suite against {which}"]
    for name in (a.only or CHECKS):
        if engine_running():
            lines.append(f"{name}: skipped, an engine is running")
            continue
        t0 = time.monotonic()
        try:
            cmd = [sys.executable, str(ROOT / "frontend" / "checks" / name)]
            if a.dbfs is not None and '"--dbfs"' in (ROOT / "frontend" / "checks" / name).read_text(encoding="utf-8"):
                # the feedback check steps its setpoint up 6 dB under its controller's -14 dBFS limit
                cmd += ["--dbfs", str(min(a.dbfs, -22.0) if name.startswith("feedback") else a.dbfs)]
            r = subprocess.run(cmd, cwd=ROOT, env=env,
                               capture_output=True, text=True, timeout=a.timeout)
            out = (r.stdout + r.stderr).strip().splitlines()
            last = out[-1] if out else "(no output)"
            fails = [l.strip() for l in out if l.strip().startswith("FAIL")]
            lines.append(f"{name}: exit {r.returncode}, {time.monotonic() - t0:.0f} s: {last}")
            lines.extend(f"    {l}" for l in fails[:12])
            if r.returncode != 0 and not fails:
                lines.extend(f"    | {l}" for l in out[-8:])
        except subprocess.TimeoutExpired:
            lines.append(f"{name}: stopped after {a.timeout:.0f} s")
            subprocess.run(["taskkill", "/IM", "engine.exe", "/F"], capture_output=True)
            subprocess.run(["taskkill", "/IM", "gateway.exe", "/F"], capture_output=True)
        print(lines[-1], flush=True)
    text = "\n".join(lines) + "\n"
    if a.log:
        Path(a.log).write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
