"""Adds to gateway/checks/fra_check.cpp the checks of the stepped table in windows (plan Section 56): the gateway
appends each window's columns, leaves a gap out and asks for it with the status command, and divides H1 by the 1 kHz
value of the result's info. Run once from the repository's root."""

from pathlib import Path

p = Path("gateway/checks/fra_check.cpp")
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")
anchor = "    // The main loop's tick reads the FRA's status while a page shows the FRA or the impedance view, and also while\n"
assert s.count(anchor) == 1, s.count(anchor)
block = r'''    // The stepped table in windows (interfaces.md, Section 13.2; plan Section 56): each window's columns are appended
    // to the run's table, a window beyond the columns held is left out and asked for with the next status command
    // (iargs[0] = 1 + the first column lacking), and H1 is divided by the 1 kHz value of the result's info.
    {
        const auto fill = [](Result& r, uint64_t number, uint32_t first, uint32_t width, uint32_t columns,
                             uint32_t flags, uint32_t normalized, double norm_db, double norm_deg) {
            r.number = number;
            r.h.channels = kFraRows;
            r.h.points = width;
            r.h.sample_rate = 48000.0;
            r.h.flags = flags;
            FraResultInfo wi = {9, -20.0, 0.07, 0.24, 12.5, 0, 0, -1, normalized, first, columns, norm_db, norm_deg};
            std::memcpy(r.raw_header + 152, &wi, sizeof(wi));
            std::vector<float> v(kFraRows * width, std::numeric_limits<float>::quiet_NaN());
            for (uint32_t c = 0; c < width; ++c) {
                v[0 * width + c] = 100.0f + static_cast<float>(first + c);  // f
                v[1 * width + c] = static_cast<float>(first + c);           // H1 dB, un-normalized
                v[2 * width + c] = 170.0f;                                  // H1 deg
            }
            r.values.resize(v.size() * sizeof(float));
            std::memcpy(r.values.data(), v.data(), r.values.size());
        };
        // the rows of the last fra_result: row r's values (NaN for null)
        const auto row = [](int r) {
            std::vector<double> out;
            yyjson_doc* doc = yyjson_read(fra_result_json().data(), fra_result_json().size(), 0);
            yyjson_val* rows = doc ? yyjson_obj_get(yyjson_doc_get_root(doc), "rows") : nullptr;
            yyjson_val* jr = rows ? yyjson_arr_get(rows, static_cast<size_t>(r)) : nullptr;
            for (size_t i = 0; jr && i < yyjson_arr_size(jr); ++i) {
                yyjson_val* x = yyjson_arr_get(jr, i);
                out.push_back(yyjson_is_num(x) ? yyjson_get_num(x) : std::numeric_limits<double>::quiet_NaN());
            }
            if (doc) yyjson_doc_free(doc);
            return out;
        };
        // iargs[0] of the last status command sent
        const auto asked = [] {
            for (auto it = g_cmds.rbegin(); it != g_cmds.rend(); ++it)
                if (it->code == CMD_FRA_STATUS) return it->iargs.empty() ? -1.0 : static_cast<double>(it->iargs[0]);
            return -2.0;
        };
        g_fake_status[0] = 9.0; g_fake_status[1] = 2.0; g_fake_status[2] = 3.0; g_fake_status[3] = 7.0;
        g_fake_reply = "";
        Result w1 = {}, w2 = {}, w3 = {};
        fill(w1, 10, 0, 3, 3, RESF_PARTIAL, 0, 0.0, 0.0);
        fra_set_test_results(&w1, nullptr);
        fra_poll_once_for_check();
        check_num("windows: the first window's 3 columns held", static_cast<double>(row(0).size()), 3.0, 0.0);
        fill(w2, 11, 5, 2, 7, RESF_PARTIAL, 0, 0.0, 0.0);  // columns 5 and 6: columns 3 and 4 are missing
        fra_set_test_results(&w2, nullptr);
        fra_poll_once_for_check();
        check_num("windows: a window beyond the columns held is left out", static_cast<double>(row(0).size()), 3.0, 0.0);
        check_bool("windows: the table so far is partial", fra_result_json().find("\"partial\":true") != std::string::npos,
                   true);
        fra_set_test_results(nullptr, nullptr);
        g_cmds.clear();
        fra_poll_once_for_check();
        check_num("windows: the next status command asks from column 3 (iargs[0] = 4)", asked(), 4.0, 0.0);
        fill(w3, 12, 3, 4, 7, 0, 1, 2.0, -20.0);  // columns 3 to 6, the complete result, normalized
        g_fake_status[1] = 3.0;
        g_fake_reply = "Measurement complete.";
        fra_set_test_results(&w3, nullptr);
        fra_poll_once_for_check();
        const std::vector<double> f = row(0), h1 = row(1), ph = row(2);
        check_num("windows: all 7 columns held", static_cast<double>(f.size()), 7.0, 0.0);
        check_num("windows: column 6's frequency (Hz)", f.size() == 7 ? f[6] : -1.0, 106.0, 0.0);
        check_num("windows: column 4's H1 divided by the 1 kHz value (dB, 4 - 2)", h1.size() == 7 ? h1[4] : -1.0, 2.0,
                  1e-6);
        check_num("windows: column 0's phase less the 1 kHz value, wrapped (170 + 20 = 190 -> -170 deg)",
                  ph.size() == 7 ? ph[0] : -1.0, -170.0, 1e-6);
        check_bool("windows: the complete table is not partial",
                   fra_result_json().find("\"partial\"") == std::string::npos, true);
        fra_set_test_results(nullptr, nullptr);
        g_cmds.clear();
        fra_poll_once_for_check();
        check_num("windows: nothing asked for once all columns are held (iargs[0] = 0)", asked(), 0.0, 0.0);
    }

'''
s = s.replace(anchor, block + anchor)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("patched", p)
