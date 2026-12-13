r"""Follow-up to density_reference.py: gateway/checks/data/files_calexport.json, the calibration export's synthetic
cases, brought up to the noise density in dBFS/sqrt(Hz) (framework_plan.md, Section 58). In every case whose table
has the row "noise density (dB re FS^2/Hz)" the input row is relabelled "noise density (dBFS/sqrt(Hz))", and in the
expected CSV the label likewise, and the single added row in dB re 1 V^2/Hz is replaced by the rows calexport.cpp now
adds in its place, dBV, dBu and dB SPL per sqrt(Hz), computed as it computes them from the case's calibration
(x + 20 log10(K/sqrt 2), that + the dBu offset, x + L_FS; a row only where a channel has a value). The file keeps its
layout and line ends. Run once from the repository's root on the file before the change:

    python notes/framework/scripts_archive/spectrum_density/density_calexport_reference.py"""
import json
import math
from pathlib import Path

p = Path.cwd() / "gateway/checks/data/files_calexport.json"
OLD, NEW = "noise density (dB re FS^2/Hz)", "noise density (dBFS/sqrt(Hz))"
DBU = -20 * math.log10(math.sqrt(0.6))

raw = p.read_bytes().decode("utf-8")
d = json.loads(raw)
lf = raw.replace("\r\n", "\n")
layout = next((ind, ea) for ind in (None, 1, 2, 4) for ea in (True, False)
              if json.dumps(d, indent=ind, ensure_ascii=ea) in (lf, lf.rstrip("\n")))


def number(cell):
    return cell.get("v") if cell.get("t") == "r" and isinstance(cell.get("v"), (int, float)) else None


changed = 0
for case in d["cases"]:
    tr = case.get("trace", {})
    rows = tr.get("rows") or []
    src = next((r for r in rows if r and r[0].get("v") == OLD), None)
    if src is None:
        continue
    src[0]["v"] = NEW
    cal = tr.get("info", {}).get("calibration", {}).get("inputs", {})
    xs = [number(c) for c in src[1:]]

    def line(label, f):
        cells, any_value = [], False
        for ch, x in enumerate(xs):
            e = cal.get(str(ch), {})
            v = f(x, e) if x is not None else None
            if v is None:
                cells.append("")
            else:
                any_value = True
                cells.append("" if math.isnan(v) else repr(v))
        return label + "," + ",".join(cells) if any_value else None

    def dbv(x, e):
        k = e.get("k_v_per_fs")
        return x + 20 * math.log10(k / math.sqrt(2.0)) if k else None

    new = [line("noise density (dBV/sqrt(Hz))", dbv),
           line("noise density (dBu/sqrt(Hz))", lambda x, e: dbv(x, e) + DBU if e.get("k_v_per_fs") else None),
           line("noise density (dB SPL/sqrt(Hz))",
                lambda x, e: x + e["fs_spl_db"] if e.get("fs_spl_db") is not None else None)]
    new = [n for n in new if n is not None]
    text = case["csv"]
    sep = "\r\n" if "\r\n" in text else "\n"
    lines = text.split(sep)
    lines = [NEW + l[len(OLD):] if l.startswith(OLD + ",") else l for l in lines]
    at = [i for i, l in enumerate(lines) if l.startswith("noise density (dB re 1 V^2/Hz),")]
    if len(at) > 1:
        raise SystemExit(f"case {case.get('key')}: {len(at)} rows in dB re 1 V^2/Hz")
    if at:
        lines[at[0]:at[0] + 1] = new
    elif new:
        raise SystemExit(f"case {case.get('key')}: no old row, but new rows {new}")
    case["csv"] = sep.join(lines)
    changed += 1
    print(case.get("key"), case.get("source"), "->", new)

out = json.dumps(d, indent=layout[0], ensure_ascii=layout[1])
if lf.endswith("\n"):
    out += "\n"
if "\r\n" in raw:
    out = out.replace("\n", "\r\n")
p.write_bytes(out.encode("utf-8"))
print(f"{changed} cases changed")
