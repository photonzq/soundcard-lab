// The announcement on Windows (announce.h): the service registered with the DNS Client's mDNS responder through
// DnsServiceRegister (windns.h). dnsapi.dll is loaded when the announcement starts, from the system folder, and its
// four functions are looked up there, so that a Windows without them still runs the gateway, unannounced. The DNS
// Client answers the queries, so the gateway opens no socket of its own on UDP port 5353, and Windows's own mDNS
// firewall rules cover the answers (framework_plan.md, Section 112.3).
#ifdef _WIN32

#include "announce.h"

#include <winsock2.h>
#include <ws2tcpip.h>
#include <iphlpapi.h>
#include <windows.h>
#include <windns.h>

#include <chrono>
#include <condition_variable>
#include <cstdio>
#include <cstring>
#include <mutex>
#include <string>
#include <vector>

namespace {

std::string narrow_name(const wchar_t* w) {
    if (w == nullptr || *w == 0) return std::string();
    const int n = WideCharToMultiByte(CP_UTF8, 0, w, -1, nullptr, 0, nullptr, nullptr);
    std::string s(static_cast<size_t>(n > 0 ? n - 1 : 0), '\0');
    if (n > 1) WideCharToMultiByte(CP_UTF8, 0, w, -1, &s[0], n, nullptr, nullptr);
    return s;
}

#ifndef SCM_NO_MDNS
std::wstring wide(const std::string& s) {
    if (s.empty()) return std::wstring();
    const int n = MultiByteToWideChar(CP_UTF8, 0, s.data(), static_cast<int>(s.size()), nullptr, 0);
    std::wstring w(static_cast<size_t>(n), L'\0');
    MultiByteToWideChar(CP_UTF8, 0, s.data(), static_cast<int>(s.size()), &w[0], n);
    return w;
}

// Windows's text for an error number, with the number.
std::string error_text(DWORD code) {
    char text[256] = {};
    DWORD n = FormatMessageA(FORMAT_MESSAGE_FROM_SYSTEM | FORMAT_MESSAGE_IGNORE_INSERTS, nullptr, code, 0, text,
                             sizeof(text), nullptr);
    while (n > 0 && (text[n - 1] == '\r' || text[n - 1] == '\n' || text[n - 1] == ' ' || text[n - 1] == '.'))
        text[--n] = 0;
    char b[320];
    std::snprintf(b, sizeof b, "%s (error %lu)", n > 0 ? text : "no text from Windows", static_cast<unsigned long>(code));
    return b;
}

// The interface that holds the address, with the address itself for the registration; false when none holds it.
bool interface_of(const std::string& address, ULONG* index, bool* is_v4, IN_ADDR* v4, IN6_ADDR* v6) {
    *is_v4 = InetPtonA(AF_INET, address.c_str(), v4) == 1;
    if (!*is_v4 && InetPtonA(AF_INET6, address.c_str(), v6) != 1) return false;
    ULONG size = 16 * 1024;
    std::vector<unsigned char> buf;
    ULONG rc = ERROR_BUFFER_OVERFLOW;
    for (int tries = 0; tries < 3 && rc == ERROR_BUFFER_OVERFLOW; ++tries) {  // the list may grow between the calls
        buf.resize(size);
        rc = GetAdaptersAddresses(AF_UNSPEC, GAA_FLAG_SKIP_ANYCAST | GAA_FLAG_SKIP_MULTICAST | GAA_FLAG_SKIP_DNS_SERVER,
                                  nullptr, reinterpret_cast<IP_ADAPTER_ADDRESSES*>(buf.data()), &size);
    }
    if (rc != NO_ERROR) return false;
    for (auto* a = reinterpret_cast<IP_ADAPTER_ADDRESSES*>(buf.data()); a; a = a->Next) {
        for (auto* u = a->FirstUnicastAddress; u; u = u->Next) {
            const sockaddr* sa = u->Address.lpSockaddr;
            if (sa == nullptr) continue;
            if (*is_v4 && sa->sa_family == AF_INET &&
                std::memcmp(&reinterpret_cast<const sockaddr_in*>(sa)->sin_addr, v4, sizeof(*v4)) == 0) {
                *index = a->IfIndex;
                return true;
            }
            if (!*is_v4 && sa->sa_family == AF_INET6 &&
                std::memcmp(&reinterpret_cast<const sockaddr_in6*>(sa)->sin6_addr, v6, sizeof(*v6)) == 0) {
                *index = a->Ipv6IfIndex;
                return true;
            }
        }
    }
    return false;
}

struct State {
    HMODULE dll = nullptr;
    decltype(&DnsServiceConstructInstance) construct = nullptr;
    decltype(&DnsServiceRegister) reg = nullptr;
    decltype(&DnsServiceDeRegister) dereg = nullptr;
    decltype(&DnsServiceFreeInstance) free_instance = nullptr;
    PDNS_SERVICE_INSTANCE instance = nullptr;  // the gateway's own, freed after the deregistration
    // The DNS Client's copy of what it registered, kept for the deregistration: when the name asked for was taken it
    // carries the name the DNS Client gave instead (NAME(1)), and only a deregistration with that name, the port and
    // the TXT entries withdraws it (framework_plan.md, Section 112.7).
    PDNS_SERVICE_INSTANCE registered = nullptr;
    DNS_SERVICE_REGISTER_REQUEST request{};
    IP4_ADDRESS ip4 = 0;
    IP6_ADDRESS ip6{};
    std::string name;
    AnnounceLog log;
    std::mutex mu;
    std::condition_variable cv;
    bool registering = false;  // a registration was handed to the DNS Client and not withdrawn
    bool withdrawn = false;    // the DNS Client confirmed the deregistration
};

State g;

// The DNS Client's answer to the registration, on a thread of its own: the instance it registered (a copy for the
// caller to free), which carries another name than the one asked for when that was taken. It is kept for the
// deregistration.
VOID WINAPI on_registered(DWORD status, PVOID, PDNS_SERVICE_INSTANCE instance) {
    if (status == ERROR_SUCCESS) {
        const std::string got = instance ? announce_instance_label(narrow_name(instance->pszInstanceName)) : g.name;
        g.log(got.empty() || got == g.name ? announce_line_done(g.name) : announce_line_renamed(g.name, got));
        std::lock_guard<std::mutex> lock(g.mu);
        if (instance != nullptr && g.registered == nullptr) {
            g.registered = instance;
            return;
        }
    } else {
        g.log(announce_line_failed("the DNS Client did not register the service: " + error_text(status)));
    }
    if (instance != nullptr) g.free_instance(instance);
}

// The DNS Client's answer to the deregistration.
VOID WINAPI on_withdrawn(DWORD, PVOID, PDNS_SERVICE_INSTANCE instance) {
    if (instance != nullptr) g.free_instance(instance);
    std::lock_guard<std::mutex> lock(g.mu);
    g.withdrawn = true;
    g.cv.notify_all();
}

#endif  // !SCM_NO_MDNS

}  // namespace

std::string announce_host_label() {
    wchar_t buf[256];
    DWORD n = static_cast<DWORD>(sizeof(buf) / sizeof(buf[0]));
    if (!GetComputerNameExW(ComputerNameDnsHostname, buf, &n)) return std::string();
    return narrow_name(buf);
}

#ifndef SCM_NO_MDNS
bool announce_start(const AnnounceRequest& r, AnnounceLog log, std::string* why) {
    g.dll = LoadLibraryExW(L"dnsapi.dll", nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32);
    if (g.dll == nullptr) {
        *why = "Windows's dnsapi.dll could not be loaded: " + error_text(GetLastError());
        return false;
    }
    g.construct = reinterpret_cast<decltype(g.construct)>(
        reinterpret_cast<void*>(GetProcAddress(g.dll, "DnsServiceConstructInstance")));
    g.reg = reinterpret_cast<decltype(g.reg)>(reinterpret_cast<void*>(GetProcAddress(g.dll, "DnsServiceRegister")));
    g.dereg = reinterpret_cast<decltype(g.dereg)>(reinterpret_cast<void*>(GetProcAddress(g.dll, "DnsServiceDeRegister")));
    g.free_instance = reinterpret_cast<decltype(g.free_instance)>(
        reinterpret_cast<void*>(GetProcAddress(g.dll, "DnsServiceFreeInstance")));
    if (!g.construct || !g.reg || !g.dereg || !g.free_instance) {
        *why = "this Windows's dnsapi.dll has no DnsServiceRegister, which Windows 10 and later have";
        return false;
    }
    ULONG index = 0;  // 0: every interface
    bool is_v4 = false;
    if (!r.address.empty()) {
        IN_ADDR v4{};
        IN6_ADDR v6{};
        if (!interface_of(r.address, &index, &is_v4, &v4, &v6)) {
            *why = "no network interface of this computer holds " + r.address;
            return false;
        }
        if (is_v4) std::memcpy(&g.ip4, &v4, sizeof(g.ip4));  // IP4_ADDRESS: the address's bytes in network order
        else std::memcpy(&g.ip6, &v6, sizeof(g.ip6));
    }
    g.name = r.name;
    g.log = std::move(log);
    const std::wstring instance = wide(r.name + "." + kAnnounceServiceType + ".local");
    const std::wstring host = wide((r.host_label.empty() ? std::string("localhost") : r.host_label) + ".local");
    std::vector<std::wstring> keys, values;
    for (const auto& kv : announce_txt()) {
        keys.push_back(wide(kv.first));
        values.push_back(wide(kv.second));
    }
    std::vector<PCWSTR> key_ptrs, value_ptrs;
    for (size_t k = 0; k < keys.size(); ++k) {
        key_ptrs.push_back(keys[k].c_str());
        value_ptrs.push_back(values[k].c_str());
    }
    g.instance = g.construct(instance.c_str(), host.c_str(), (!r.address.empty() && is_v4) ? &g.ip4 : nullptr,
                             (!r.address.empty() && !is_v4) ? &g.ip6 : nullptr, static_cast<WORD>(r.port), 0, 0,
                             static_cast<DWORD>(key_ptrs.size()), key_ptrs.data(), value_ptrs.data());
    if (g.instance == nullptr) {
        *why = "DnsServiceConstructInstance gave no instance for \"" + r.name + "\"";
        return false;
    }
    g.request.Version = DNS_QUERY_REQUEST_VERSION1;  // the only version the request takes (windns.h)
    g.request.InterfaceIndex = index;
    g.request.pServiceInstance = g.instance;
    g.request.pRegisterCompletionCallback = on_registered;
    g.request.pQueryContext = nullptr;
    g.request.hCredentials = nullptr;
    g.request.unicastEnabled = FALSE;  // over multicast DNS, not through a DNS server
    g.log(announce_line_start(r.name, "Windows's DNS Client", r.host_label, r.port));
    const DWORD rc = g.reg(&g.request, nullptr);
    if (rc != DNS_REQUEST_PENDING) {
        g.free_instance(g.instance);
        g.instance = nullptr;
        g.log(announce_line_failed("DnsServiceRegister refused the service: " + error_text(rc)));
        return true;  // the start line went out, so the outcome is a line too
    }
    g.registering = true;
    return true;
}

void announce_stop() {
    if (!g.registering) return;
    g.registering = false;
    {
        // the instance as registered, under the name the DNS Client gave it; before its answer, the one asked for
        std::lock_guard<std::mutex> lock(g.mu);
        if (g.registered != nullptr) g.request.pServiceInstance = g.registered;
    }
    g.request.pRegisterCompletionCallback = on_withdrawn;  // the deregistration reports through the same request
    if (g.dereg(&g.request, nullptr) == DNS_REQUEST_PENDING) {
        // The responder's goodbye goes out before the gateway ends; the registration would also end with the
        // process. A bound for the gateway's exit, not a measured time.
        std::unique_lock<std::mutex> lock(g.mu);
        g.cv.wait_for(lock, std::chrono::seconds(2), [] { return g.withdrawn; });
        if (!g.withdrawn) return;  // the DNS Client may still use the instance: it is left to the process's end
    }
    g.free_instance(g.instance);
    g.instance = nullptr;
    std::lock_guard<std::mutex> lock(g.mu);
    if (g.registered != nullptr) g.free_instance(g.registered);
    g.registered = nullptr;
}

#else  // built with SCM_MDNS=OFF

bool announce_start(const AnnounceRequest&, AnnounceLog, std::string* why) {
    *why = "this gateway was built with mDNS switched off (SCM_MDNS=OFF)";
    return false;
}

void announce_stop() {}

#endif  // SCM_NO_MDNS
#endif  // _WIN32
