"""gateway/checks/main_check.cpp gains check_log_readout (framework_plan.md, Section 131): the Meters trend's log takes
its spectrum readings from the engine's newest result with a page open, with no page, with nothing new, under Hold
plots, after an engine reconnect and after a settings change, through main_readout_due and the real log in a data folder
of the check's own. Each edit replaces a text found exactly once; the file keeps its line ends. Run from the
repository's root.
"""
import pathlib

CHECK = "gateway/checks/main_check.cpp"

FUNC = r'''// The Meters trend's log takes its spectrum readings from the engine's newest result also when no page takes the results
// and under Hold plots, which the log ignores (framework_plan.md, Section 131), where it logged the result a page last
// took (meters_csv_and_dsp_review.md reproduced it): a one-channel 4096-point spectrum at 48 kHz with one line at
// -12 dBFS and the other bins at -140 dBFS, its line moved from bin to bin (a bin is 11.71875 Hz). main_readout_due is
// the gateway loop's readout, given whether the pages' copies were taken in its pass; main_readout is the pages' readout,
// which is what the log was given before. The log writes to a data folder of the check's own, removed at the end.
static void check_log_readout() {
    std::printf("the Meters log's readout from the engine's newest results (plan Section 131)\n");
    main_init();
    std::vector<uint64_t> mem;
    ResultsMap* r = make_results(&mem);
    StreamMap* stream = new StreamMap();
    stream->rate = 48000;
    stream->channels = 1;
    stream->name = "stand-in-str-0";
    G->stream = stream;
    G->results = r;
    gw_set_command_hook(stand_in);
    yyjson_mut_val* meas = store_obj(&G->store, "measure");
    jset_num(G->store.doc, meas, "f_lo", 20.0);
    jset_num(G->store.doc, meas, "f_hi", 20000.0);
    jset_int(G->store.doc, meas, "harmonics", 9);
    uint64_t end = 0;
    auto publish = [&](uint32_t bin) {
        ResultBuffer* b = results_begin(r->m.base, 1);
        b->kind = RES_SPECTRUM;
        b->channels = 1;
        b->points = 2049;
        b->flags = 0;
        b->first_index = end;
        end += 4096;
        b->end_index = end;
        b->x0 = 0.0;
        b->dx = 48000.0 / 4096.0;
        b->sample_rate = 48000.0;
        b->segments = 1;
        b->window = 1;  // Hann (kWindowNames)
        b->average = 0;
        b->average_count = 1;
        b->scaling = 0;
        b->enbw_bins = 1.5;
        b->nfft = 4096;
        b->hop = 2048;
        b->equivalent_segments = 1.0;
        b->cross_form = 0;
        b->cross_a = 0;
        b->cross_b = 0;
        float* v = results_values(b);
        for (uint32_t i = 0; i < 2049; ++i) v[i] = -140.0f;
        v[bin] = -12.0f;
        results_publish(r->m.base, 1, b);
    };

    // a data folder of the check's own, set as the Files page sets it
    std::error_code ec;
    const uint64_t nonce = static_cast<uint64_t>(std::chrono::steady_clock::now().time_since_epoch().count());
    const std::filesystem::path tmp =
        std::filesystem::temp_directory_path(ec) / ("scm-main-check-log-" + std::to_string(nonce));
    std::filesystem::create_directories(tmp, ec);
    {
        const std::string dir = tmp.generic_string();
        yyjson_mut_doc* md = yyjson_mut_doc_new(nullptr);
        yyjson_mut_val* rec = yyjson_mut_obj(md);
        yyjson_mut_obj_add_str(md, rec, "type", "record");
        yyjson_mut_obj_add_strncpy(md, rec, "dir", dir.data(), dir.size());
        char* txt = yyjson_mut_val_write(rec, 0, nullptr);
        Msg m;
        if (txt != nullptr && msg_parse(txt, std::strlen(txt), &m)) {
            gw_handle("record", &m);
            msg_free(&m);
        }
        std::free(txt);
        yyjson_mut_doc_free(md);
    }
    check_int("log: the data folder is the check's own",
              record_folder().find("scm-main-check-log-") != std::string::npos ? 1 : 0, 1);

    // one trend trace, the peak frequency of channel 1 in Hz, from page 7, saving
    MetersLog* lg = meters_log();
    const bool was_enabled = lg->enabled;
    meters_log_enable(true);
    MlogTrace tr;
    tr.key = "peak_freq:0:Hz";
    tr.reading = "peak_freq";
    tr.ch = 0;
    tr.unit = "Hz";
    mlog_set_page_traces(lg, 7, {tr});
    mlog_set_recording(lg, true);
    auto value_of = [&](const std::string& readout) {
        bool fed = false;
        const double x = mlog_value(tr, "readout", readout, &fed);
        return fed ? x : std::numeric_limits<double>::quiet_NaN();
    };
    const double nan = std::numeric_limits<double>::quiet_NaN();

    // 1. A page open: the pages' copies are taken in the pass, and the log is given the pages' readout.
    publish(80);
    main_send_traces();
    std::string logged = main_readout_due(true);
    check_num("log, a page open: the peak frequency logged (Hz)", value_of(logged), 937.5, 1e-9);
    // 2. The page closed (its trace held while saving) and a second result that no page takes.
    meters_log_page_closed(7);
    publish(160);
    logged = main_readout_due(false);
    check_num("log, no page: the engine's newest result logged (Hz)", value_of(logged), 1875.0, 1e-9);
    check_num("log, no page: the pages' readout, which the log was given before (Hz)", value_of(main_readout()), 937.5,
              1e-9);
    // 3. Nothing new: the same reading, not measured again.
    uint64_t runs = main_spectral_measurement_runs();
    logged = main_readout_due(false);
    check_num("log, nothing new: the same reading (Hz)", value_of(logged), 1875.0, 1e-9);
    check_int("log, nothing new: not measured again", static_cast<int64_t>(main_spectral_measurement_runs() - runs), 0);
    // 4. Hold plots with a page open: the pages' copies are not taken, the log follows the engine, and each readout
    // keeps its own measurements, so only the new spectrum is measured.
    publish(240);
    runs = main_spectral_measurement_runs();
    logged = main_readout_due(false);
    const std::string shown = main_readout();
    check_num("Hold plots: the log follows the engine (Hz)", value_of(logged), 2812.5, 1e-9);
    check_num("Hold plots: the pages' readout stays (Hz)", value_of(shown), 937.5, 1e-9);
    check_int("Hold plots: one measurement, of the new spectrum",
              static_cast<int64_t>(main_spectral_measurement_runs() - runs), 1);
    // 5. An engine reconnected with no page: the pages' copies are gone; the log reads the newest result again.
    main_results_closed();
    logged = main_readout_due(false);
    check_num("reconnect: the log reads the newest result (Hz)", value_of(logged), 2812.5, 1e-9);
    check_num("reconnect: the pages' readout has no spectrum (none)", value_of(main_readout()), nan, 0.0);
    // 6. A settings change (Restart): nothing of the old settings is logged, and the next result is.
    {
        const char* txt = "{\"type\":\"spectrum\",\"action\":\"restart\"}";
        Msg m;
        if (msg_parse(txt, std::strlen(txt), &m)) {
            gw_handle("spectrum", &m);
            msg_free(&m);
        }
    }
    logged = main_readout_due(false);
    check_num("restart: no reading of the old settings (none)", value_of(logged), nan, 0.0);
    publish(80);
    logged = main_readout_due(false);
    check_num("restart: the next result logged (Hz)", value_of(logged), 937.5, 1e-9);

    mlog_set_recording(lg, false);  // Stop saving writes what is pending
    check_int("log: rows written to the check's data folder",
              std::filesystem::exists(tmp / "meters_log" / "seg-1.mlg", ec) ? 1 : 0, 1);
    mlog_clear(lg);
    mlog_set_page_traces(lg, 7, {});
    meters_log_enable(was_enabled);
    gw_set_command_hook(nullptr);
    G->stream = nullptr;
    G->results = nullptr;
    main_results_closed();
    delete r;
    delete stream;
    std::filesystem::remove_all(tmp, ec);
}

'''

EDITS = [
    ("#include <cmath>\n#include <complex>\n", "#include <chrono>\n#include <cmath>\n#include <complex>\n"),
    ("#include <cstring>\n#include <limits>\n", "#include <cstring>\n#include <filesystem>\n#include <limits>\n"),
    ('#include "measure.h"\n#include "modules.h"\n', '#include "measure.h"\n#include "meters_log.h"\n#include "modules.h"\n'),
    ("int main() {\n", FUNC + "int main() {\n"),
    ("    check_gateway();\n    gw_unlock();\n", "    check_gateway();\n    check_log_readout();\n    gw_unlock();\n"),
]


def main():
    p = pathlib.Path(CHECK)
    raw = p.read_bytes()
    if b"\0" in raw:
        raise SystemExit("a NUL byte: the file was read stale")
    crlf = b"\r\n" in raw
    text = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in EDITS:
        if text.count(old) != 1:
            raise SystemExit(f"not found once: {old[:80]!r}")
        text = text.replace(old, new)
    if crlf:
        text = text.replace("\n", "\r\n")
    p.write_bytes(text.encode("utf-8"))
    print("edited", CHECK)


if __name__ == "__main__":
    main()
