// Checks of where the gateway listens and where it says the page is opened (listen_address.h, net_addresses.h;
// interfaces.md Section 8.9): CivetWeb's listening addresses for each --host and --ipv6, with IPv6 only when asked; the
// page's address on this computer; which IPv6 addresses are listed, from text and from lines of Linux's
// /proc/net/if_inet6; the lines for a gateway on every interface, on the machine itself and on one address, from given
// network addresses; and this computer's own lists, which have no loopback, no link-local and no repeated address. Each
// check prints ok or FAIL, its name, value, reference, error and tolerance.
#include <cstdio>
#include <string>
#include <vector>

#include "listen_address.h"
#include "net_addresses.h"

static int g_failed = 0, g_count = 0;

static void check_text(const std::string& name, const std::string& value, const std::string& reference) {
    const bool ok = value == reference;
    ++g_count;
    if (!ok) ++g_failed;
    std::printf("  %s %s: value \"%s\", reference \"%s\", error %d, tolerance 0\n", ok ? "ok  " : "FAIL", name.c_str(),
                value.c_str(), reference.c_str(), ok ? 0 : 1);
}

static void check_count(const std::string& name, long value, long reference) {
    const bool ok = value == reference;
    ++g_count;
    if (!ok) ++g_failed;
    std::printf("  %s %s: value %ld, reference %ld, error %ld, tolerance 0\n", ok ? "ok  " : "FAIL", name.c_str(), value,
                reference, value - reference);
}

static std::string joined(const std::vector<std::string>& lines) {
    std::string s;
    for (const std::string& l : lines) s += (s.empty() ? "" : " | ") + l;
    return s;
}

static std::string spec_text(const std::string& host, bool ipv6, int port) {
    std::string out, why;
    return listen_address::spec(host, ipv6, port, &out, &why) ? out : "refused: " + why;
}

int main() {
    std::printf("CivetWeb's listening addresses (IPv6 only when asked)\n");
    check_text("default, every interface", spec_text("0.0.0.0", false, 8765), "0.0.0.0:8765");
    check_text("no host", spec_text("", false, 8765), "0.0.0.0:8765");
    check_text("--local-only", spec_text("127.0.0.1", false, 8765), "127.0.0.1:8765");
    check_text("localhost", spec_text("localhost", false, 8765), "localhost:8765");
    check_text("one IPv4 address", spec_text("192.168.1.20", false, 8765), "192.168.1.20:8765");
    check_text("--ipv6, every interface on both", spec_text("0.0.0.0", true, 8765), "+8765");
    check_text("--host ::, every interface on both", spec_text("::", false, 8765), "+8765");
    check_text("--host [::]", spec_text("[::]", false, 8790), "+8790");
    check_text("--local-only --ipv6, a socket for each", spec_text("127.0.0.1", true, 8765),
               "127.0.0.1:8765,[::1]:8765");
    check_text("localhost --ipv6", spec_text("localhost", true, 8765), "127.0.0.1:8765,[::1]:8765");
    check_text("--host ::1", spec_text("::1", false, 8765), "[::1]:8765");
    check_text("--host [::1]", spec_text("[::1]", false, 8765), "[::1]:8765");
    check_text("--host 2001:db8::5 --ipv6", spec_text("2001:db8::5", true, 8765), "[2001:db8::5]:8765");
    check_text("--ipv6 with one IPv4 address is refused", spec_text("192.168.1.20", true, 8765),
               "refused: --ipv6 adds IPv6 to every interface (the default) or to --local-only; for the address of one "
               "interface, give its IPv6 address with --host");
    check_text("a host with a comma is refused", spec_text("0.0.0.0,[::]", false, 8765),
               "refused: --host 0.0.0.0,[::]: one address, without commas or spaces");
    check_count("0.0.0.0 takes IPv6 (0 = no)", listen_address::takes_ipv6("0.0.0.0", false), 0);
    check_count("127.0.0.1 takes IPv6 (0 = no)", listen_address::takes_ipv6("127.0.0.1", false), 0);
    check_count("0.0.0.0 with --ipv6 takes IPv6 (1 = yes)", listen_address::takes_ipv6("0.0.0.0", true), 1);
    check_count(":: takes IPv6 (1 = yes)", listen_address::takes_ipv6("::", false), 1);

    std::printf("the page's address on this computer\n");
    check_text("every interface", listen_address::url_host("0.0.0.0"), "127.0.0.1");
    check_text(":: (both families)", listen_address::url_host("::"), "127.0.0.1");
    check_text("--local-only", listen_address::url_host("127.0.0.1"), "127.0.0.1");
    check_text("::1", listen_address::url_host("::1"), "[::1]");
    check_text("[::1]", listen_address::url_host("[::1]"), "[::1]");
    check_text("an IPv6 address", listen_address::url_host("2001:db8::5"), "[2001:db8::5]");
    check_text("a name", listen_address::url_host("lab-pc"), "lab-pc");

    std::printf("the IPv6 addresses listed\n");
    check_count("2001:db8::5, global (1 = yes)", ipv6_listed("2001:db8::5"), 1);
    check_count("fd12:3456::1, unique-local (1 = yes)", ipv6_listed("fd12:3456::1"), 1);
    check_count("[2001:db8::5] in brackets (1 = yes)", ipv6_listed("[2001:db8::5]"), 1);
    check_count("::1, loopback (0 = no)", ipv6_listed("::1"), 0);
    check_count("fe80::1, link-local (0 = no)", ipv6_listed("fe80::1"), 0);
    check_count("ff02::1, multicast (0 = no)", ipv6_listed("ff02::1"), 0);
    check_count("::ffff:192.168.1.20, IPv4-mapped (0 = no)", ipv6_listed("::ffff:192.168.1.20"), 0);
    check_count("192.168.1.20, not IPv6 (0 = no)", ipv6_listed("192.168.1.20"), 0);
    std::string address, ifname;
    const bool stable = if_inet6_entry("20010db8000000000000000000000005 02 40 00 80     eth0", &address, &ifname);
    check_text("/proc/net/if_inet6, a permanent global address", stable ? address + " on " + ifname : "not listed",
               "2001:db8::5 on eth0");
    check_count("/proc/net/if_inet6, a temporary address, flag 0x01 (0 = not listed)",
                if_inet6_entry("20010db80000000012345678abcdef01 02 40 00 01   wlp2s0", &address, &ifname), 0);
    check_count("/proc/net/if_inet6, a deprecated address, flag 0x20 (0 = not listed)",
                if_inet6_entry("20010db8000000000000000000000006 02 40 00 20     eth0", &address, &ifname), 0);
    check_count("/proc/net/if_inet6, a tentative address, flag 0x40 (0 = not listed)",
                if_inet6_entry("20010db8000000000000000000000007 02 40 00 40     eth0", &address, &ifname), 0);
    check_count("/proc/net/if_inet6, a link-local address (0 = not listed)",
                if_inet6_entry("fe800000000000000211223344556677 02 40 20 80     eth0", &address, &ifname), 0);
    check_count("/proc/net/if_inet6, the loopback (0 = not listed)",
                if_inet6_entry("00000000000000000000000000000001 01 80 10 80       lo", &address, &ifname), 0);
    const bool ula = if_inet6_entry("fd123456789a00010000000000000002 03 40 00 00   enp1s0", &address, &ifname);
    check_text("/proc/net/if_inet6, a unique-local address from SLAAC", ula ? address + " on " + ifname : "not listed",
               "fd12:3456:789a:1::2 on enp1s0");

    std::printf("the listening address\n");
    check_count("0.0.0.0 takes every interface (1 = yes)", host_is_any("0.0.0.0"), 1);
    check_count(":: takes every interface (1 = yes)", host_is_any("::"), 1);
    check_count("127.0.0.1 does not (0 = no)", host_is_any("127.0.0.1"), 0);
    check_count("192.168.1.20 does not (0 = no)", host_is_any("192.168.1.20"), 0);

    std::printf("the lines printed at start\n");
    const std::string warn = "every device on these networks can open the page and control the instrument without a "
                             "password; --local-only keeps it to this computer";
    const std::vector<std::string> two = {"192.168.1.20", "10.0.0.5"};
    const std::vector<std::string> any = page_address_lines("0.0.0.0", false, 8765, two);
    check_count("every interface: lines", static_cast<long>(any.size()), 3);
    check_text("every interface: this computer", any.size() > 0 ? any[0] : "",
               "open http://127.0.0.1:8765/ on this computer");
    check_text("every interface: the network addresses", any.size() > 1 ? any[1] : "",
               "on the network: http://192.168.1.20:8765/  http://10.0.0.5:8765/");
    check_text("every interface: the warning", any.size() > 2 ? any[2] : "", warn);
    const std::vector<std::string> none = page_address_lines("0.0.0.0", false, 8790, {});
    check_text("every interface, no address found", joined(none),
               "open http://127.0.0.1:8790/ on this computer | on the network: no address of this computer found; the "
               "page answers on every network interface | " + warn);
    check_text("--local-only", joined(page_address_lines("127.0.0.1", false, 8765, two)),
               "open http://127.0.0.1:8765/ (this computer only)");
    check_text("one address", joined(page_address_lines("192.168.1.20", false, 8765, two)),
               "open http://192.168.1.20:8765/");
    const std::vector<std::string> mixed = {"192.168.1.20", "2001:db8::5", "fd12:3456::1"};
    check_text("--ipv6, every interface: the network addresses, IPv6 in brackets",
               page_address_lines("0.0.0.0", true, 8765, mixed).size() > 1
                   ? page_address_lines("0.0.0.0", true, 8765, mixed)[1]
                   : "",
               "on the network: http://192.168.1.20:8765/  http://[2001:db8::5]:8765/  http://[fd12:3456::1]:8765/");
    check_text("--local-only --ipv6", joined(page_address_lines("127.0.0.1", true, 8765, two)),
               "open http://127.0.0.1:8765/ or http://[::1]:8765/ (this computer only)");
    check_text("--host ::1", joined(page_address_lines("::1", false, 8765, two)),
               "open http://[::1]:8765/ (this computer only)");
    check_text("--host 2001:db8::5", joined(page_address_lines("2001:db8::5", false, 8765, two)),
               "open http://[2001:db8::5]:8765/");

    std::printf("this computer's network addresses\n");
    const std::vector<std::string> lan = lan_ipv4_addresses();
    long loopback = 0, link_local = 0, repeated = 0;
    for (size_t i = 0; i < lan.size(); ++i) {
        if (lan[i].rfind("127.", 0) == 0) ++loopback;
        if (lan[i].rfind("169.254.", 0) == 0) ++link_local;
        for (size_t j = 0; j < i; ++j) repeated += lan[i] == lan[j];
        std::printf("  (address %s)\n", lan[i].c_str());
    }
    check_count("loopback addresses listed", loopback, 0);
    check_count("link-local addresses listed", link_local, 0);
    check_count("addresses listed twice", repeated, 0);
    const std::vector<std::string> lan6 = lan_ipv6_addresses();
    long not_listed = 0, repeated6 = 0;
    for (size_t i = 0; i < lan6.size(); ++i) {
        not_listed += !ipv6_listed(lan6[i]);  // a loopback, link-local or other address the list leaves out
        for (size_t j = 0; j < i; ++j) repeated6 += lan6[i] == lan6[j];
    }
    std::printf("  (%zu IPv6 addresses)\n", lan6.size());  // not printed: they may name this computer's network
    check_count("IPv6 addresses neither global nor unique-local", not_listed, 0);
    check_count("IPv6 addresses listed twice", repeated6, 0);

    std::printf("%d of %d checks failed\n", g_failed, g_count);
    return g_failed ? 1 : 0;
}
