"""fra_check.cpp: the gateway's partial FRA results (interfaces.md, Section 13.2): a complete stepped result and
impulse carry no "partial" field; a stepped result and an impulse flagged RESF_PARTIAL go out with "partial": true,
and the gateway's impulse says so.

Argument: the repository root.
"""
import sys
from pathlib import Path

P = Path(sys.argv[1]) / "gateway/checks/fra_check.cpp"
OLD = '''    check_num("poll: sent 3 messages (result, impulse, status)", static_cast<double>(g_sent.size()), 3.0, 0.0);
'''
NEW = '''    check_num("poll: sent 3 messages (result, impulse, status)", static_cast<double>(g_sent.size()), 3.0, 0.0);
    check_bool("poll: a complete result has no partial field (Section 13.2)",
               fra_result_json().find("\\"partial\\"") == std::string::npos, true);

    // Results so far (interfaces.md, Section 13.2): RESF_PARTIAL on the stepped result and on the impulse.
    {
        Result& part_fra = syn_fra;  // (a Result is not copied; the synthetic ones are not used after this)
        Result& part_imp = syn_imp;
        part_fra.number = 2;
        part_fra.h.flags = RESF_PARTIAL;
        part_imp.number = 2;
        part_imp.h.flags = RESF_PARTIAL;
        g_fake_status[1] = 2.0;  // measuring
        g_fake_reply = "";
        fra_set_test_results(&part_fra, &part_imp);
        fra_poll_once_for_check();
        check_bool("partial: the stepped result says \\"partial\\": true",
                   fra_result_json().find("\\"partial\\":true") != std::string::npos, true);
        check_bool("partial: the gateway's impulse is partial", fra_impulse() != nullptr && fra_impulse()->partial, true);
        if (fra_impulse() != nullptr) {
            yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
            const std::string j = json_text(d, fra_impulse_json(d, *fra_impulse()));
            yyjson_mut_doc_free(d);
            check_bool("partial: the impulse message says \\"partial\\": true",
                       j.find("\\"partial\\":true") != std::string::npos, true);
        }
        g_fake_status[1] = 3.0;
        g_fake_reply = "Measurement complete.";
    }
'''
s = P.read_text(encoding="utf-8")
nl = "\r\n" if "\r\n" in s else "\n"
a, b = OLD.replace("\n", nl), NEW.replace("\n", nl)
if s.count(a) != 1:
    sys.exit("anchor not found once")
P.write_text(s.replace(a, b), encoding="utf-8", newline="")
print("ok")
