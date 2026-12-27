// The announcement on Linux and other POSIX systems (announce.h): the service registered with Avahi's daemon through
// its client library, libavahi-client, which talks to the daemon over D-Bus. The library is loaded when the
// announcement starts (dlopen of libavahi-client.so.3 and libavahi-common.so.3), so that a computer without Avahi runs
// the gateway, unannounced; its headers (libavahi-client-dev) are needed to build only, and a gateway built without
// them says so when it starts (framework_plan.md, Section 112.6). Avahi probes for the name, reports a conflict, and
// the gateway then takes the next name Avahi proposes ("NAME #2"); with AVAHI_CLIENT_NO_FAIL the client waits for a
// daemon that is not running yet and registers once it runs. Android has announce_android.cpp instead.
#if !defined(_WIN32) && !defined(__ANDROID__)

#include "announce.h"

#include <unistd.h>

std::string announce_host_label() {
    char buf[256] = {};
    if (gethostname(buf, sizeof(buf) - 1) != 0) return std::string();
    std::string h = buf;
    const size_t dot = h.find('.');  // the label alone, as Avahi publishes it before .local
    return dot == std::string::npos ? h : h.substr(0, dot);
}

#if defined(SCM_HAVE_AVAHI) && !defined(SCM_NO_MDNS)

#include <arpa/inet.h>
#include <avahi-client/client.h>
#include <avahi-client/publish.h>
#include <avahi-common/alternative.h>
#include <avahi-common/error.h>
#include <avahi-common/malloc.h>
#include <avahi-common/thread-watch.h>
#include <dlfcn.h>
#include <ifaddrs.h>
#include <net/if.h>
#include <netinet/in.h>

#include <cstring>

namespace {

// Avahi's functions, looked up in the two libraries.
struct Api {
    decltype(&avahi_threaded_poll_new) poll_new;
    decltype(&avahi_threaded_poll_get) poll_get;
    decltype(&avahi_threaded_poll_start) poll_start;
    decltype(&avahi_threaded_poll_stop) poll_stop;
    decltype(&avahi_threaded_poll_free) poll_free;
    decltype(&avahi_alternative_service_name) alternative_name;
    decltype(&avahi_strerror) strerror_;
    decltype(&avahi_free) free_;
    decltype(&avahi_client_new) client_new;
    decltype(&avahi_client_free) client_free;
    decltype(&avahi_client_errno) client_errno;
    decltype(&avahi_entry_group_new) group_new;
    decltype(&avahi_entry_group_add_service) add_service;
    decltype(&avahi_entry_group_commit) commit;
    decltype(&avahi_entry_group_reset) reset;
    decltype(&avahi_entry_group_is_empty) is_empty;
};

struct State {
    void* common = nullptr;
    void* client_lib = nullptr;
    Api a{};
    AvahiThreadedPoll* poll = nullptr;
    AvahiClient* client = nullptr;
    AvahiEntryGroup* group = nullptr;
    std::string wanted, name;
    int port = 0;
    AvahiIfIndex iface = AVAHI_IF_UNSPEC;
    AvahiProtocol proto = AVAHI_PROTO_UNSPEC;
    AnnounceLog log;
};

State g;

template <typename T>
bool find(void* lib, const char* symbol, T* out) {
    *out = reinterpret_cast<T>(dlsym(lib, symbol));
    return *out != nullptr;
}

std::string avahi_error(int code) { return std::string(g.a.strerror_(code)) + " (Avahi error " + std::to_string(code) + ")"; }

// The next name after a conflict, as Avahi proposes it.
void take_next_name() {
    char* next = g.a.alternative_name(g.name.c_str());
    if (next != nullptr) {
        g.name = next;
        g.a.free_(next);
    }
}

// The service in the entry group, committed; on a conflict found at once, the next name.
void publish(AvahiClient* c);

void on_group(AvahiEntryGroup*, AvahiEntryGroupState state, void*) {
    switch (state) {
    case AVAHI_ENTRY_GROUP_ESTABLISHED:
        g.log(g.name == g.wanted ? announce_line_done(g.name) : announce_line_renamed(g.wanted, g.name));
        break;
    case AVAHI_ENTRY_GROUP_COLLISION:  // another device holds the name: the next one
        take_next_name();
        g.a.reset(g.group);
        if (g.client != nullptr) publish(g.client);
        break;
    case AVAHI_ENTRY_GROUP_FAILURE:
        g.log(announce_line_failed("Avahi did not register the service: " +
                                   avahi_error(g.client != nullptr ? g.a.client_errno(g.client) : AVAHI_ERR_FAILURE)));
        break;
    default:
        break;
    }
}

void publish(AvahiClient* c) {
    if (g.group == nullptr) {
        g.group = g.a.group_new(c, on_group, nullptr);
        if (g.group == nullptr) {
            g.log(announce_line_failed("Avahi gave no entry group: " + avahi_error(g.a.client_errno(c))));
            return;
        }
    }
    if (!g.a.is_empty(g.group)) return;
    std::string txt[2];
    const auto entries = announce_txt();
    for (size_t k = 0; k < 2 && k < entries.size(); ++k) txt[k] = entries[k].first + "=" + entries[k].second;
    for (int tries = 0; tries < 20; ++tries) {  // a bound on names taken one after another, not expected to be reached
        const int rc = g.a.add_service(g.group, g.iface, g.proto, static_cast<AvahiPublishFlags>(0), g.name.c_str(),
                                       kAnnounceServiceType, nullptr, nullptr, static_cast<uint16_t>(g.port),
                                       txt[0].c_str(), txt[1].c_str(), static_cast<const char*>(nullptr));
        if (rc == AVAHI_ERR_COLLISION) {  // a name this computer's daemon already holds: the next one
            take_next_name();
            g.a.reset(g.group);
            continue;
        }
        if (rc < 0) {
            g.log(announce_line_failed("Avahi did not take the service: " + avahi_error(rc)));
            return;
        }
        const int committed = g.a.commit(g.group);
        if (committed < 0) g.log(announce_line_failed("Avahi did not commit the service: " + avahi_error(committed)));
        return;
    }
    g.log(announce_line_failed("every name Avahi proposed after \"" + g.wanted + "\" was taken"));
}

void on_client(AvahiClient* c, AvahiClientState state, void*) {
    switch (state) {
    case AVAHI_CLIENT_S_RUNNING:  // the daemon runs and holds its host name: the service goes in
        publish(c);
        break;
    case AVAHI_CLIENT_S_COLLISION:  // the daemon is choosing another host name: the service is withdrawn until then
    case AVAHI_CLIENT_S_REGISTERING:
        if (g.group != nullptr) g.a.reset(g.group);
        break;
    case AVAHI_CLIENT_CONNECTING:  // no daemon yet (AVAHI_CLIENT_NO_FAIL): the client waits for one
        g.log("mDNS: not announced yet: avahi-daemon is not running; the gateway announces itself once it runs "
              "(sudo systemctl start avahi-daemon, or install avahi-daemon)");
        break;
    case AVAHI_CLIENT_FAILURE:
        g.log(announce_line_failed("the connection to avahi-daemon failed: " + avahi_error(g.a.client_errno(c))));
        break;
    }
}

// The interface that holds the address (getifaddrs), with the address's family; false when none holds it.
bool interface_of(const std::string& address, AvahiIfIndex* index, AvahiProtocol* proto) {
    in_addr v4{};
    in6_addr v6{};
    const bool is_v4 = inet_pton(AF_INET, address.c_str(), &v4) == 1;
    if (!is_v4 && inet_pton(AF_INET6, address.c_str(), &v6) != 1) return false;
    ifaddrs* list = nullptr;
    if (getifaddrs(&list) != 0) return false;
    bool found = false;
    for (ifaddrs* a = list; a && !found; a = a->ifa_next) {
        if (a->ifa_addr == nullptr) continue;
        if (is_v4 && a->ifa_addr->sa_family == AF_INET)
            found = std::memcmp(&reinterpret_cast<const sockaddr_in*>(a->ifa_addr)->sin_addr, &v4, sizeof(v4)) == 0;
        else if (!is_v4 && a->ifa_addr->sa_family == AF_INET6)
            found = std::memcmp(&reinterpret_cast<const sockaddr_in6*>(a->ifa_addr)->sin6_addr, &v6, sizeof(v6)) == 0;
        if (found) {
            *index = static_cast<AvahiIfIndex>(if_nametoindex(a->ifa_name));
            *proto = is_v4 ? AVAHI_PROTO_INET : AVAHI_PROTO_INET6;
        }
    }
    freeifaddrs(list);
    return found;
}

}  // namespace

bool announce_start(const AnnounceRequest& r, AnnounceLog log, std::string* why) {
    g.common = dlopen("libavahi-common.so.3", RTLD_NOW | RTLD_LOCAL);
    g.client_lib = dlopen("libavahi-client.so.3", RTLD_NOW | RTLD_LOCAL);
    if (g.common == nullptr || g.client_lib == nullptr) {
        *why = "Avahi's client library (libavahi-client.so.3) is not installed; install libavahi-client3 and "
               "avahi-daemon";
        return false;
    }
    Api& a = g.a;
    const bool ok = find(g.common, "avahi_threaded_poll_new", &a.poll_new) &&
                    find(g.common, "avahi_threaded_poll_get", &a.poll_get) &&
                    find(g.common, "avahi_threaded_poll_start", &a.poll_start) &&
                    find(g.common, "avahi_threaded_poll_stop", &a.poll_stop) &&
                    find(g.common, "avahi_threaded_poll_free", &a.poll_free) &&
                    find(g.common, "avahi_alternative_service_name", &a.alternative_name) &&
                    find(g.common, "avahi_strerror", &a.strerror_) && find(g.common, "avahi_free", &a.free_) &&
                    find(g.client_lib, "avahi_client_new", &a.client_new) &&
                    find(g.client_lib, "avahi_client_free", &a.client_free) &&
                    find(g.client_lib, "avahi_client_errno", &a.client_errno) &&
                    find(g.client_lib, "avahi_entry_group_new", &a.group_new) &&
                    find(g.client_lib, "avahi_entry_group_add_service", &a.add_service) &&
                    find(g.client_lib, "avahi_entry_group_commit", &a.commit) &&
                    find(g.client_lib, "avahi_entry_group_reset", &a.reset) &&
                    find(g.client_lib, "avahi_entry_group_is_empty", &a.is_empty);
    if (!ok) {
        const char* e = dlerror();
        *why = "Avahi's client library lacks a function the gateway uses: " + std::string(e ? e : "");
        return false;
    }
    if (!r.address.empty() && !interface_of(r.address, &g.iface, &g.proto)) {
        *why = "no network interface of this computer holds " + r.address;
        return false;
    }
    g.wanted = g.name = r.name;
    g.port = r.port;
    g.log = std::move(log);
    g.poll = a.poll_new();
    if (g.poll == nullptr) {
        *why = "Avahi's event loop could not be made";
        return false;
    }
    g.log(announce_line_start(r.name, "Avahi", r.host_label, r.port));
    int error = 0;
    // The client's callbacks run on the event loop's thread once it starts; the first ones run inside
    // avahi_client_new, before g.client is set, which is why they take the client as given.
    g.client = a.client_new(a.poll_get(g.poll), AVAHI_CLIENT_NO_FAIL, on_client, nullptr, &error);
    if (g.client == nullptr) {
        a.poll_free(g.poll);
        g.poll = nullptr;
        g.log(announce_line_failed("Avahi's client could not start: " + avahi_error(error)));
        return true;  // the start line went out, so the outcome is a line too
    }
    if (a.poll_start(g.poll) < 0) {
        a.client_free(g.client);
        g.client = nullptr;
        a.poll_free(g.poll);
        g.poll = nullptr;
        g.log(announce_line_failed("Avahi's event loop did not start"));
    }
    return true;
}

void announce_stop() {
    if (g.poll == nullptr) return;
    g.a.poll_stop(g.poll);
    // Freeing the client frees its entry group, and the daemon sends the service's goodbye.
    if (g.client != nullptr) g.a.client_free(g.client);
    g.client = nullptr;
    g.group = nullptr;
    g.a.poll_free(g.poll);
    g.poll = nullptr;
}

#else  // built with SCM_MDNS=OFF, or without Avahi's headers

bool announce_start(const AnnounceRequest&, AnnounceLog, std::string* why) {
#ifdef SCM_NO_MDNS
    *why = "this gateway was built with mDNS switched off (SCM_MDNS=OFF)";
#else
    *why = "this gateway was built without Avahi's headers (libavahi-client-dev), so it cannot announce itself";
#endif
    return false;
}

void announce_stop() {}

#endif  // SCM_HAVE_AVAHI and not SCM_NO_MDNS
#endif  // neither _WIN32 nor __ANDROID__
