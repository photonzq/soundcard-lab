// The addresses the gateway listens on and the address its page is opened at on this computer, from --host and --ipv6
// (notes/framework/interfaces.md, Section 8.9). IPv6 is opt-in: without --ipv6 and without an IPv6 address in --host
// the gateway listens on IPv4 alone, as it always did. Header-only, so that the launcher (launcher/launcher.cpp) reads
// the two options the way the gateway does.
#pragma once
#include <string>

namespace listen_address {

// The host without the brackets of an IPv6 address: [::1] gives ::1.
inline std::string bare(const std::string& host) {
    if (host.size() >= 2 && host.front() == '[' && host.back() == ']') return host.substr(1, host.size() - 2);
    return host;
}

// An IPv6 address has a colon in it; an IPv4 address and a host name have none.
inline bool is_ipv6(const std::string& host) { return bare(host).find(':') != std::string::npos; }

// Every network interface: 0.0.0.0, :: or [::]; an empty host counts as the default, 0.0.0.0.
inline bool is_any(const std::string& host) {
    const std::string h = bare(host);
    return h.empty() || h == "0.0.0.0" || h == "::";
}

// This computer only, over IPv4: 127.0.0.1, or localhost, which CivetWeb resolves to IPv4 alone (civetweb.c,
// parse_port_string, tries AF_INET first).
inline bool is_loopback_ipv4(const std::string& host) { return host == "127.0.0.1" || host == "localhost"; }

// True when the gateway takes IPv6 connections: an IPv6 address in --host, or --ipv6 with every interface or with this
// computer only.
inline bool takes_ipv6(const std::string& host, bool ipv6) {
    return is_ipv6(host) || (ipv6 && (is_any(host) || is_loopback_ipv4(host)));
}

// CivetWeb's listening_ports for host, port and --ipv6 (the forms civetweb.c's parse_port_string reads):
//   0.0.0.0, or no host                 0.0.0.0:PORT               every interface, IPv4
//   0.0.0.0 with --ipv6, or ::          +PORT                      every interface, one socket for IPv6 and IPv4
//                                                                  (IPV6_V6ONLY off)
//   127.0.0.1 or localhost              HOST:PORT                  this computer, IPv4
//     with --ipv6                       127.0.0.1:PORT,[::1]:PORT  this computer, one socket for each family
//   an IPv6 address (brackets or not)   [ADDRESS]:PORT             that address, IPv6 alone (IPV6_V6ONLY on)
//   another IPv4 address or a name      HOST:PORT                  that address, IPv4
// False, with why, for a host with a comma or a space (CivetWeb would read a list of addresses), and for --ipv6 with
// the address of one interface, which has no IPv6 counterpart to add.
inline bool spec(const std::string& host, bool ipv6, int port, std::string* out, std::string* why) {
    const std::string p = std::to_string(port);
    if (host.find_first_of(", \t") != std::string::npos) {
        *why = "--host " + host + ": one address, without commas or spaces";
        return false;
    }
    if (is_any(host)) {
        *out = ipv6 || bare(host) == "::" ? "+" + p : "0.0.0.0:" + p;
    } else if (is_loopback_ipv4(host)) {
        *out = ipv6 ? "127.0.0.1:" + p + ",[::1]:" + p : host + ":" + p;
    } else if (is_ipv6(host)) {
        *out = "[" + bare(host) + "]:" + p;
    } else if (ipv6) {
        *why = "--ipv6 adds IPv6 to every interface (the default) or to --local-only; for the address of one interface, "
               "give its IPv6 address with --host";
        return false;
    } else {
        *out = host + ":" + p;
    }
    return true;
}

// The host in the page's address on this computer: 127.0.0.1 for every interface (the socket for both families takes
// IPv4 too), an IPv6 address in brackets, any other host as it is.
inline std::string url_host(const std::string& host) {
    if (is_any(host)) return "127.0.0.1";
    if (is_ipv6(host)) return "[" + bare(host) + "]";
    return host;
}

}  // namespace listen_address
