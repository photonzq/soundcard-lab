// This computer's network addresses (GetAdaptersAddresses on Windows; getifaddrs, and /proc/net/if_inet6 for IPv6, on
// Linux, or a netlink dump where Android keeps that file from an app) and the lines that tell where the page is opened (net_addresses.h).
#include "net_addresses.h"

#include <cstdio>
#include <cstring>

#include "listen_address.h"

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
#if defined(__ANDROID__)
#include <linux/netlink.h>
#include <linux/rtnetlink.h>
#include <sys/socket.h>
#include <unistd.h>
#endif

// 127.0.0.0/8 and 169.254.0.0/16, from the address in network byte order's first two bytes.
static bool skipped_ipv4(const unsigned char* b) { return b[0] == 127 || (b[0] == 169 && b[1] == 254); }

static void add_unique(std::vector<std::string>& out, const char* text) {
    for (const std::string& s : out)
        if (s == text) return;
    out.emplace_back(text);
}

static void add_ipv4(std::vector<std::string>& out, const void* sin_addr) {
    const unsigned char* b = static_cast<const unsigned char*>(sin_addr);
    if (skipped_ipv4(b)) return;
    char text[INET_ADDRSTRLEN] = {};
    if (!inet_ntop(AF_INET, sin_addr, text, sizeof(text))) return;
    add_unique(out, text);
}

// Global unicast (2000::/3) and unique-local (fc00::/7) addresses, the ones another computer can reach (RFC 4291,
// Section 2.4; RFC 4193, Section 3.1). That leaves out the loopback ::1, the link-local fe80::/10 (a browser takes no
// zone index in a page's address), multicast ff00::/8 and the IPv4-mapped ::ffff:0:0/96.
static bool listed_ipv6_bytes(const unsigned char* b) { return (b[0] & 0xe0) == 0x20 || (b[0] & 0xfe) == 0xfc; }

#ifdef _WIN32
// Windows' adapters' addresses (below); Linux reads /proc/net/if_inet6 instead (if_inet6_entry).
static void add_ipv6(std::vector<std::string>& out, const void* sin6_addr) {
    if (!listed_ipv6_bytes(static_cast<const unsigned char*>(sin6_addr))) return;
    char text[INET6_ADDRSTRLEN] = {};
    if (!inet_ntop(AF_INET6, sin6_addr, text, sizeof(text))) return;
    add_unique(out, text);
}
#endif

bool ipv6_listed(const std::string& address) {
    unsigned char b[16] = {};
    return inet_pton(AF_INET6, listen_address::bare(address).c_str(), b) == 1 && listed_ipv6_bytes(b);
}

// A line of Linux's /proc/net/if_inet6, as net/ipv6/addrconf.c's if6_seq_show writes it ("%pi6 %02x %02x %02x %02x
// %8s"): the address as 32 hexadecimal digits, the interface's index, the prefix length, the scope, the address's flags
// (the low byte of ifa_flags) and the interface's name. Flags that leave an address out (include/uapi/linux/if_addr.h):
// IFA_F_TEMPORARY 0x01 (a privacy address that changes daily), IFA_F_DADFAILED 0x08, IFA_F_DEPRECATED 0x20 and
// IFA_F_TENTATIVE 0x40 (not usable, or not yet).
bool if_inet6_entry(const std::string& line, std::string* address, std::string* ifname) {
    char hex[33] = {}, name[64] = {};
    unsigned index = 0, prefix = 0, scope = 0, flags = 0;
    if (std::sscanf(line.c_str(), "%32s %x %x %x %x %63s", hex, &index, &prefix, &scope, &flags, name) != 6) return false;
    if (std::strlen(hex) != 32) return false;
    unsigned char b[16] = {};
    for (int i = 0; i < 16; ++i) {
        unsigned v = 0;
        if (std::sscanf(hex + 2 * i, "%2x", &v) != 1) return false;
        b[i] = static_cast<unsigned char>(v);
    }
    const unsigned kTemporary = 0x01, kDadFailed = 0x08, kDeprecated = 0x20, kTentative = 0x40;
    if (flags & (kTemporary | kDadFailed | kDeprecated | kTentative)) return false;
    if (!listed_ipv6_bytes(b)) return false;
    char text[INET6_ADDRSTRLEN] = {};
    if (!inet_ntop(AF_INET6, b, text, sizeof(text))) return false;
    *address = text;
    *ifname = name;
    return true;
}

#ifdef _WIN32
// The unicast addresses of one family on the interfaces that are up, without the loopback and, for IPv6, the tunnels
// (Teredo, 6to4, ISATAP: IF_TYPE_TUNNEL), the addresses that are not in the preferred state (deprecated, tentative,
// duplicate: IpDadStatePreferred) and Windows's temporary addresses (RFC 4941), which it marks IpSuffixOriginRandom.
static std::vector<std::string> windows_addresses(ULONG family) {
    std::vector<std::string> out;
    const ULONG flags = GAA_FLAG_SKIP_ANYCAST | GAA_FLAG_SKIP_MULTICAST | GAA_FLAG_SKIP_DNS_SERVER;
    ULONG size = 16 * 1024;
    std::vector<unsigned char> buf;
    ULONG rc = ERROR_BUFFER_OVERFLOW;
    for (int tries = 0; tries < 3 && rc == ERROR_BUFFER_OVERFLOW; ++tries) {  // the list may grow between the calls
        buf.resize(size);
        rc = GetAdaptersAddresses(family, flags, nullptr, reinterpret_cast<IP_ADAPTER_ADDRESSES*>(buf.data()), &size);
    }
    if (rc != NO_ERROR) return out;
    for (auto* a = reinterpret_cast<IP_ADAPTER_ADDRESSES*>(buf.data()); a; a = a->Next) {
        if (a->OperStatus != IfOperStatusUp || a->IfType == IF_TYPE_SOFTWARE_LOOPBACK) continue;
        if (family == AF_INET6 && a->IfType == IF_TYPE_TUNNEL) continue;
        for (auto* u = a->FirstUnicastAddress; u; u = u->Next) {
            const sockaddr* sa = u->Address.lpSockaddr;
            if (!sa || sa->sa_family != family) continue;
            if (family == AF_INET) {
                add_ipv4(out, &reinterpret_cast<const sockaddr_in*>(sa)->sin_addr);
            } else {
                if (u->DadState != IpDadStatePreferred || u->SuffixOrigin == IpSuffixOriginRandom) continue;
                add_ipv6(out, &reinterpret_cast<const sockaddr_in6*>(sa)->sin6_addr);
            }
        }
    }
    return out;
}

std::vector<std::string> lan_ipv4_addresses() { return windows_addresses(AF_INET); }

std::vector<std::string> lan_ipv6_addresses() { return windows_addresses(AF_INET6); }
#else
std::vector<std::string> lan_ipv4_addresses() {
    std::vector<std::string> out;
    ifaddrs* list = nullptr;
    if (getifaddrs(&list) != 0) return out;
    for (ifaddrs* a = list; a; a = a->ifa_next) {
        if (!a->ifa_addr || a->ifa_addr->sa_family != AF_INET) continue;
        if (!(a->ifa_flags & IFF_UP) || (a->ifa_flags & IFF_LOOPBACK)) continue;
        add_ipv4(out, &reinterpret_cast<const sockaddr_in*>(a->ifa_addr)->sin_addr);
    }
    freeifaddrs(list);
    return out;
}

#if defined(__ANDROID__)
// Android's policy keeps /proc/net from an installed app (framework_plan.md, Section 159.37), so in the app the IPv6
// addresses come from the kernel's own list, a netlink dump of RTM_GETADDR, which carries the flags that
// /proc/net/if_inet6 shows: kept, as there, are the addresses of universe scope that are not temporary, tentative,
// deprecated or duplicate (IFA_F_TEMPORARY 0x01, IFA_F_DADFAILED 0x08, IFA_F_DEPRECATED 0x20, IFA_F_TENTATIVE 0x40;
// IFA_FLAGS holds the 32-bit flags where the kernel gives it, linux/if_addr.h). The socket is never bound: Android
// refuses bind on a NETLINK_ROUTE socket to apps that target API 30 or later, and bionic's getifaddrs, which asks the
// same, does not bind either. Unlike the /proc reading, the interfaces' up state is not checked: an interface that is
// down holds no address of universe scope that is not tentative.
static std::vector<std::string> netlink_ipv6_addresses() {
    std::vector<std::string> out;
    const int fd = socket(AF_NETLINK, SOCK_DGRAM | SOCK_CLOEXEC, NETLINK_ROUTE);
    if (fd < 0) return out;
    struct {
        nlmsghdr h;
        ifaddrmsg m;
    } request{};
    request.h.nlmsg_len = sizeof(request);
    request.h.nlmsg_type = RTM_GETADDR;
    request.h.nlmsg_flags = NLM_F_REQUEST | NLM_F_DUMP;
    request.h.nlmsg_seq = 1;
    request.m.ifa_family = AF_INET6;
    if (send(fd, &request, sizeof(request), 0) != static_cast<ssize_t>(sizeof(request))) {
        close(fd);
        return out;
    }
    alignas(nlmsghdr) char buf[8192];
    bool done = false;
    while (!done) {
        const ssize_t n = recv(fd, buf, sizeof(buf), 0);
        if (n <= 0) break;
        const size_t got = static_cast<size_t>(n);
        for (size_t off = 0; off + sizeof(nlmsghdr) <= got;) {
            const nlmsghdr* h = reinterpret_cast<const nlmsghdr*>(buf + off);
            if (h->nlmsg_len < sizeof(nlmsghdr) || h->nlmsg_len > got - off) break;
            off += NLMSG_ALIGN(h->nlmsg_len);
            if (h->nlmsg_type == NLMSG_DONE || h->nlmsg_type == NLMSG_ERROR) {
                done = true;
                break;
            }
            if (h->nlmsg_type != RTM_NEWADDR) continue;
            const ifaddrmsg* m = reinterpret_cast<const ifaddrmsg*>(NLMSG_DATA(h));
            if (m->ifa_family != AF_INET6 || m->ifa_scope != RT_SCOPE_UNIVERSE) continue;
            unsigned flags = m->ifa_flags;
            const unsigned char* address = nullptr;
            int attr_left = static_cast<int>(IFA_PAYLOAD(h));
            for (const rtattr* a = IFA_RTA(m); RTA_OK(a, attr_left); a = RTA_NEXT(a, attr_left)) {
                if (a->rta_type == IFA_ADDRESS && RTA_PAYLOAD(a) == 16)
                    address = static_cast<const unsigned char*>(RTA_DATA(a));
                else if (a->rta_type == IFA_FLAGS && RTA_PAYLOAD(a) == 4)
                    std::memcpy(&flags, RTA_DATA(a), 4);
            }
            if (address == nullptr || (flags & (0x01u | 0x08u | 0x20u | 0x40u)) != 0) continue;
            if (!listed_ipv6_bytes(address)) continue;
            char text[INET6_ADDRSTRLEN] = {};
            if (inet_ntop(AF_INET6, address, text, sizeof(text))) add_unique(out, text);
        }
    }
    close(fd);
    return out;
}
#endif

// getifaddrs gives no address flags, so the addresses come from /proc/net/if_inet6 (if_inet6_entry), kept on the
// interfaces getifaddrs lists as up and not the loopback. Empty when IPv6 is off (no such file). On Android, where an
// installed app may not read that file, from the kernel's list over netlink (above).
std::vector<std::string> lan_ipv6_addresses() {
    std::vector<std::string> out, up;
    ifaddrs* list = nullptr;
    if (getifaddrs(&list) == 0) {
        for (ifaddrs* a = list; a; a = a->ifa_next)
            if (a->ifa_name && (a->ifa_flags & IFF_UP) && !(a->ifa_flags & IFF_LOOPBACK)) add_unique(up, a->ifa_name);
        freeifaddrs(list);
    }
    FILE* f = std::fopen("/proc/net/if_inet6", "r");
#if defined(__ANDROID__)
    if (f == nullptr) return netlink_ipv6_addresses();
#endif
    if (f == nullptr) return out;
    char line[256];
    while (std::fgets(line, sizeof(line), f) != nullptr) {
        std::string address, ifname;
        if (!if_inet6_entry(line, &address, &ifname)) continue;
        bool is_up = false;
        for (const std::string& n : up) is_up = is_up || n == ifname;
        if (is_up) add_unique(out, address.c_str());
    }
    std::fclose(f);
    return out;
}
#endif

bool host_is_any(const std::string& host) { return listen_address::is_any(host); }

static std::string page_url(const std::string& host, int port) {
    return "http://" + listen_address::url_host(host) + ":" + std::to_string(port) + "/";
}

std::vector<std::string> page_address_lines(const std::string& host, bool ipv6, int port,
                                            const std::vector<std::string>& lan) {
    std::vector<std::string> lines;
    if (!host_is_any(host)) {
        const std::string h = listen_address::bare(host);
        const bool here = listen_address::is_loopback_ipv4(host) || h == "::1";
        std::string open = "open " + page_url(host, port);
        if (ipv6 && h == "127.0.0.1") open += " or " + page_url("::1", port);
        lines.push_back(open + (here ? " (this computer only)" : ""));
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
