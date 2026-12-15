// Where the page can be opened: this computer's network addresses and the lines the gateway prints at start
// (notes/framework/interfaces.md, Section 8.9).
#pragma once
#include <string>
#include <vector>

// This computer's IPv4 addresses on its networks, in the order the system lists them: interfaces that are up, without
// the loopback (127.0.0.0/8) and the link-local addresses (169.254.0.0/16) a computer gives itself when no network
// assigns one. Empty when there is none or the system's list cannot be read.
std::vector<std::string> lan_ipv4_addresses();

// This computer's global and unique-local IPv6 addresses (ipv6_listed) on the interfaces that are up, in the order the
// system lists them, without the temporary addresses (RFC 4941) and those that are deprecated or not yet usable; on
// Windows also without tunnels. For a gateway that takes IPv6 (--ipv6 or --host ::). Empty when IPv6 is off.
std::vector<std::string> lan_ipv6_addresses();

// True for an IPv6 address the start lines list: global unicast (2000::/3) or unique-local (fc00::/7); false for the
// loopback, link-local, multicast and IPv4-mapped addresses and for text that is no IPv6 address. Brackets allowed.
bool ipv6_listed(const std::string& address);

// One line of Linux's /proc/net/if_inet6: true, with the address as text and the interface's name, when the address is
// one to list (ipv6_listed) and its flags mark it neither temporary, deprecated, tentative nor failed. Pure text, so
// that the checks run it on every system.
bool if_inet6_entry(const std::string& line, std::string* address, std::string* ifname);

// True for a listening address that takes every network interface: 0.0.0.0, :: or [::] (listen_address.h).
bool host_is_any(const std::string& host);

// The lines the gateway prints once it listens: the page's address on this computer and, when it listens on every
// interface, on each of lan (this computer's network addresses, IPv6 ones put in brackets), with the warning that the
// page asks no password. ipv6 (--ipv6) adds http://[::1]:PORT/ to a gateway on 127.0.0.1.
std::vector<std::string> page_address_lines(const std::string& host, bool ipv6, int port,
                                            const std::vector<std::string>& lan);
