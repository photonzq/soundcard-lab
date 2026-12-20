// The announcement's rules and console lines, the same on every system (announce.h); the registrations themselves are
// in announce_win.cpp and announce_linux.cpp.
#include "announce.h"

#include <cstdio>

#include "listen_address.h"

std::string announce_cut_utf8(const std::string& s, size_t max) {
    if (s.size() <= max) return s;
    size_t n = max;
    // a byte 10xxxxxx continues a character: step back to the byte that starts it
    while (n > 0 && (static_cast<unsigned char>(s[n]) & 0xC0) == 0x80) --n;
    return s.substr(0, n);
}

std::string announce_default_name(const std::string& host_label) {
    if (host_label.empty()) return "soundcardlab";
    return announce_cut_utf8("soundcardlab on " + host_label, kAnnounceNameMax);
}

// True when the text is well-formed UTF-8 (RFC 3629, Section 4): no stray continuation byte, no overlong form, no
// surrogate, nothing beyond U+10FFFF.
static bool utf8_valid(const std::string& s) {
    size_t i = 0;
    while (i < s.size()) {
        const unsigned char c = static_cast<unsigned char>(s[i]);
        size_t len;
        unsigned long cp;
        if (c < 0x80) { ++i; continue; }
        if (c >= 0xC2 && c <= 0xDF) { len = 2; cp = c & 0x1F; }
        else if (c >= 0xE0 && c <= 0xEF) { len = 3; cp = c & 0x0F; }
        else if (c >= 0xF0 && c <= 0xF4) { len = 4; cp = c & 0x07; }
        else return false;
        if (i + len > s.size()) return false;
        for (size_t k = 1; k < len; ++k) {
            const unsigned char d = static_cast<unsigned char>(s[i + k]);
            if ((d & 0xC0) != 0x80) return false;
            cp = (cp << 6) | (d & 0x3F);
        }
        if ((len == 3 && cp < 0x800) || (len == 4 && (cp < 0x10000 || cp > 0x10FFFF)) || (cp >= 0xD800 && cp <= 0xDFFF))
            return false;
        i += len;
    }
    return true;
}

std::string announce_name_problem(const std::string& name) {
    if (name.empty()) return "the name is empty";
    if (name.size() > kAnnounceNameMax) {
        char b[160];
        std::snprintf(b, sizeof b, "the name is %zu bytes long; an instance name has at most %zu bytes of UTF-8",
                      name.size(), kAnnounceNameMax);
        return b;
    }
    if (!utf8_valid(name)) return "the name is not UTF-8 text";
    for (const char ch : name) {
        const unsigned char c = static_cast<unsigned char>(ch);
        if (c < 0x20 || c == 0x7F) return "the name holds a control character";
        if (c == '.' || c == '\\') return "the name holds a dot or a backslash; leave them out";
    }
    return "";
}

AnnouncePlan announce_plan(const std::string& host, bool no_mdns) {
    AnnouncePlan p;
    if (no_mdns) {
        p.why_not = "--no-mdns switches it off";
        return p;
    }
    const std::string b = listen_address::bare(host);
    if (listen_address::is_loopback_ipv4(host) || b == "::1" || b.compare(0, 4, "127.") == 0) {
        p.why_not = "the gateway listens on this computer only (--local-only)";
        return p;
    }
    p.announce = true;
    if (!listen_address::is_any(host)) p.address = b;
    return p;
}

std::vector<std::pair<std::string, std::string>> announce_txt() { return {{"txtvers", "1"}, {"path", "/"}}; }

std::string announce_instance_label(const std::string& full) {
    const std::string suffix = std::string(".") + kAnnounceServiceType + ".local";
    for (const std::string& end : {suffix, suffix + "."}) {
        if (full.size() <= end.size()) continue;
        bool same = true;
        for (size_t k = 0; k < end.size() && same; ++k) {
            char a = full[full.size() - end.size() + k], e = end[k];
            if (a >= 'A' && a <= 'Z') a = static_cast<char>(a - 'A' + 'a');
            same = a == e;
        }
        if (same) return full.substr(0, full.size() - end.size());
    }
    return full;
}

std::string announce_line_start(const std::string& name, const std::string& responder, const std::string& host_label,
                                int port) {
    std::string line = "mDNS: announcing \"" + name + "\" (" + kAnnounceServiceType + ", port " + std::to_string(port) +
                       ") through " + responder;
    if (!host_label.empty())
        line += ", so that http://" + host_label + ".local:" + std::to_string(port) + "/ opens the page";
    return line;
}

std::string announce_line_done(const std::string& name) { return "mDNS: \"" + name + "\" is announced on the network"; }

std::string announce_line_renamed(const std::string& wanted, const std::string& got) {
    return "mDNS: \"" + wanted + "\" is taken on the network; announced as \"" + got + "\"";
}

std::string announce_line_failed(const std::string& reason) { return "mDNS: not announced: " + reason; }
