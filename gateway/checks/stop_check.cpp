// Exercise the HTTP Stop route with a synthetic command header and no audio device.
#include <chrono>
#include <cstdio>
#include <thread>

#include "civetweb.h"
#include "gw.h"

int main() {
    using namespace std::chrono_literals;
    gw_init(30);
    const int port = 31000 + static_cast<int>(static_cast<uint64_t>(mono_seconds() * 1e6) % 24000);
    char err[160] = {};
    if (!server_start("127.0.0.1", port, GATEWAY_DEFAULT_WEB, err, sizeof(err))) {
        std::printf("FAIL starting server: %s\n", err);
        return 1;
    }

    CommandHeader commands{};
    const auto engine = std::make_shared<EngineLink>();
    engine->cmdv.hdr = &commands;
    bool latched = false;
    int connected_status = 0;
    mg_connection* request = nullptr;
    {
        // Simulate both a page doing work and another command waiting for an engine reply.
        const std::lock_guard gateway_lock(G->mu);
        const std::lock_guard command_lock(engine->cmd_mu);
        gw_set_engine(engine);
        request = mg_connect_client("127.0.0.1", port, 0, err, sizeof(err));
        if (request) {
            // Withhold the body until the Stop is visible in the shared command header.
            mg_printf(request, "POST /stop HTTP/1.1\r\nHost: localhost\r\nContent-Type: application/json\r\n"
                               "Content-Length: 2\r\nConnection: close\r\n\r\n");
            const auto deadline = std::chrono::steady_clock::now() + 2s;
            while (commands.stop_requested.load(std::memory_order_acquire) == 0 &&
                   std::chrono::steady_clock::now() < deadline)
                std::this_thread::sleep_for(1ms);
            latched = commands.stop_requested.load(std::memory_order_acquire) == 1;
            mg_write(request, "{}", 2);
        }
    }
    // The handler can now update the page state and send its reply.
    if (request) {
        if (mg_get_response(request, err, sizeof(err), 2000) >= 0)
            connected_status = mg_get_response_info(request)->status_code;
        mg_close_connection(request);
    }
    gw_lock();
    gw_set_engine(nullptr);
    gw_unlock();
    std::printf("%s Stop latched before the body and while the gateway and command locks were held\n",
                latched ? "ok" : "FAIL");
    std::printf("%s connected Stop status: %d (expected 200)\n", connected_status == 200 ? "ok" : "FAIL",
                connected_status);

    int disconnected_status = 0;
    request = mg_download("127.0.0.1", port, 0, err, sizeof(err),
                          "POST /stop HTTP/1.1\r\nHost: localhost\r\nContent-Type: application/json\r\n"
                          "Content-Length: 2\r\nConnection: close\r\n\r\n{}");
    if (request) {
        disconnected_status = mg_get_response_info(request)->status_code;
        mg_close_connection(request);
    }
    std::printf("%s disconnected Stop status: %d (expected 503)\n",
                disconnected_status == 503 ? "ok" : "FAIL", disconnected_status);
    const bool advanced_once = commands.stop_requested.load(std::memory_order_acquire) == 1;
    std::printf("%s Stop advanced the generation once\n", advanced_once ? "ok" : "FAIL");
    server_stop();
    return !(latched && connected_status == 200 && disconnected_status == 503 && advanced_once);
}
