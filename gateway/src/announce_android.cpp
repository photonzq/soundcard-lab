// The announcement on Android (announce.h; framework_plan.md, Sections 159.35 and 159.37): Android's responder is
// reached from Java only (NsdManager), and the NDK has no mDNS interface, so the gateway hands its request to the app.
// announce_start keeps the instance name and the port; the gateway's service in the app reads them through
// scm_gateway_announce_request, which libgateway.so exports (main.cpp), registers the service with NsdManager, and
// reports the outcome through scm_gateway_announce_outcome, which writes the console line that the computers' gateways
// write; announce_stop withdraws the request, and the service unregisters. A gateway run from adb's shell has no app
// to do this, and says so. The instance name's HOST is the name the user gave the phone, which the app passes as
// SCM_DEVICE_NAME, since the kernel's host name on Android is not that name.
#if defined(__ANDROID__)

#include "announce.h"

#include <cstdlib>
#include <cstring>
#include <mutex>

namespace {

std::mutex g_mutex;
bool g_wanted = false;  // a request the app is to register
std::string g_name;     // the instance name asked for
int g_port = 0;
AnnounceLog g_log;

}  // namespace

std::string announce_host_label() {
    const char* name = std::getenv("SCM_DEVICE_NAME");
    return name != nullptr ? std::string(name) : std::string();
}

bool announce_start(const AnnounceRequest& request, AnnounceLog log, std::string* why) {
#ifdef SCM_NO_MDNS
    (void)request;
    (void)log;
    *why = "this gateway was built with mDNS switched off (SCM_MDNS=OFF)";
    return false;
#else
    const char* app = std::getenv("SCM_APP_ANNOUNCES");
    if (app == nullptr || std::strcmp(app, "1") != 0) {
        *why = "on Android only the app can announce the gateway, through Android's responder (NsdManager), and this "
               "gateway was not started by the app";
        return false;
    }
    {
        std::lock_guard<std::mutex> lock(g_mutex);
        g_wanted = true;
        g_name = request.name;
        g_port = request.port;
        g_log = log;
    }
    // No HOST.local address: Android names the phone's host at random (Section 159.35).
    log(announce_line_start(request.name, "Android's responder (NsdManager), by the app", "", request.port));
    return true;
#endif
}

void announce_stop() {
    std::lock_guard<std::mutex> lock(g_mutex);
    g_wanted = false;
}

int announce_android_request(char* name, int capacity) {
    std::lock_guard<std::mutex> lock(g_mutex);
    if (!g_wanted || name == nullptr || capacity <= 0) return 0;
    const std::string cut = announce_cut_utf8(g_name, static_cast<size_t>(capacity - 1));
    std::memcpy(name, cut.c_str(), cut.size() + 1);
    return g_port;
}

void announce_android_outcome(int kind, const char* got, const char* reason) {
    // Only while the request stands, and with the lock held while the line is written, so that announce_stop, which
    // the gateway calls before it shuts its console down, waits for the line: after it the app writes what follows
    // (the withdrawal) itself.
    std::lock_guard<std::mutex> lock(g_mutex);
    if (!g_wanted || !g_log) return;
    std::string line;
    if (kind == kAnnounceAndroidDone) {
        const std::string g = got != nullptr ? got : "";
        line = g.empty() || g == g_name ? announce_line_done(g_name) : announce_line_renamed(g_name, g);
    } else {
        line = announce_line_failed(reason != nullptr && reason[0] != 0 ? reason : "Android's responder refused it");
    }
    g_log(line);
}

#endif  // __ANDROID__
