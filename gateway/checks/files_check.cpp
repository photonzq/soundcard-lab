// The current-trace CSV routes (interfaces.md, Section 8.2) over HTTP, fed with synthetic engine mappings.
#include <cstdio>
#include <cstring>
#include <limits>
#include <string>
#include <vector>

#include "civetweb.h"
#include "gw.h"
#include "modules.h"
#include "preview.h"

static int failures = 0;

static void check(const char* what, int actual, int expected) {
    const bool ok = actual == expected;
    failures += !ok;
    std::printf("%s %s: value %d, reference %d, error %d, tolerance 0\n",
                ok ? "ok" : "FAIL", what, actual, expected, actual - expected);
}

struct Reply {
    int status = 0;
    std::string body, attachment, cache;
};

static Reply get(int port, const char* path) {
    char err[160] = {};
    Reply out;
    mg_connection* c = mg_download("127.0.0.1", port, 0, err, sizeof(err),
                                   "GET %s HTTP/1.0\r\nHost: localhost\r\nConnection: close\r\n\r\n", path);
    if (!c) {
        std::printf("HTTP request failed: %s\n", err);
        return out;
    }
    const mg_response_info* info = mg_get_response_info(c);
    if (info) {
        out.status = info->status_code;
        for (int i = 0; i < info->num_headers; ++i) {
            const auto& h = info->http_headers[i];
            if (std::strcmp(h.name, "Content-Disposition") == 0) out.attachment = h.value;
            if (std::strcmp(h.name, "Cache-Control") == 0) out.cache = h.value;
        }
    }
    char data[4096];
    int n;
    while ((n = mg_read(c, data, sizeof(data))) > 0) out.body.append(data, n);
    mg_close_connection(c);
    return out;
}

int main() {
    gw_init(30);
    const uint64_t nonce = static_cast<uint64_t>(mono_seconds() * 1e6);
    int port = 31000 + static_cast<int>(nonce % 24000);
    char err[160] = {};
    if (!server_start("127.0.0.1", port, GATEWAY_DEFAULT_WEB, err, sizeof(err))) {
        std::printf("FAIL %s\n", err);
        return 1;
    }
    check("Files page is served", get(port, "/files").status, 200);
    check("an absent scope trace returns 404", get(port, "/api/trace/scope.csv").status, 404);
    check("an unknown trace returns 404", get(port, "/api/trace/unknown.csv").status, 404);

    const ResultSlotRequest slots[] = {{RES_SCOPE, 0, 2, 8, "scope"}, {RES_SPECTRUM, 0, 3, 8, "spectrum"}};
    const uint64_t result_bytes = results_layout_bytes(slots, 2);
    const uint64_t stream_bytes = stream_layout(1024, 2, 16).total_bytes;
    const std::string prefix = "scm-files-check-" + std::to_string(nonce);
    SharedMapping results = {}, input = {}, output = {};
    StreamViews in, out;
    const bool made = shm_create(&results, (prefix + "-results").c_str(), result_bytes, err, sizeof(err)) &&
                      results_init(results.base, result_bytes, slots, 2, 1) &&
                      shm_create(&input, (prefix + "-input").c_str(), stream_bytes, err, sizeof(err)) &&
                      stream_init(input.base, stream_bytes, 1, 48000, 2, 1024, 512, 16, &in) &&
                      shm_create(&output, (prefix + "-output").c_str(), stream_bytes, err, sizeof(err)) &&
                      stream_init(output.base, stream_bytes, 1, 48000, 2, 1024, 512, 16, &out);
    check("synthetic mappings created", made, 1);
    if (made) {
        // Supply four raw frames but a two-point min/max display, so CSV must read the input ring.
        const float x[] = {0.25f, -0.5f, 0.125f, 0.25f, 0.375f, -0.25f, 0.5f, 0.125f};
        ring_write(&in.ring, x, 4);
        ResultBuffer* scope = results_begin(results.base, 0);
        scope->kind = RES_SCOPE;
        scope->channels = 2;
        scope->points = 2;
        scope->flags = RESF_MINMAX | RESF_TRIGGERED;
        scope->end_index = 4;
        scope->x0 = -1.0 / 48000;
        scope->dx = 4.0 / 48000;
        results_publish(results.base, 0, scope);
        ResultBuffer* spec = results_begin(results.base, 1);
        spec->kind = RES_SPECTRUM;
        spec->channels = 3;
        spec->points = 2;
        spec->flags = RESF_CROSS;
        spec->dx = 100.0;
        spec->sample_rate = 48000;
        spec->window = 1;
        const float spectrum[] = {-20, -21, -30, -31, -40, std::numeric_limits<float>::quiet_NaN()};
        std::memcpy(results_values(spec), spectrum, sizeof(spectrum));
        results_publish(results.base, 1, spec);

        gw_lock();
        G->stream = stream_open((prefix + "-input").c_str());
        G->results = results_open((prefix + "-results").c_str());
        const bool attached = G->stream && G->results;
        if (attached) main_send_traces();
        yyjson_mut_val* preview = preview_settings();
        jset_str(G->store.doc, preview, "trigger", "free");
        jset_int(G->store.doc, preview, "nfft", 256);
        const bool opened = preview_open((prefix + "-output").c_str(), 1);
        if (opened) {
            OutputMonitor* mon = preview_monitor();
            reader_start_at(&mon->reader, 0);
            std::vector<float> frames(2 * 512);
            for (size_t i = 0; i < 512; ++i) {
                const float s = i % 16 < 8 ? 0.25f : -0.25f;
                frames[2 * i] = s;
                frames[2 * i + 1] = -0.5f * s;
            }
            BlockRecord block = {0, 0, 0, 512, BLK_SESSION_START};
            blocks_append(&out.blocks, &block);
            ring_write(&out.ring, frames.data(), 512);
            monitor_poll(mon);
            monitor_scope_trace(mon, 32);
        }
        const std::string state = gw_state_message();
        gw_unlock();
        check("input mappings attached", attached, 1);
        check("output monitor attached", opened, 1);
        check("CSV availability in state", state.find("\"available\":[\"out_scope\",\"out_spectrum\",\"scope\",\"spectrum\"]")
              != std::string::npos, 1);

        const Reply a = get(port, "/api/trace/scope.csv");
        check("scope download status", a.status, 200);
        check("scope attached under a dated CSV name", a.attachment.starts_with("attachment; filename=\"scope-"), 1);
        check("scope download bypasses browser cache", a.cache == "no-store", 1);
        check("scope exports the raw samples and trigger-relative time",
              a.body.find("time_s,ch1,ch2\n") != std::string::npos &&
              a.body.find(",0.25,-0.5\n0,0.125,0.25\n") != std::string::npos &&
              a.body.find(",0.5,0.125\n") != std::string::npos, 1);
        const Reply b = get(port, "/api/trace/spectrum.csv");
        check("spectrum download status", b.status, 200);
        check("spectrum preserves the cross row and blanks a missing value",
              b.body.find("frequency_hz,ch1,ch2,cross\n0,-20,-30,-40\n100,-21,-31,\n") != std::string::npos, 1);
        const Reply c = get(port, "/api/trace/out_scope.csv");
        check("output scope contains the preview's raw samples", c.status == 200 &&
              c.body.find("time_s,out1,out2\n") != std::string::npos && c.body.find(",0.25,-0.125\n") != std::string::npos, 1);
        const Reply d = get(port, "/api/trace/out_spectrum.csv");
        check("output spectrum contains both output channels", d.status == 200 &&
              d.body.find("frequency_hz,out1,out2\n") != std::string::npos, 1);
        check("repeating the output spectrum export keeps the same data",
              get(port, "/api/trace/out_spectrum.csv").body == d.body, 1);

        const std::vector<float> overwrite(2 * 512, 0.0f);
        ring_write(&in.ring, overwrite.data(), 512);
        ring_write(&in.ring, overwrite.data(), 512);
        check("an overwritten raw trace returns 404", get(port, "/api/trace/scope.csv").status, 404);

        gw_lock();
        preview_engine_lost();
        stream_close(G->stream);
        results_close(G->results);
        G->stream = nullptr;
        G->results = nullptr;
        main_results_closed();
        gw_unlock();
    }
    shm_close(&output);
    shm_close(&input);
    shm_close(&results);
    server_stop();
    std::printf("%d failed\n", failures);
    return failures != 0;
}
