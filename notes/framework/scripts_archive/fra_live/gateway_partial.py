"""The compiled gateway's side of the FRA's partial results (interfaces.md, Section 13.6): a result flagged RESF_PARTIAL
goes to the page with "partial": true (fra_result, fra_impulse and so the gated fra_gate), the field left out of a
complete result so that complete results stay as they were; the Impedance page takes complete results only; the
Calibration page's curve from the FRA refuses an incomplete newest result and says why; the Files part's titles say
that a result is partial (its info, copied from the message, carries the flag).

Argument: the repository root.
"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])


def patch(rel, pairs):
    p = ROOT / rel
    s = p.read_text(encoding="utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    for old, new in pairs:
        old, new = old.replace("\n", nl), new.replace("\n", nl)
        if s.count(old) != 1:
            sys.exit(f"{rel}: not found once: {old[:90]!r}")
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8", newline="")
    print("patched", rel)


patch("gateway/src/fra.cpp", [
    ("""        const bool filtered = (res->h.flags & RESF_FILTERED) != 0;
        const bool normalized = info.normalized != 0;""",
     """        const bool filtered = (res->h.flags & RESF_FILTERED) != 0;
        const bool normalized = info.normalized != 0;
        // the points measured so far, while the run measures or after it was cancelled or failed (Section 13.6)
        const bool partial = (res->h.flags & RESF_PARTIAL) != 0;"""),
    ("""        jset_bool(d, o, "filtered", filtered);
        g_result_json = json_text(d, o);
        yyjson_mut_doc_free(d);

        emit_view(g_result_json);
        impedance_on_fra_result(static_cast<int64_t>(info.run_id), rows, info.reference_channel,
                                static_cast<int64_t>(info.response_channel));""",
     """        jset_bool(d, o, "filtered", filtered);
        if (partial) jset_bool(d, o, "partial", true);  // left out of a complete result, which stays as it was
        g_result_json = json_text(d, o);
        yyjson_mut_doc_free(d);

        emit_view(g_result_json);
        if (!partial)  // the Impedance page's step takes the run's complete result only
            impedance_on_fra_result(static_cast<int64_t>(info.run_id), rows, info.reference_channel,
                                    static_cast<int64_t>(info.response_channel));"""),
])

patch("gateway/src/fra_calc.h", [
    ("""    bool filtered;        // RESF_FILTERED on the impulse result""",
     """    bool filtered;        // RESF_FILTERED on the impulse result
    bool partial;         // RESF_PARTIAL: the impulse of the periods averaged so far (Section 13.6)"""),
])
patch("gateway/src/fra_calc.cpp", [
    ("""    out->filtered = (r.h.flags & RESF_FILTERED) != 0;""",
     """    out->filtered = (r.h.flags & RESF_FILTERED) != 0;
    out->partial = (r.h.flags & RESF_PARTIAL) != 0;"""),
    ("""    jset_str(d, o, "level", imp.level_rms ? "rms" : "peak");""",
     """    jset_str(d, o, "level", imp.level_rms ? "rms" : "peak");
    if (imp.partial) jset_bool(d, o, "partial", true);  // left out of a complete impulse, which stays as it was"""),
])

patch("gateway/src/calibration.cpp", [
    ("""        int reference = -1;
        std::vector<CalCurvePoint> pts;
    };""",
     """        int reference = -1;
        bool partial = false;
        std::vector<CalCurvePoint> pts;
    };"""),
    ("""            c.reference = (rfv && yyjson_is_num(rfv)) ? static_cast<int>(yyjson_get_int(rfv)) : -1;""",
     """            c.reference = (rfv && yyjson_is_num(rfv)) ? static_cast<int>(yyjson_get_int(rfv)) : -1;
            yyjson_val* pv = yyjson_obj_get(root, "partial");
            c.partial = pv != nullptr && yyjson_is_true(pv);"""),
    ("""    const Cand& d = cands[best];
    if (d.reference >= 0) {""",
     """    const Cand& d = cands[best];
    if (d.partial) {  // the points of a run still measuring, or cut short (Section 13.6)
        *err = "the latest FRA result is incomplete; measure the loopback to the end";
        return false;
    }
    if (d.reference >= 0) {"""),
])

patch("gateway/src/files.cpp", [
    ("""               "in dBc; empty where the engine has no value";""",
     """               "in dBc; empty where the engine has no value" +
               std::string(truthy(get(r, "partial")) ? "; partial: the points measured before the run ended or so far"
                                                     : "");"""),
    ("""    t->title = "Impulse response, swept measurement, run " + std::to_string(imp->run) + ": time from the reference origin";""",
     """    t->title = "Impulse response, swept measurement, run " + std::to_string(imp->run) + ": time from the reference origin" +
               (imp->partial ? "; partial: the average of " + std::to_string(imp->periods) + " periods" : std::string());"""),
])

# the Python check library's copy of the flags
patch("frontend/scm_client/layout.py", [
    ("""RESF_FILTERED = 1 << 7  # computed from the filtered input (interfaces.md, Section 20.4)""",
     """RESF_FILTERED = 1 << 7  # computed from the filtered input (interfaces.md, Section 20.4)
RESF_PARTIAL = 1 << 8  # FRA, impulse: the result so far of a run measuring, cancelled or failed (Section 13.6)"""),
])
