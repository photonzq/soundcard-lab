"""Maintains the generator filter's plot references after the plots' grid gained the frequencies of the sections' poles
and zeros (interfaces.md, Section 25.4): in gateway/checks/data/gen_design.json the "plots" of every active design,
and in gateway/checks/data/gen_messages.json the curves (f, mag_db, phase_deg, gd_ms) of every genfilter_view a step
answered, are computed again with scm_client/genfilter.py's plots. Nothing else in the two files changes: each design
is first checked to give the sections and the summary stored with it. The Python gateway that wrote the files
(gen_reference.py) is retired, so the files are kept rather than written anew. Argument: the repository root.

    python regen_plot_references.py <repository root>"""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(ROOT / "frontend"))
from scm_client import genfilter as GF  # noqa: E402

DATA = ROOT / "gateway" / "checks" / "data"
CURVES = ("f", "mag_db", "phase_deg", "gd_ms")


def main():
    path = DATA / "gen_design.json"
    design = json.loads(path.read_text(encoding="utf-8"))
    n_rec = n_pts = 0
    for rec in design["designs"]:
        if "plots" not in rec:
            continue
        d = GF.design(rec["blocks_in"], rec["fs"])
        if d["summary"] != rec["summary"] or not np.allclose(np.asarray(d["sos"]).reshape(-1),
                                                               np.asarray(rec["sos"]).reshape(-1), rtol=0, atol=0):
            raise SystemExit(f"design {rec['summary']!r} no longer gives its stored sections; not written")
        old = len(rec["plots"]["f"])
        rec["plots"] = GF.plots(d)
        n_rec += 1
        n_pts += len(rec["plots"]["f"]) - old
    path.write_text(json.dumps(design), encoding="utf-8")
    print(f"gen_design.json: plots of {n_rec} designs written, {n_pts} points added in all")

    path = DATA / "gen_messages.json"
    msgs = json.loads(path.read_text(encoding="utf-8"))
    n_view = 0
    for st in msgs["steps"]:
        req = st["step"].get("msg") or {}
        for m in st.get("pages") or []:
            if not isinstance(m, dict) or m.get("type") != "genfilter_view" or not m.get("f"):
                continue
            d = GF.design(req["blocks"], m["fs"])
            if d["summary"] != m["summary"] or d["sections"] != m["sections"]:
                raise SystemExit(f"the preview of {m['slot']} no longer gives its stored summary; not written")
            p = GF.plots(d)
            for k in CURVES:
                m[k] = p[k]
            n_view += 1
    path.write_text(json.dumps(msgs), encoding="utf-8")
    print(f"gen_messages.json: curves of {n_view} previews written")


if __name__ == "__main__":
    main()
