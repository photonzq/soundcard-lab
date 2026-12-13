r"""The gateway's reference data brought up to the noise density in dBFS/sqrt(Hz) (framework_plan.md, Section 58): every
computed noise_density_db (main_measure.json, main_gateway.json's readout, sweep_calc.json) gains 10 log10 2, as the
gateway and scm_client/measure.py now add it; the measurements CSV's row label becomes "noise density (dBFS/sqrt(Hz))"
(files_traces.json, files_snapshots.json; the stand-in readout that the CSV's values come from stays as it is); in
the calibrated CSV the row in dB re 1 V^2/Hz becomes the rows in dBV, dBu and dB SPL per sqrt(Hz), computed as
calexport.cpp computes them, from the calibration file of the reference's inputs. Each file keeps its own layout and
line ends. Run once from the repository's root on the files before the change:

    python notes/framework/scripts_archive/spectrum_density/density_reference.py"""
import json
import math
from pathlib import Path

ROOT = Path.cwd() / "gateway/checks/data"
SINE_DB = 10 * math.log10(2.0)
OLD_LABEL, NEW_LABEL = "noise density (dB re FS^2/Hz)", "noise density (dBFS/sqrt(Hz))"


def rewrite(name, change):
    p = ROOT / name
    raw = p.read_bytes().decode("utf-8")
    d = json.loads(raw)
    lf = raw.replace("\r\n", "\n")
    layout = next((ind, ea) for ind in (None, 1, 2, 4) for ea in (True, False)
                  if json.dumps(d, indent=ind, ensure_ascii=ea) in (lf, lf.rstrip("\n")))
    n = change(d)
    out = json.dumps(d, indent=layout[0], ensure_ascii=layout[1])
    if lf.endswith("\n"):
        out += "\n"
    if "\r\n" in raw:
        out = out.replace("\n", "\r\n")
    p.write_bytes(out.encode("utf-8"))
    print(f"{name}: {n} changes")


def shift_density(d):
    count = 0

    def walk(o):
        nonlocal count
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "noise_density_db" and isinstance(v, (int, float)):
                    o[k] = v + SINE_DB
                    count += 1
                else:
                    walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(d)
    return count


def relabel_strings(d):
    count = 0

    def walk(o):
        nonlocal count
        if isinstance(o, dict):
            for k in list(o):
                if isinstance(o[k], str) and OLD_LABEL in o[k]:
                    o[k] = o[k].replace(OLD_LABEL, NEW_LABEL)
                    count += 1
                else:
                    walk(o[k])
        elif isinstance(o, list):
            for i, v in enumerate(o):
                if isinstance(v, str) and OLD_LABEL in v:
                    o[i] = v.replace(OLD_LABEL, NEW_LABEL)
                    count += 1
                else:
                    walk(v)
    walk(d)
    return count


def traces(d):
    cal = json.loads(d["inputs"]["calibration_file"])
    k = {e["channel"]: e.get("k_v_per_fs") for e in cal["inputs"]}
    lfs = {e["channel"]: e.get("fs_spl_db") for e in cal["inputs"]}
    dbu = -20 * math.log10(math.sqrt(0.6))
    text = d["csv_calibrated"]["measurements"]
    sep = "\r\n" if "\r\n" in text else "\n"
    lines = text.split(sep)
    src = next(l for l in lines if l.startswith(OLD_LABEL + ","))
    xs = src.split(",")[1:]
    at = next(i for i, l in enumerate(lines) if l.startswith("noise density (dB re 1 V^2/Hz),"))

    def row(label, f):
        cells = []
        for ch, x in enumerate(xs):
            v = f(ch, float(x)) if x != "" else None
            cells.append("" if v is None else repr(v))
        return label + "," + ",".join(cells)
    dbv = lambda ch, x: x + 20 * math.log10(k[ch] / math.sqrt(2.0)) if k.get(ch) else None  # noqa: E731
    new = [row("noise density (dBV/sqrt(Hz))", dbv),
           row("noise density (dBu/sqrt(Hz))", lambda ch, x: dbv(ch, x) + dbu if k.get(ch) else None),
           row("noise density (dB SPL/sqrt(Hz))", lambda ch, x: x + lfs[ch] if lfs.get(ch) is not None else None)]
    new = [r for r in new if any(c != "" for c in r.split(",")[1:])]
    print("  calibrated rows:", new)
    lines[at:at + 1] = new
    d["csv_calibrated"]["measurements"] = sep.join(lines)
    return 1 + relabel_strings(d)


rewrite("main_measure.json", shift_density)
rewrite("main_gateway.json", shift_density)
rewrite("sweep_calc.json", shift_density)
rewrite("files_traces.json", traces)
rewrite("files_snapshots.json", relabel_strings)
