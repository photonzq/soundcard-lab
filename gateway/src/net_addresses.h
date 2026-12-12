// Where the page can be opened: this computer's network addresses and the lines the gateway prints at start
// (notes/framework/interfaces.md, Section 8.9).
#pragma once
#include <string>
#include <vector>

// This computer's IPv4 addresses on its networks, in the order the system lists them: interfaces that are up, without
// the loopback (127.0.0.0/8) and the link-local addresses (169.254.0.0/16) a computer gives itself when no network
// assigns one. Empty when there is none or the system's list cannot be read.
std::vector<std::string> lan_ipv4_addresses();

// True for a listening address that takes every network interface: 0.0.0.0, :: or [::].
bool host_is_any(const std::string& host);

// The lines the gateway prints once it listens: the page's address on this computer and, when it listens on every
// interface, on each of lan (this computer's network addresses), with the warning that the page asks no password.
std::vector<std::string> page_address_lines(const std::string& host, int port, const std::vector<std::string>& lan);
