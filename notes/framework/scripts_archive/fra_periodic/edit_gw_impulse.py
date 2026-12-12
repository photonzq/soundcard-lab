import sys
root = sys.argv[1]
def patch(path, pairs):
    p = root + "/" + path
    s = open(p, encoding='utf-8', newline='').read()
    crlf = "\r\n" in s
    for old, new in pairs:
        if crlf: old, new = old.replace("\n", "\r\n"), new.replace("\n", "\r\n")
        n = s.count(old)
        if n != 1: raise SystemExit(f"{path}: expected 1 of {old[:50]!r}, found {n}")
        s = s.replace(old, new)
    open(p, 'w', encoding='utf-8', newline='').write(s)
    print("patched", path)
patch("src/fra_calc.h", [(
"""    uint32_t excitation;
    bool filtered;        // RESF_FILTERED on the impulse result""",
"""    uint32_t excitation;
    double rms_dbfs;      // the excitation's rms as played, dB re a full-scale sine's rms; NaN for the external trigger
    uint32_t periods;     // periodic excitations: the periods averaged; 0 otherwise
    bool level_rms;       // the level was asked for as the rms
    bool filtered;        // RESF_FILTERED on the impulse result""")])
patch("src/fra_calc.cpp", [(
"""    out->excitation = info.excitation;
""",
"""    out->excitation = info.excitation;
    out->rms_dbfs = info.rms_dbfs;
    out->periods = info.periods;
    out->level_rms = info.level_rms != 0;
"""), (
"""    jset_int(d, o, "excitation", static_cast<int64_t>(imp.excitation));
    return o;""",
"""    jset_int(d, o, "excitation", static_cast<int64_t>(imp.excitation));
    if (std::isfinite(imp.rms_dbfs)) jset_num(d, o, "rms_dbfs", imp.rms_dbfs);
    else jset_null(d, o, "rms_dbfs");
    jset_int(d, o, "periods", static_cast<int64_t>(imp.periods));
    jset_str(d, o, "level", imp.level_rms ? "rms" : "peak");
    return o;""")])
