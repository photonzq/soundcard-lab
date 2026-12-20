// Checks of the announcement's rules (announce.h; framework_plan.md, Section 112; interfaces.md, Section 8.9): the
// instance name by default and its cut to 63 bytes of UTF-8 (RFC 6763, Section 4.1.1), the names --mdns-name refuses,
// when the gateway announces itself (not with --no-mdns, not on this computer only, on one address when --host names
// one), the TXT entries of _http._tcp (LXI Device Specification 1.6.2, Section 10.4.3, p. 69), the instance's label in
// a full name, the console lines, and this computer's host name. The registration itself is checked live
// (frontend/checks/mdns_live_check.py). Each check prints ok or FAIL, its name, value, reference, error and tolerance.
#include <cstdio>
#include <string>

#include "announce.h"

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

static std::string plan_text(const std::string& host, bool no_mdns) {
    const AnnouncePlan p = announce_plan(host, no_mdns);
    return p.announce ? "announce on " + (p.address.empty() ? std::string("every interface") : p.address)
                      : "not: " + p.why_not;
}

int main() {
    std::printf("The instance name by default and its length\n");
    check_text("a short host", announce_default_name("LAB-PC"), "soundcardlab on LAB-PC");
    check_text("no host", announce_default_name(""), "soundcardlab");
    // 16 bytes of "soundcardlab on " and a host of 60 letters: cut to 63 bytes
    const std::string long_host(60, 'h');
    check_count("a long host cut to 63 bytes", static_cast<long>(announce_default_name(long_host).size()), 63);
    // a cut never splits a character: "é" is 2 bytes (C3 A9), so 62 bytes of 'a' and one "é" give 62 at 63
    check_text("a cut before a 2-byte character", announce_cut_utf8(std::string(62, 'a') + "\xC3\xA9", 63),
               std::string(62, 'a'));
    check_text("a text within the limit is kept", announce_cut_utf8("abc\xC3\xA9", 63), "abc\xC3\xA9");
    check_text("a cut inside a 4-byte character", announce_cut_utf8("ab\xF0\x9F\x8E\xB5", 4), "ab");

    std::printf("Names --mdns-name refuses (an empty text: taken)\n");
    check_text("a plain name", announce_name_problem("Bench 3 analyser"), "");
    check_text("UTF-8 letters", announce_name_problem("Messplatz \xC3\xBC \xC3\xA9"), "");
    check_text("63 bytes", announce_name_problem(std::string(63, 'x')), "");
    check_text("64 bytes", announce_name_problem(std::string(64, 'x')),
               "the name is 64 bytes long; an instance name has at most 63 bytes of UTF-8");
    check_text("empty", announce_name_problem(""), "the name is empty");
    check_text("a dot", announce_name_problem("lab.pc"), "the name holds a dot or a backslash; leave them out");
    check_text("a backslash", announce_name_problem("lab\\pc"), "the name holds a dot or a backslash; leave them out");
    check_text("a tab", announce_name_problem("lab\tpc"), "the name holds a control character");
    check_text("DEL", announce_name_problem("lab\x7Fpc"), "the name holds a control character");
    check_text("a stray continuation byte", announce_name_problem("lab\x80pc"), "the name is not UTF-8 text");
    check_text("an overlong form", announce_name_problem("\xC0\xAF"), "the name is not UTF-8 text");
    check_text("a surrogate", announce_name_problem("\xED\xA0\x80"), "the name is not UTF-8 text");
    check_text("a cut-off character", announce_name_problem("ab\xE2\x82"), "the name is not UTF-8 text");

    std::printf("When the gateway announces itself\n");
    check_text("every interface, the default", plan_text("0.0.0.0", false), "announce on every interface");
    check_text("no host", plan_text("", false), "announce on every interface");
    check_text("--host ::", plan_text("::", false), "announce on every interface");
    check_text("--host [::]", plan_text("[::]", false), "announce on every interface");
    check_text("one IPv4 address", plan_text("192.168.1.20", false), "announce on 192.168.1.20");
    check_text("one IPv6 address in brackets", plan_text("[2001:db8::5]", false), "announce on 2001:db8::5");
    check_text("--local-only", plan_text("127.0.0.1", false),
               "not: the gateway listens on this computer only (--local-only)");
    check_text("localhost", plan_text("localhost", false),
               "not: the gateway listens on this computer only (--local-only)");
    check_text("::1", plan_text("::1", false), "not: the gateway listens on this computer only (--local-only)");
    check_text("another loopback address", plan_text("127.0.0.2", false),
               "not: the gateway listens on this computer only (--local-only)");
    check_text("--no-mdns", plan_text("0.0.0.0", true), "not: --no-mdns switches it off");
    check_text("--no-mdns with --local-only", plan_text("127.0.0.1", true), "not: --no-mdns switches it off");

    std::printf("The TXT entries and the instance's label\n");
    std::string txt;
    for (const auto& kv : announce_txt()) txt += (txt.empty() ? "" : " ") + kv.first + "=" + kv.second;
    check_text("TXT of _http._tcp", txt, "txtvers=1 path=/");
    check_text("a label from its full name", announce_instance_label("soundcardlab on LAB-PC._http._tcp.local"),
               "soundcardlab on LAB-PC");
    check_text("with the root's dot", announce_instance_label("Bench (2)._http._tcp.local."), "Bench (2)");
    check_text("the suffix in capitals", announce_instance_label("Bench._HTTP._TCP.LOCAL"), "Bench");
    check_text("no suffix", announce_instance_label("Bench"), "Bench");

    std::printf("The console lines\n");
    check_text("start", announce_line_start("soundcardlab on LAB-PC", "Avahi", "LAB-PC", 8765),
               "mDNS: announcing \"soundcardlab on LAB-PC\" (_http._tcp, port 8765) through Avahi, so that "
               "http://LAB-PC.local:8765/ opens the page");
    check_text("start without a host name", announce_line_start("soundcardlab", "Windows's DNS Client", "", 8790),
               "mDNS: announcing \"soundcardlab\" (_http._tcp, port 8790) through Windows's DNS Client");
    check_text("done", announce_line_done("soundcardlab on LAB-PC"),
               "mDNS: \"soundcardlab on LAB-PC\" is announced on the network");
    check_text("renamed", announce_line_renamed("soundcardlab on LAB-PC", "soundcardlab on LAB-PC #2"),
               "mDNS: \"soundcardlab on LAB-PC\" is taken on the network; announced as \"soundcardlab on LAB-PC #2\"");
    check_text("failed", announce_line_failed("--no-mdns switches it off"), "mDNS: not announced: --no-mdns switches it off");

    std::printf("This computer\n");
    const std::string host = announce_host_label();
    std::printf("  (this computer's host name has %zu characters)\n", host.size());
    check_count("this computer has a host name", host.empty() ? 0 : 1, 1);
    check_count("the host name is one label (no dot)", static_cast<long>(host.find('.') == std::string::npos), 1);

    std::printf("\n%d of %d checks passed\n", g_count - g_failed, g_count);
    return g_failed == 0 ? 0 : 1;
}
