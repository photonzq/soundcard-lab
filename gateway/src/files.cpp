// Current traces as CSV (interfaces.md, Section 8.2; frontend/scm_client/filesweb.py and datafiles.py).
#include <charconv>
#include <cmath>
#include <cstring>
#include <ctime>
#include <string>
#include <string_view>

#include "civetweb.h"
#include "defaults.h"
#include "gw.h"
#include "main_page.h"
#include "modules.h"
#include "preview.h"
#include "record_web.h"

namespace {

struct TraceSpec {
    const char* key;
    const char* title;
    const char* settings;
    bool time;
    bool output;
};

// Sorted for the state message's list of available downloads.
constexpr TraceSpec kTraces[] = {
    {"out_scope", "Output: the samples given to the output device, time from the preview's trigger", "preview", true, true},
    {"out_spectrum", "Output spectrum in dBFS", "preview", false, true},
    {"scope", "Scope: the input's samples of the trace shown, time from the trigger", "scope", true, false},
    {"spectrum", "Spectrum: one-sided power of the input in dBFS (a full-scale sine reads 0 dBFS); a cross row holds "
                 "the cross-spectrum of the pair; -300 stands for a value that is not positive", "spectrum", false, false},
};

struct Trace {
    uint32_t channels = 0;
    bool cross = false;
    double x0 = 0.0, dx = 0.0;
    std::vector<float> values;
    std::string info;
};

bool trace_available(const TraceSpec& spec) {
    if (spec.output) {
        const OutputMonitor* mon = preview_monitor();
        return mon != nullptr && (spec.time ? mon->scope.has_last && mon->scope.has_last_raw : mon->spectrum.segments > 0);
    }
    return spec.time ? G->stream != nullptr && main_scope_result() != nullptr : main_spectrum_result() != nullptr;
}

bool trace_values(const TraceSpec& spec, Trace* trace, yyjson_mut_doc* d, yyjson_mut_val* meta) {
    if (!trace_available(spec)) return false;
    if (spec.output) {
        const OutputMonitor& mon = *preview_monitor();
        jset_num(d, meta, "sample_rate", mon.rate);
        if (spec.time) {
            trace->channels = mon.channels;
            trace->x0 = mon.scope.last.x0;
            trace->dx = 1.0 / mon.rate;
            trace->values = mon.scope.last_raw;
        } else {
            const Spectrum& s = mon.spectrum;
            if (!spectrum_dbfs(&s, &trace->values, &trace->channels, &trace->cross)) return false;
            trace->dx = mon.rate / s.nfft;
            jset_int(d, meta, "nfft", s.nfft);
            jset_str(d, meta, "window", kWindowNames[s.window_kind]);
            jset_int(d, meta, "segments", s.segments);
        }
        return true;
    }
    const Result& result = *(spec.time ? main_scope_result() : main_spectrum_result());
    const ResultBuffer& h = result.h;
    jset_str(d, meta, "source", "engine");
    trace->x0 = h.x0;
    if (spec.time) {
        StreamMap* stream = G->stream;
        // The plotted trace can be min/max pairs. Copy the original sample range, and refuse it if overwritten.
        if (!stream_copy_range(stream, h.first_index, h.end_index, &trace->values)) return false;
        trace->channels = stream->channels;
        trace->dx = 1.0 / stream->rate;
        jset_val(d, meta, "first_index", yyjson_mut_uint(d, h.first_index));
        jset_bool(d, meta, "triggered", (h.flags & RESF_TRIGGERED) != 0);
        jset_num(d, meta, "sample_rate", stream->rate);
    } else {
        if (h.channels == 0 || h.points == 0) return false;
        trace->channels = h.channels;
        trace->cross = (h.flags & RESF_CROSS) != 0;
        trace->dx = h.dx;
        trace->values.assign(result.f32(), result.f32() + static_cast<size_t>(h.channels) * h.points);
        jset_int(d, meta, "nfft", h.nfft);
        jset_str(d, meta, "window", h.window < kProcWindows ? kWindowNames[h.window] : std::to_string(h.window));
        jset_val(d, meta, "segments", yyjson_mut_uint(d, h.segments));
        jset_num(d, meta, "enbw_bins", h.enbw_bins);
        jset_num(d, meta, "sample_rate", h.sample_rate);
    }
    return true;
}

void csv_number(std::string* text, double value) {
    if (!std::isfinite(value)) return;  // missing values have empty cells
    char digits[32];
    const auto r = std::to_chars(digits, digits + sizeof(digits), value, std::chars_format::general);
    text->append(digits, r.ptr);
}

std::string trace_csv(const TraceSpec& spec, const Trace& trace) {
    std::string text = "# " + std::string(spec.title) + "\n# unit: " + (spec.time ? "FS" : "dBFS") +
                       "\n# info: " + trace.info + (spec.time ? "\ntime_s" : "\nfrequency_hz");
    const uint32_t channels = trace.channels;
    for (uint32_t c = 0; c < channels; ++c) {
        if (trace.cross && c + 1 == channels)
            text += ",cross";
        else
            text += (spec.output ? ",out" : ",ch") + std::to_string(c + 1);
    }
    text += '\n';
    const size_t points = trace.values.size() / channels;
    // Sample rings are frame-major. FFT results store one contiguous row per channel.
    for (size_t i = 0; i < points; ++i) {
        csv_number(&text, trace.x0 + static_cast<double>(i) * trace.dx);
        for (uint32_t c = 0; c < channels; ++c) {
            text += ',';
            csv_number(&text, trace.values[spec.time ? i * channels + c : c * points + i]);
        }
        text += '\n';
    }
    return text;
}

int files_page(mg_connection* conn, void*) {
    http_send_file(conn, web_dir() + "/files.html", "Cache-Control: no-store\r\n");
    return 200;
}

int files_trace(mg_connection* conn, void*) {
    const mg_request_info* request = mg_get_request_info(conn);
    const std::string_view uri = request->local_uri ? request->local_uri : "";
    constexpr std::string_view prefix = "/api/trace/", suffix = ".csv";
    const TraceSpec* spec = nullptr;
    if (std::strcmp(request->request_method, "GET") == 0 && uri.starts_with(prefix) && uri.ends_with(suffix)) {
        const std::string_view key = uri.substr(prefix.size(), uri.size() - prefix.size() - suffix.size());
        for (const TraceSpec& candidate : kTraces)
            if (key == candidate.key) spec = &candidate;
    }
    if (spec == nullptr) {
        http_not_found(conn);
        return 404;
    }
    Trace trace;
    {
        // Copy the values and settings together. CSV formatting and the HTTP write run after unlocking.
        std::lock_guard<std::mutex> lock(G->mu);
        yyjson_mut_doc* d = yyjson_mut_doc_new(nullptr);
        yyjson_mut_val* meta = yyjson_mut_obj(d);
        if (trace_values(*spec, &trace, d, meta)) {
            jset_val(d, meta, "settings", jcopy(d, store_obj(&G->store, spec->settings)));
            trace.info = json_text(d, meta);
        }
        yyjson_mut_doc_free(d);
    }
    if (trace.info.empty() || trace.channels == 0 || trace.values.empty() || trace.values.size() % trace.channels != 0) {
        http_send(conn, 404, "text/plain", "no " + std::string(spec->key) + " result yet");
        return 404;
    }
    const std::time_t now = std::time(nullptr);
    std::tm tm{};
#ifdef _WIN32
    localtime_s(&tm, &now);
#else
    localtime_r(&now, &tm);
#endif
    char date[20] = {};
    std::strftime(date, sizeof(date), "%Y%m%d-%H%M%S", &tm);
    const std::string headers = "Content-Disposition: attachment; filename=\"" + std::string(spec->key) + "-" +
                                date + ".csv\"\r\nCache-Control: no-store\r\n";
    http_send(conn, 200, "text/csv; charset=utf-8", trace_csv(*spec, trace), headers.c_str());
    return 200;
}

}  // namespace

void files_init() {
    server_route("/files$", files_page);
    server_route("/api/trace/", files_trace);
}

bool files_handle(const char* kind, const Msg* m) {
    return std::strcmp(kind, "files") == 0 && record_web_delete(m);
}

void files_state(yyjson_mut_doc* d, yyjson_mut_val* m) {
    yyjson_mut_val* f = default_copy(d, "files");
    yyjson_mut_val* keys = yyjson_mut_arr(d);
    for (const TraceSpec& spec : kTraces)
        if (trace_available(spec)) yyjson_mut_arr_append(keys, yyjson_mut_str(d, spec.key));
    jset_val(d, f, "available", keys);
    record_web_state(d, f);
    jset_val(d, m, "files", f);
}

void files_lockin_history_state(yyjson_mut_doc* d, yyjson_mut_val* lockin) {
    (void)d; (void)lockin;
}
