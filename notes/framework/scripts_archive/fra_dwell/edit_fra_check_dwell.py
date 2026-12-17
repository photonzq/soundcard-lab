"""gateway/checks/fra_check.cpp: the dwell of each step in fra_result (framework_plan.md, Section 90). The complete
result's info leaves dwell_max_s 0, and the gateway then gives dwell_max_ms equal to dwell_ms (240 ms); the windows'
info sets dwell_max_s to 1.6 s, and the gateway gives dwell_max_ms 1600 with dwell_ms still 240, read from the
complete table (w3), since a partial one goes out only so often and the message read after a window may be the one
before.
Usage: python edit_fra_check_dwell.py <repository root>"""
import pathlib
import sys

root = pathlib.Path(sys.argv[1])
p = root / "gateway/checks/fra_check.cpp"
raw = p.read_bytes()
crlf = raw.count(b"\r\n") > raw.count(b"\n") / 2
s = raw.decode("utf-8").replace("\r\n", "\n")

pairs = [
    # a reader of one number field of the last fra_result, before the first use
    ("""    g_fake_status[0] = 7.0; g_fake_status[1] = 3.0; g_fake_status[2] = 3.0; g_fake_status[3] = 3.0;
    g_fake_reply = "Measurement complete.";
    g_sent.clear();
    fra_set_test_results(&syn_fra, &syn_imp);
""",
     """    // a number field of the last fra_result (NaN where it is missing)
    const auto result_num = [](const char* key) {
        yyjson_doc* doc = yyjson_read(fra_result_json().data(), fra_result_json().size(), 0);
        yyjson_val* v = doc ? yyjson_obj_get(yyjson_doc_get_root(doc), key) : nullptr;
        const double x = v && yyjson_is_num(v) ? yyjson_get_num(v) : std::numeric_limits<double>::quiet_NaN();
        if (doc) yyjson_doc_free(doc);
        return x;
    };
    g_fake_status[0] = 7.0; g_fake_status[1] = 3.0; g_fake_status[2] = 3.0; g_fake_status[3] = 3.0;
    g_fake_reply = "Measurement complete.";
    g_sent.clear();
    fra_set_test_results(&syn_fra, &syn_imp);
"""),
    ("""    check_bool("poll: a complete result has no partial field (Section 13.2)",
               fra_result_json().find("\\"partial\\"") == std::string::npos, true);
""",
     """    check_bool("poll: a complete result has no partial field (Section 13.2)",
               fra_result_json().find("\\"partial\\"") == std::string::npos, true);
    // each step's own dwell (plan Section 90): dwell_ms the shortest, dwell_max_ms the longest; finfo leaves
    // dwell_max_s 0, and the gateway then gives the one dwell twice
    check_num("poll: dwell_ms, the shortest step's dwell (ms)", result_num("dwell_ms"), 240.0, 1e-9);
    check_num("poll: dwell_max_ms where the info's dwell_max_s is 0, equal to dwell_ms (ms; plan Section 90)",
              result_num("dwell_max_ms"), 240.0, 1e-9);
"""),
    ("""            FraResultInfo wi = {9, -20.0, 0.07, 0.24, 12.5, 0, 0, -1, normalized, first, columns, norm_db, norm_deg};
""",
     """            FraResultInfo wi = {9, -20.0, 0.07, 0.24, 12.5, 0, 0, -1, normalized, first, columns, norm_db, norm_deg,
                                1.6};  // the steps dwell 0.24 to 1.6 s (plan Section 90)
"""),
    # after the complete table: a partial one goes out only so often (fra.cpp), so the message read after a window
    # may still be the one before
    ("""        check_bool("windows: the complete table is not partial",
                   fra_result_json().find("\\"partial\\"") == std::string::npos, true);
""",
     """        check_bool("windows: the complete table is not partial",
                   fra_result_json().find("\\"partial\\"") == std::string::npos, true);
        check_num("windows: dwell_ms, the shortest step's dwell (ms)", result_num("dwell_ms"), 240.0, 1e-9);
        check_num("windows: dwell_max_ms, the info's dwell_max_s, the longest step's dwell (ms; plan Section 90)",
                  result_num("dwell_max_ms"), 1600.0, 1e-9);
"""),
]
for old, new in pairs:
    if s.count(old) != 1:
        raise SystemExit(f"{s.count(old)} occurrences of {old[:70]!r}")
    s = s.replace(old, new)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("gateway/checks/fra_check.cpp edited;", "CRLF" if crlf else "LF")
