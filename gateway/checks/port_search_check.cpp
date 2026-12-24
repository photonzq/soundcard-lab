// Checks of the gateway's port searched upward and of an instance's names (framework_plan.md, Section 148): CivetWeb's
// reasons for not listening read for the system's error number, the numbers that count as a port another socket holds
// on this system, a search past two ports that plain listeners hold, a range that is all taken, one try as before, a
// refusal for another reason (an address this computer does not have) that ends the search at once, and the
// directory and data-folder names of instances 1 and 3 (instance.h). Each check prints value, reference, error and
// tolerance.
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <vector>

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#include <winsock2.h>
#include <ws2tcpip.h>
using Sock = SOCKET;
static const Sock kNoSock = INVALID_SOCKET;
static void close_sock(Sock s) { closesocket(s); }
#else
#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <unistd.h>
using Sock = int;
static const Sock kNoSock = -1;
static void close_sock(Sock s) { close(s); }
#endif

#include "gw.h"
#include "instance.h"
#include "record_files.h"  // fs_path, fs_text

static int g_checks = 0, g_failed = 0;
static void check(const std::string& what, double value, double ref, double tol) {
    const double err = std::fabs(value - ref);
    const bool ok = err <= tol;
    ++g_checks;
    if (!ok) ++g_failed;
    std::printf("  %s %s: value %.9g, reference %.9g, error %.3g, tolerance %.3g\n", ok ? "ok  " : "FAIL", what.c_str(),
                value, ref, err, tol);
}
static void check_text(const std::string& what, const std::string& value, const std::string& ref) {
    ++g_checks;
    const bool ok = value == ref;
    if (!ok) ++g_failed;
    std::printf("  %s %s: value \"%s\", reference \"%s\"\n", ok ? "ok  " : "FAIL", what.c_str(), value.c_str(),
                ref.c_str());
}

// A plain listener on 127.0.0.1:port, as another program holding the port; kNoSock if the port cannot be taken.
static Sock hold(int port) {
    const Sock s = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
    if (s == kNoSock) return kNoSock;
    sockaddr_in a{};
    a.sin_family = AF_INET;
    a.sin_port = htons(static_cast<unsigned short>(port));
    inet_pton(AF_INET, "127.0.0.1", &a.sin_addr);
    if (bind(s, reinterpret_cast<sockaddr*>(&a), sizeof(a)) != 0 || listen(s, 4) != 0) {
        close_sock(s);
        return kNoSock;
    }
    return s;
}

int main() {
    std::setvbuf(stdout, nullptr, _IONBF, 0);
#ifdef _WIN32
    WSADATA wsa;
    WSAStartup(MAKEWORD(2, 2), &wsa);
#endif

    std::printf("CivetWeb's reasons read for the error number\n");
    check("Linux, a port in use", server_bind_error("cannot bind to 0.0.0.0:8765: 98 (Address already in use)"), 98, 0);
    check("Windows, a port in use",
          server_bind_error("cannot bind to 127.0.0.1:8933: 10048 (Only one usage of each socket address)"), 10048, 0);
    check("IPv6, its address's colons passed over",
          server_bind_error("cannot bind to IPv6 [::1]:8765: 98 (Address already in use)"), 98, 0);
    check("the whole message, as server_start writes it",
          server_bind_error("the server could not listen on +8765: cannot bind to +8765: 98 (Address already in use)"),
          98, 0);
    check("a message that is not a refused bind: -1",
          server_bind_error("cannot set socket option SO_EXCLUSIVEADDRUSE (entry 0)"), -1, 0);
    check("an empty reason: -1", server_bind_error(""), -1, 0);

    std::printf("the numbers that count as a taken port on this system\n");
#ifdef _WIN32
    check("WSAEADDRINUSE (10048)", server_port_taken(10048) ? 1 : 0, 1, 0);
    check("WSAEACCES (10013): held exclusively, or a range the system keeps", server_port_taken(10013) ? 1 : 0, 1, 0);
    check("WSAEADDRNOTAVAIL (10049): not taken", server_port_taken(10049) ? 1 : 0, 0, 0);
#else
    check("EADDRINUSE (98)", server_port_taken(98) ? 1 : 0, 1, 0);
    check("EACCES (13): not taken (a port below 1024)", server_port_taken(13) ? 1 : 0, 0, 0);
    check("EADDRNOTAVAIL (99): not taken", server_port_taken(99) ? 1 : 0, 0, 0);
#endif

    // Four ports in a row: the first two held by plain listeners, the others free.
    gw_init(30);
    std::srand(static_cast<unsigned>(mono_seconds() * 1e6));
    int base = 0;
    Sock a = kNoSock, b = kNoSock;
    for (int attempt = 0; attempt < 200 && base == 0; ++attempt) {
        const int p = 31000 + std::rand() % 24000;
        a = hold(p);
        b = a == kNoSock ? kNoSock : hold(p + 1);
        const Sock c = b == kNoSock ? kNoSock : hold(p + 2);
        const Sock d = c == kNoSock ? kNoSock : hold(p + 3);
        if (c != kNoSock) close_sock(c);
        if (d != kNoSock) close_sock(d);
        if (d != kNoSock) {
            base = p;
        } else {
            if (a != kNoSock) close_sock(a);
            if (b != kNoSock) close_sock(b);
        }
    }
    check("four free ports found, the first two held (1 = yes)", base != 0 ? 1 : 0, 1, 0);
    if (base != 0) {
        std::printf("a search past two held ports (from %d)\n", base);
        char err[1024] = {};
        int taken = 0;
        std::vector<std::string> skipped;
        const bool ok = server_start_search("127.0.0.1", base, 4, GATEWAY_DEFAULT_WEB, err, sizeof(err), false, &taken,
                                            &skipped);
        if (!ok) std::printf("  (%s)\n", err);
        check("listening (1 = yes)", ok ? 1 : 0, 1, 0);
        check("  the port taken: the first free one", taken, base + 2, 0);
        check("  the ports passed over", static_cast<double>(skipped.size()), 2, 0);
        for (size_t i = 0; i < skipped.size(); ++i) {
            std::printf("  passed over: %s\n", skipped[i].c_str());
            check_text("  it names its port", skipped[i].substr(0, skipped[i].find(':')),
                       std::to_string(base + static_cast<int>(i)));
            check("  for a taken port (1 = yes)", server_port_taken(server_bind_error(skipped[i])) ? 1 : 0, 1, 0);
        }
        if (ok) server_stop();

        std::printf("the whole range taken: two tries, both ports held\n");
        skipped.clear();
        err[0] = 0;
        const bool all = server_start_search("127.0.0.1", base, 2, GATEWAY_DEFAULT_WEB, err, sizeof(err), false,
                                             &taken, &skipped);
        std::printf("  (%s)\n", err);
        check("not listening (1 = yes)", all ? 0 : 1, 1, 0);
        const std::string range = "every port from " + std::to_string(base) + " to " + std::to_string(base + 1) +
                                  " is taken";
        check("  the message names the range (1 = yes)", std::string(err).find(range) == 0 ? 1 : 0, 1, 0);
        check("  and --port as the way out (1 = yes)", std::string(err).find("--port") != std::string::npos ? 1 : 0,
              1, 0);
        check("  the ports passed over: the first", static_cast<double>(skipped.size()), 1, 0);

        std::printf("one try: as before, the port or none\n");
        skipped.clear();
        err[0] = 0;
        const bool one = server_start_search("127.0.0.1", base, 1, GATEWAY_DEFAULT_WEB, err, sizeof(err), false, &taken,
                                             &skipped);
        std::printf("  (%s)\n", err);
        check("not listening (1 = yes)", one ? 0 : 1, 1, 0);
        check("  server_start's own message (1 = yes)",
              std::string(err).find("the server could not listen on 127.0.0.1:" + std::to_string(base)) == 0 ? 1 : 0,
              1, 0);
        check("  no port passed over", static_cast<double>(skipped.size()), 0, 0);
        close_sock(a);
        close_sock(b);
    }

    std::printf("a refusal for another reason ends the search at once\n");
    {
        // 192.0.2.1 (TEST-NET-1, RFC 5737) is on no computer: every port of it is refused alike
        char err[1024] = {};
        int taken = 0;
        std::vector<std::string> skipped;
        const bool ok = server_start_search("192.0.2.1", 31999, 8, GATEWAY_DEFAULT_WEB, err, sizeof(err), false, &taken,
                                            &skipped);
        std::printf("  (%s)\n", err);
        check("not listening (1 = yes)", ok ? 0 : 1, 1, 0);
        check("  no port passed over", static_cast<double>(skipped.size()), 0, 0);
        check("  a refused bind, not a taken port (1 = yes)",
              server_bind_error(err) >= 0 && !server_port_taken(server_bind_error(err)) ? 1 : 0, 1, 0);
        if (ok) server_stop();
    }

    std::printf("an instance's names (instance.h)\n");
#ifdef _WIN32
    const std::string dir1 = "Local\\scm-engine";
#else
    const std::string dir1 = "/scm-" + std::to_string(static_cast<unsigned>(getuid())) + "-engine";
#endif
    check_text("the directory of instance 1: the fixed name", gw_directory_name(1), dir1);
    check_text("the directory of instance 2: the fixed name and -2", gw_directory_name(2), dir1 + "-2");
    check("the instance before it is set", gw_instance(), 1, 0);
    const std::string folder = fs_text(fs_path("data") / "lockin_history");
    check_text("instance 1: the folder itself", gw_instance_folder(folder), folder);
    gw_set_instance(3);
    check_text("instance 3: its subfolder 3", gw_instance_folder(folder), fs_text(fs_path(folder) / "3"));
    gw_set_instance(1);

    std::printf("%d checks, %d failed\n", g_checks, g_failed);
    return g_failed == 0 ? 0 : 1;
}
