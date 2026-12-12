// This computer's network addresses (GetAdaptersAddresses on Windows, getifaddrs elsewhere) and the lines that tell
// where the page is opened (net_addresses.h).
#include "net_addresses.h"

#include <cstdio>
#include <cstring>

#ifdef _WIN32
#include <winsock2.h>
#include <ws2tcpip.h>
#include <iphlpapi.h>
#else
#include <arpa/inet.h>
#include <ifaddrs.h>
#include <net/if.h>
#include <netinet/in.h>
#endif

// 127.0.0.0/8 and 169.254.0.0/16, from the address in network byte order's first two bytes.
static bool skipped_ipv4(const unsigned char* b) { return b[0] == 127 || (b[0] == 169 && b[1] == 254); }

static void add_ipv4(std::vector<std::string>& out, const void* sin_addr) {
    const unsigned char* b = static_cast<const unsigned char*>(sin_addr);
    if (skipped_ipv4(b)) return;
    char text[INET_ADDRSTRLEN] = {};
    if (!inet_ntop(AF_INET, sin_addr, text, sizeof(text))) return;
    for (const std::string& s : out)
        if (s == text) return;
    out.emplace_back(text);
}

std::vector<std::string> lan_ipv4_addresses() {
    std::vector<std::string> out;
#ifdef _WIN32
    const ULONG flags = GAA_FLAG_SKIP_ANYCAST | GAA_FLAG_SKIP_MULTICAST | GAA_FLAG_SKIP_DNS_SERVER;
    ULONG size = 16 * 1024;
    std::vector<unsigned char> buf;
    ULONG rc = ERROR_BUFFER_OVERFLOW;
    for (int tries = 0; tries < 3 && rc == ERROR_BUFFER_OVERFLOW; ++tries) {  // the list may grow between the calls
        buf.resize(size);
        rc = GetAdaptersAddresses(AF_INET, flags, nullptr, reinterpret_cast<IP_ADAPTER_ADDRESSES*>(buf.data()), &size);
    }
    if (rc != NO_ERROR) return out;
    for (auto* a = reinterpret_cast<IP_ADAPTER_ADDRESSES*>(buf.data()); a; a = a->Next) {
        if (a->OperStatus != IfOperStatusUp || a->IfType == IF_TYPE_SOFTWARE_LOOPBACK) continue;
        for (auto* u = a->FirstUnicastAddress; u; u = u->Next) {
            const sockaddr* sa = u->Address.lpSockaddr;
            if (sa && sa->sa_family == AF_INET) add_ipv4(out, &reinterpret_cast<const sockaddr_in*>(sa)->sin_addr);
        }
    }
#else
    ifaddrs* list = nullptr;
    if (getifaddrs(&list) != 0) return out;
    for (ifaddrs* a = list; a; a = a->ifa_next) {
        if (!a->ifa_addr || a->ifa_addr->sa_family != AF_INET) continue;
        if (!(a->ifa_flags & IFF_UP) || (a->ifa_flags & IFF_LOOPBACK)) continue;
        add_ipv4(out, &reinterpret_cast<const sockaddr_in*>(a->ifa_addr)->sin_addr);
    }
    freeifaddrs(list);
#endif
    return out;
}

bool host_is_any(const std::string& host) { return host == "0.0.0.0" || host == "::" || host == "[::]"; }

static std::string page_url(const std::string& host, int port) {
    char text[300];
    std::snprintf(text, sizeof(text), "http://%s:%d/", host.c_str(), port);
    return text;
}

std::vector<std::string> page_address_lines(const std::string& host, int port, const std::vector<std::string>& lan) {
    std::vector<std::string> lines;
    if (!host_is_any(host)) {
        const bool here = host == "127.0.0.1" || host == "localhost" || host == "::1" || host == "[::1]";
        lines.push_back("open " + page_url(host, port) + (here ? " (this computer only)" : ""));
        return lines;
    }
    lines.push_back("open " + page_url("127.0.0.1", port) + " on this computer");
    if (lan.empty()) {
        lines.push_back("on the network: no address of this computer found; the page answers on every network "
                        "interface");
    } else {
        std::string urls;
        for (const std::string& a : lan) urls += (urls.empty() ? "" : "  ") + page_url(a, port);
        lines.push_back("on the network: " + urls);
    }
    lines.push_back("every device on these networks can open the page and control the instrument without a password; "
                    "--local-only keeps it to this computer");
    return lines;
}
