// Whether a process holds a listening TCP socket on a port, IPv4 or IPv6, read from the system's table of listening
// sockets and their owners. The launcher names the page and opens the browser only once its own gateway holds the
// port: another program on a taken port completes a plain connection to it too (framework_plan.md, Section 38.10).
//   Windows: GetExtendedTcpTable with TCP_TABLE_OWNER_PID_LISTENER, which gives each listener's owning process.
//   Linux: /proc/net/tcp and /proc/net/tcp6 give each socket's local port, state and inode; a listener (state 0A,
//   TCP_LISTEN = 10 in the kernel's include/net/tcp_states.h) on the port belongs to the process when one of its open
//   files, /proc/PID/fd/N, links to "socket:[inode]". A process of the same user can read its child's /proc/PID/fd.
// Header-only, so that a check can compile it alone.
#pragma once

#include <cstdint>
#include <vector>

#ifdef _WIN32
#include <winsock2.h>
#include <ws2tcpip.h>
#include <iphlpapi.h>

inline bool port_listener_owned_by(uint32_t pid, int port) {
    const ULONG families[] = {AF_INET, AF_INET6};
    for (ULONG family : families) {
        std::vector<unsigned char> buf(16 * 1024);
        DWORD size = static_cast<DWORD>(buf.size());
        DWORD rc = ERROR_INSUFFICIENT_BUFFER;
        for (int tries = 0; tries < 3 && rc == ERROR_INSUFFICIENT_BUFFER; ++tries) {  // the table may grow meanwhile
            if (size > buf.size()) buf.resize(size);
            size = static_cast<DWORD>(buf.size());
            rc = GetExtendedTcpTable(buf.data(), &size, FALSE, family, TCP_TABLE_OWNER_PID_LISTENER, 0);
        }
        if (rc != NO_ERROR) continue;
        // the port in network byte order in the low 16 bits of dwLocalPort (MIB_TCPROW_OWNER_PID)
        const auto listens = [&](DWORD owner, DWORD local_port) {
            return owner == pid && ntohs(static_cast<u_short>(local_port)) == port;
        };
        if (family == AF_INET) {
            const auto* t = reinterpret_cast<const MIB_TCPTABLE_OWNER_PID*>(buf.data());
            for (DWORD i = 0; i < t->dwNumEntries; ++i)
                if (listens(t->table[i].dwOwningPid, t->table[i].dwLocalPort)) return true;
        } else {
            const auto* t = reinterpret_cast<const MIB_TCP6TABLE_OWNER_PID*>(buf.data());
            for (DWORD i = 0; i < t->dwNumEntries; ++i)
                if (listens(t->table[i].dwOwningPid, t->table[i].dwLocalPort)) return true;
        }
    }
    return false;
}

#else
#include <dirent.h>
#include <unistd.h>

#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>

inline bool port_listener_owned_by(uint32_t pid, int port) {
    const unsigned kTcpListen = 0x0A;  // TCP_LISTEN, include/net/tcp_states.h
    std::vector<unsigned long> inodes;
    // Each table: a heading, then one socket a line: slot, local address:port, remote address:port, state, the
    // queues, the timer, retransmits, uid, timeout and the inode, the address and port in hexadecimal.
    for (const char* table : {"/proc/net/tcp", "/proc/net/tcp6"}) {
        FILE* f = std::fopen(table, "r");
        if (f == nullptr) continue;  // no IPv6: no tcp6
        char line[512];
        if (std::fgets(line, sizeof(line), f) != nullptr) {
            while (std::fgets(line, sizeof(line), f) != nullptr) {
                char local[96] = {};
                unsigned state = 0;
                unsigned long inode = 0;
                if (std::sscanf(line, " %*s %95s %*s %x %*s %*s %*s %*s %*s %lu", local, &state, &inode) != 3) continue;
                const char* colon = std::strrchr(local, ':');  // the port in hexadecimal after the last colon
                if (colon != nullptr && state == kTcpListen &&
                    static_cast<int>(std::strtoul(colon + 1, nullptr, 16)) == port)
                    inodes.push_back(inode);
            }
        }
        std::fclose(f);
    }
    if (inodes.empty()) return false;
    const std::string dir = "/proc/" + std::to_string(pid) + "/fd";
    DIR* d = opendir(dir.c_str());
    if (d == nullptr) return false;
    bool found = false;
    while (!found) {
        const dirent* e = readdir(d);
        if (e == nullptr) break;
        char target[64] = {};
        unsigned long inode = 0;
        if (readlink((dir + "/" + e->d_name).c_str(), target, sizeof(target) - 1) > 0 &&
            std::sscanf(target, "socket:[%lu]", &inode) == 1)
            for (unsigned long x : inodes) found = found || x == inode;
    }
    closedir(d);
    return found;
}
#endif
