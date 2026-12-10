// The compiled gateway's program: its arguments, the server and the main loop (gateway.py, main).
#include <cstdio>
#include <cstdlib>
#include <string>

#include "gw.h"

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <windows.h>
static BOOL WINAPI on_console(DWORD) {
    gw_lock();
    G->quit = true;
    gw_unlock();
    return TRUE;
}
#endif

#ifndef GATEWAY_DEFAULT_WEB
#define GATEWAY_DEFAULT_WEB "web"
#endif

int main(int argc, char** argv) {
    std::string host = "127.0.0.1", web = GATEWAY_DEFAULT_WEB;
    int port = 8765;
    double fps = 30.0;
    for (int i = 1; i < argc; ++i) {
        std::string a = argv[i];
        if (a == "--host" && i + 1 < argc) host = argv[++i];
        else if (a == "--port" && i + 1 < argc) port = std::atoi(argv[++i]);
        else if (a == "--fps" && i + 1 < argc) fps = std::atof(argv[++i]);
        else if (a == "--web" && i + 1 < argc) web = argv[++i];
        else {
            std::printf("Gateway between the engine's shared memory and the page (notes/framework/interfaces.md, "
                        "Section 8).\n\nusage: gateway [--host 127.0.0.1] [--port 8765] [--fps 30] [--web DIR]\n");
            return a == "--help" || a == "-h" ? 0 : 2;
        }
    }
    gw_init(fps);
    char err[160];
    if (!server_start(host.c_str(), port, web.c_str(), err, sizeof(err))) {
        gw_log("%s", err);
        return 1;
    }
#ifdef _WIN32
    SetConsoleCtrlHandler(on_console, TRUE);
#endif
    gw_log("accent %s (%s); open http://%s:%d/", G->accent_dark1.c_str(), G->accent_source.c_str(), host.c_str(), port);
    gw_run();
    gw_shutdown();
    server_stop();
    return 0;
}
