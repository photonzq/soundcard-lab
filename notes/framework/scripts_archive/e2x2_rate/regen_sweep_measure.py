"""Maintains gateway/checks/data/sweep_calc.json after the measurement band started above DC's main lobe
(edit_measure_dc_lobe.py).

sweep_reference.py made that file from the Python sweeper, which was retired afterwards (the compiled gateway is the
one sweeper), and the file has been edited by hand since, for later changes of the messages. So the file is not made
again. Only the values that come from the spectrum measurement are recomputed and written into the file as it stands:

  - spectrum_case.measure_hit (sweeper.measure_point of the stored signal);
  - the four fields fill_spectrum writes (thdn_db, thdn_pct, snr_db, noise_dbfs) in fill_case;
  - the same four fields in every measured point of the two service scenarios (their messages and final states).

They are computed with the Python sweeper of the commit before its retirement, loaded from git, and the current
scm_client/measure.py, which carries the band change. The C++ sweeper is therefore checked against an implementation
of its own. Before anything is written, the script checks that the restored sweeper's power spectrum still gives the
stored bins and noise bandwidth, and that the off-frequency case still misses.

    python regen_sweep_measure.py <repository root>"""
import asyncio
import base64
import importlib.util
import json
import runpy
import subprocess
import sys
from pathlib import Path

import numpy as np

ROOT = Path(sys.argv[1]).resolve()
RETIRED = "834632f5^"  # the last commit that has frontend/scm_client/sweeper.py
TOOLS = ROOT / "notes" / "framework" / "scripts_archive" / "gateway_port" / "reference_tools"
REF = ROOT / "gateway" / "checks" / "data" / "sweep_calc.json"
FIELDS = ("thdn_db", "thdn_pct", "snr_db", "noise_dbfs")


def load_sweeper():
    """scm_client.sweeper as it was before its retirement, on top of the current scm_client package."""
    sys.path.insert(0, str(ROOT / "frontend"))
    import scm_client
    src = subprocess.run(["git", "show", f"{RETIRED}:frontend/scm_client/sweeper.py"], cwd=str(ROOT),
                         capture_output=True, check=True).stdout.decode("utf-8")
    spec = importlib.util.spec_from_loader("scm_client.sweeper", loader=None)
    mod = importlib.util.module_from_spec(spec)
    mod.__package__ = "scm_client"
    sys.modules["scm_client.sweeper"] = mod
    exec(compile(src, f"scm_client/sweeper.py at {RETIRED}", "exec"), mod.__dict__)
    scm_client.sweeper = mod
    return mod


def overlay(old, new, path, log):
    """Copies FIELDS from new into old wherever both hold a measured point (a dict with snr_db) at the same place."""
    if isinstance(old, dict) and isinstance(new, dict):
        point = "snr_db" in old and "snr_db" in new
        for k, v in old.items():
            if k not in new:
                continue
            if point and k in FIELDS:
                if v != new[k]:
                    log.append((f"{path}.{k}", v, new[k]))
                    old[k] = new[k]
            else:
                overlay(v, new[k], f"{path}.{k}", log)
    elif isinstance(old, list) and isinstance(new, list) and len(old) == len(new):
        for i, (a, b) in enumerate(zip(old, new)):
            overlay(a, b, f"{path}[{i}]", log)


def main():
    SW = load_sweeper()
    tools = runpy.run_path(str(TOOLS / "sweep_reference.py"), run_name="sweep_reference_part")
    sanitize = tools["sanitize"]

    raw = REF.read_bytes()
    crlf = b"\r\n" in raw
    text = raw.decode("utf-8").replace("\r\n", "\n")
    ref = json.loads(text)
    same = json.dumps(ref, indent=1, allow_nan=False, ensure_ascii=False) + "\n" == text
    print(f"the stored file reads back unchanged through json: {same}")
    if not same:
        raise SystemExit("the stored file is not in the writer's format; stop rather than reformat it")

    sc = ref["spectrum_case"]
    sig = np.frombuffer(base64.b64decode(sc["sig_f64_b64"]), dtype="<f8")
    p, enbw = SW.power_spectrum(sig)
    worst = max(abs(float(p[int(i)]) - v) / max(abs(v), 1e-300) for i, v in zip(sc["p_sample_idx"], sc["p_sample_val"]))
    print(f"power spectrum: noise bandwidth {enbw!r} (stored {sc['enbw']!r}), worst relative bin error {worst:.2e}")
    if abs(enbw - sc["enbw"]) > 1e-13 or worst > 1e-12:
        raise SystemExit("the restored sweeper's power spectrum differs from the stored one")
    miss = SW.measure_point(sig, sc["fs"], 5000.0, 20.0, 20000.0, 9) is not None
    print(f"off-frequency case found a tone: {miss} (stored {sc['measure_miss']})")
    if miss != sc["measure_miss"]:
        raise SystemExit("the off-frequency case changed")

    log = []
    m_hit = sanitize(SW.measure_point(sig, sc["fs"], sc["freq_hz"], sc["f_lo"], sc["f_hi"], 9))
    for k, v in sc["measure_hit"].items():
        if k in m_hit and v != m_hit[k]:
            log.append((f"spectrum_case.measure_hit.{k}", v, m_hit[k]))
            sc["measure_hit"][k] = m_hit[k]

    rec0 = SW.blank_point(0, 0, -6.0, 1000.0, 5)
    SW.fill_harmonics(rec0, [0.5, 0.005, 0.002, 0.0005, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0], 4.0, 5, 48000.0, 1000.0)
    SW.fill_spectrum(rec0, SW.measure_point(sig, 48000.0, 1000.0, 20.0, 20000.0, 9))
    overlay(ref["fill_case"], sanitize(rec0), "fill_case", log)

    scenarios = sanitize(asyncio.run(tools["run_service_scenarios"]()))
    for name in ref["scenarios"]:
        overlay(ref["scenarios"][name], scenarios[name], f"scenarios.{name}", log)

    for where, old, new in log:
        print(f"{where}: {old!r} -> {new!r}")
    out = json.dumps(ref, indent=1, allow_nan=False, ensure_ascii=False) + "\n"
    REF.write_bytes((out.replace("\n", "\r\n") if crlf else out).encode("utf-8"))
    print(f"{len(log)} values changed; sweep_calc.json written")


if __name__ == "__main__":
    main()
