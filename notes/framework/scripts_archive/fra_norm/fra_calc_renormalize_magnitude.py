"""The reference data of the gateway's fra_renormalize (gateway/checks/data/fra_calc.json, case "renormalize") brought to
the normalization at 1 kHz that divides by a magnitude only (framework_plan.md, Section 115). The case was written by
gateway_port/reference_tools/fra_reference.py from the Python gateway's _renormalize, which divided the gains by the
correction's magnitude at 1 kHz and the phases by its phase there; the Python gateway is retired (commit 834632f5), so
the tool cannot run again, and the case's expected rows are made here from its own input: the gains (rows 1 and 3) less
20 log10 |h1k|, the phases (rows 2 and 4) as they come in. The other rows, which fra_check.cpp does not compare, and
every other case stay as they are; the file keeps json.dumps's form, so that only this case's rows change.

Run from the repository's root:  python notes/framework/scripts_archive/fra_norm/fra_calc_renormalize_magnitude.py
"""
import json
import math
from pathlib import Path

PATH = Path("gateway/checks/data/fra_calc.json")


def main():
    raw = PATH.read_bytes()
    data = json.loads(raw)
    assert json.dumps(data).encode() == raw, "the file is not in json.dumps's form"
    case = data["renormalize"]
    rows_in, out = case["in"], case["out"]
    db = 20.0 * math.log10(abs(complex(case["h1k_re"], case["h1k_im"])))
    for r in (1, 3):
        out[r] = [None if v is None else v - db for v in rows_in[r]]
    for r in (2, 4):
        out[r] = list(rows_in[r])
    PATH.write_bytes(json.dumps(data).encode())
    print(f"renormalize: h1k = {case['h1k_re']} + {case['h1k_im']}j, its magnitude {db:.6f} dB taken from rows 1 and 3; "
          f"rows 2 and 4 as they come in: {out[2]}")


if __name__ == "__main__":
    main()
