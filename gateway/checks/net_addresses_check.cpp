// Checks of where the gateway says the page is opened (net_addresses.h, interfaces.md Section 8.9): the lines for a
// gateway on every interface, on the machine itself and on one address, from given network addresses; and this
// computer's own list, which has no loopback, no link-local and no repeated address. Each check prints ok or FAIL, its
// name, value, reference, error and tolerance.
#include <cstdio>
#include <string>
#include <vector>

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

int main() {
    std::printf("the listening address\n");
    check_count("0.0.0.0 takes every interface (1 = yes)", host_is_any("0.0.0.0"), 1);
    check_count(":: takes every interface (1 = yes)", host_is_any("::"), 1);
    check_count("127.0.0.1 does not (0 = no)", host_is_any("127.0.0.1"), 0);
    check_count("192.168.1.20 does not (0 = no)", host_is_any("192.168.1.20"), 0);

    std::printf("the lines printed at start\n");
    const std::string warn = "every device on these networks can open the page and control the instrument without a "
                             "password; --local-only keeps it to this computer";
    const std::vector<std::string> two = {"192.168.1.20", "10.0.0.5"};
    const std::vector<std::string> any = page_address_lines("0.0.0.0", 8765, two);
    check_count("every interface: lines", static_cast<long>(any.size()), 3);
    check_text("every interface: this computer", any.size() > 0 ? any[0] : "",
               "open http://127.0.0.1:8765/ on this computer");
    check_text("every interface: the network addresses", any.size() > 1 ? any[1] : "",
               "on the network: http://192.168.1.20:8765/  http://10.0.0.5:8765/");
    check_text("every interface: the warning", any.size() > 2 ? any[2] : "", warn);
    const std::vector<std::string> none = page_address_lines("0.0.0.0", 8790, {});
    check_text("every interface, no address found", joined(none),
               "open http://127.0.0.1:8790/ on this computer | on the network: no address of this computer found; the "
               "page answers on every network interface | " + warn);
    check_text("--local-only", joined(page_address_lines("127.0.0.1", 8765, two)),
               "open http://127.0.0.1:8765/ (this computer only)");
    check_text("one address", joined(page_address_lines("192.168.1.20", 8765, two)), "open http://192.168.1.20:8765/");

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

    std::printf("%d of %d checks failed\n", g_failed, g_count);
    return g_failed ? 1 : 0;
}
