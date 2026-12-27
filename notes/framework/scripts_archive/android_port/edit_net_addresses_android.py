"""One-off edit, kept in the archive: the Android fallback for the gateway's IPv6 addresses in net_addresses.cpp."""
import sys
from pathlib import Path
p = Path(sys.argv[1]) / "gateway" / "src" / "net_addresses.cpp"
t = p.read_bytes().decode("utf-8")
nl = "\r\n" if "\r\n" in t else "\n"
s = t.replace("\r\n", "\n")
edits = [
("""#include <netinet/in.h>
#endif
""", """#include <netinet/in.h>
#endif
#if defined(__ANDROID__)
#include <linux/netlink.h>
#include <linux/rtnetlink.h>
#include <sys/socket.h>
#include <unistd.h>
#endif
"""),
("""// getifaddrs gives no address flags, so the addresses come from /proc/net/if_inet6 (if_inet6_entry), kept on the
// interfaces getifaddrs lists as up and not the loopback. Empty when IPv6 is off (no such file).
std::vector<std::string> lan_ipv6_addresses() {""",
"""#if defined(__ANDROID__)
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
        int left = static_cast<int>(n);
        for (const nlmsghdr* h = reinterpret_cast<const nlmsghdr*>(buf); NLMSG_OK(h, left); h = NLMSG_NEXT(h, left)) {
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
std::vector<std::string> lan_ipv6_addresses() {"""),
("""    FILE* f = std::fopen("/proc/net/if_inet6", "r");
    if (f == nullptr) return out;""",
"""    FILE* f = std::fopen("/proc/net/if_inet6", "r");
#if defined(__ANDROID__)
    if (f == nullptr) return netlink_ipv6_addresses();
#endif
    if (f == nullptr) return out;"""),
("""// This computer's network addresses (GetAdaptersAddresses on Windows; getifaddrs, and /proc/net/if_inet6 for IPv6, on
// Linux) and""", """// This computer's network addresses (GetAdaptersAddresses on Windows; getifaddrs, and /proc/net/if_inet6 for IPv6, on
// Linux, or a netlink dump where Android keeps that file from an app) and"""),
]
for old, new in edits:
    if s.count(old) != 1:
        sys.exit("anchor not found once: " + old[:60])
for old, new in edits:
    s = s.replace(old, new)
p.write_bytes(s.replace("\n", nl).encode("utf-8"))
print("net_addresses.cpp edited")
