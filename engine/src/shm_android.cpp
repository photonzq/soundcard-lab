// Named shared-memory mappings on Android (shm.h; framework_plan.md, Sections 159.3, 159.9 and 159.17). Bionic has no
// POSIX shared-memory objects (shm_open), so each mapping is an ASharedMemory region (android/sharedmem.h, API 26),
// which has no name another process could open: another process maps a region only from its descriptor. The engine is
// the hub that hands the descriptors out (Section 159.17). It keeps the list of every shared region, its own and those
// the gateway gives it, and serves it on a Unix socket of the type SOCK_SEQPACKET with the fixed name
// soundcardlab-engine in Linux's abstract namespace, each descriptor passed with its message (SCM_RIGHTS).
//
// Every process keeps the regions it created in a list of its own; in the engine, which serves (shm_serve_start), that
// list is the hub's and holds the regions the clients registered as well. shm_open_existing looks in the process's own
// list first, so that a process opens its own regions as on Linux (the engine the gateway's once they are registered,
// a check its own); otherwise it asks the hub over one connection per process, opened at the first request and opened
// again at the request after one that found no engine. shm_create in a process that does not serve registers the new
// region with the hub, if there is one, and waits for the reply, so that a command naming the region never reaches the
// engine before the region does; without a hub the region stays in the process's own list. shm_close withdraws a
// region the process registered. The engine checks no peer, cleans up after no client that died, and nothing outlives
// its process, so shm_remove_stale has nothing to remove (the user's choices, Section 159.17).
#include "shm.h"

#include <algorithm>
#include <atomic>
#include <cerrno>
#include <climits>
#include <csignal>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <mutex>
#include <string>
#include <thread>
#include <vector>

#include <android/sharedmem.h>
#include <fcntl.h>
#include <poll.h>
#include <pthread.h>
#include <sys/mman.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <sys/un.h>
#include <unistd.h>

namespace {

constexpr char kHubName[] = "soundcardlab-engine";  // in the abstract namespace (Section 159.17)
constexpr int kRequestTimeoutMs = 3000;             // a client's request to the hub gives up after this

enum HubOp : uint32_t { HUB_OPEN = 1, HUB_REGISTER = 2, HUB_WITHDRAW = 3 };

// The messages, of fixed sizes; a descriptor rides with a registration and with the reply to an opening.
struct HubRequest {
    uint32_t op;     // HubOp
    uint32_t reserved;
    uint64_t bytes;  // HUB_REGISTER: the region's size
    char name[96];   // as long as a mapping's name (shm.h)
};
struct HubReply {
    int32_t result;  // 0, or an errno value
    uint32_t reserved;
    uint64_t bytes;  // HUB_OPEN: the region's size
    char text[160];  // why not, when result is not 0
};

struct Entry {
    std::string name;
    int fd;
    uint64_t bytes;
    bool registered;  // a client's region that the hub lists too: shm_close withdraws it
};

std::mutex g_mu;            // guards g_list
std::vector<Entry> g_list;  // this process's regions; in the engine also those the clients registered
std::atomic<bool> g_serving{false};  // this process is the hub
int g_listen = -1;
int g_wake[2] = {-1, -1};   // written by shm_serve_stop to end the server's thread
std::thread g_server;
std::mutex g_conn_mu;       // guards g_conn
int g_conn = -1;            // a client's connection to the hub

Entry* find_entry(const char* name) {  // under g_mu
    for (Entry& e : g_list)
        if (e.name == name) return &e;
    return nullptr;
}

void set_err(char* err, size_t errlen, const char* what, const char* name, int code) {
    if (err != nullptr && errlen > 0) std::snprintf(err, errlen, "%s(%s) failed: %s", what, name, std::strerror(code));
}

// The hub's address: a null byte first in sun_path puts the name in the abstract namespace (unix(7)).
socklen_t hub_address(sockaddr_un* a) {
    std::memset(a, 0, sizeof(*a));
    a->sun_family = AF_UNIX;
    std::memcpy(a->sun_path + 1, kHubName, sizeof(kHubName) - 1);
    return static_cast<socklen_t>(offsetof(sockaddr_un, sun_path) + 1 + sizeof(kHubName) - 1);
}

// One message, with a descriptor (fd >= 0) or without one. MSG_NOSIGNAL: a peer that has gone gives EPIPE, no SIGPIPE.
bool send_message(int sock, const void* data, size_t len, int fd) {
    iovec iov{const_cast<void*>(data), len};
    msghdr msg{};
    msg.msg_iov = &iov;
    msg.msg_iovlen = 1;
    alignas(cmsghdr) char ctl[CMSG_SPACE(sizeof(int))];
    if (fd >= 0) {
        std::memset(ctl, 0, sizeof(ctl));
        msg.msg_control = ctl;
        msg.msg_controllen = sizeof(ctl);
        cmsghdr* c = CMSG_FIRSTHDR(&msg);
        c->cmsg_level = SOL_SOCKET;
        c->cmsg_type = SCM_RIGHTS;
        c->cmsg_len = CMSG_LEN(sizeof(int));
        std::memcpy(CMSG_DATA(c), &fd, sizeof(int));
    }
    ssize_t r;
    do {
        r = sendmsg(sock, &msg, MSG_NOSIGNAL);
    } while (r < 0 && errno == EINTR);
    return r == static_cast<ssize_t>(len);
}

// One message: the bytes received (0 when the peer has closed, -1 on an error), and in *fd the descriptor that came
// with it, or -1.
ssize_t receive_message(int sock, void* data, size_t len, int* fd) {
    *fd = -1;
    iovec iov{data, len};
    msghdr msg{};
    msg.msg_iov = &iov;
    msg.msg_iovlen = 1;
    alignas(cmsghdr) char ctl[CMSG_SPACE(sizeof(int))];
    msg.msg_control = ctl;
    msg.msg_controllen = sizeof(ctl);
    ssize_t r;
    do {
        r = recvmsg(sock, &msg, MSG_CMSG_CLOEXEC);
    } while (r < 0 && errno == EINTR);
    if (r <= 0) return r;
    for (cmsghdr* c = CMSG_FIRSTHDR(&msg); c != nullptr; c = CMSG_NXTHDR(&msg, c))
        if (c->cmsg_level == SOL_SOCKET && c->cmsg_type == SCM_RIGHTS && c->cmsg_len >= CMSG_LEN(sizeof(int)))
            std::memcpy(fd, CMSG_DATA(c), sizeof(int));
    if ((msg.msg_flags & (MSG_TRUNC | MSG_CTRUNC)) != 0) {
        if (*fd >= 0) close(*fd);
        *fd = -1;
        errno = EMSGSIZE;
        return -1;
    }
    return r;
}

// ---- the hub, in the engine --------------------------------------------------------------------------------------

// Serve one request of a client; false when the client has gone and its connection is to be closed.
bool serve_request(int conn) {
    HubRequest rq{};
    int got = -1;
    const ssize_t n = receive_message(conn, &rq, sizeof(rq), &got);
    if (n <= 0) return false;
    rq.name[sizeof(rq.name) - 1] = 0;
    HubReply rp{};
    int give = -1;
    if (n != static_cast<ssize_t>(sizeof(rq))) {
        rp.result = EPROTO;
        std::snprintf(rp.text, sizeof(rp.text), "a request of %zd bytes, not %zu", n, sizeof(rq));
    } else {
        std::lock_guard<std::mutex> lock(g_mu);
        Entry* e = find_entry(rq.name);
        switch (rq.op) {
        case HUB_OPEN:
            if (e == nullptr) {
                rp.result = ENOENT;
                std::snprintf(rp.text, sizeof(rp.text), "the engine lists no region named %s", rq.name);
            } else {
                give = fcntl(e->fd, F_DUPFD_CLOEXEC, 0);  // a copy, so that a withdrawal meanwhile cannot close it
                rp.bytes = e->bytes;
                if (give < 0) {
                    rp.result = errno;
                    std::snprintf(rp.text, sizeof(rp.text), "the engine could not hand %s over: %s", rq.name,
                                  std::strerror(errno));
                }
            }
            break;
        case HUB_REGISTER:
            if (got < 0) {
                rp.result = EINVAL;
                std::snprintf(rp.text, sizeof(rp.text), "a registration of %s without a descriptor", rq.name);
            } else if (e != nullptr) {
                rp.result = EEXIST;
                std::snprintf(rp.text, sizeof(rp.text), "the engine lists a region named %s already", rq.name);
            } else {
                g_list.push_back({rq.name, got, rq.bytes, false});
                got = -1;  // the list holds it now
            }
            break;
        case HUB_WITHDRAW:
            if (e == nullptr) {
                rp.result = ENOENT;
                std::snprintf(rp.text, sizeof(rp.text), "the engine lists no region named %s", rq.name);
            } else {
                close(e->fd);
                g_list.erase(g_list.begin() + (e - g_list.data()));
            }
            break;
        default:
            rp.result = EPROTO;
            std::snprintf(rp.text, sizeof(rp.text), "an unknown request (%u)", rq.op);
        }
    }
    if (got >= 0) close(got);
    const bool sent = send_message(conn, &rp, sizeof(rp), rp.result == 0 ? give : -1);
    if (give >= 0) close(give);
    return sent;
}

// The server's thread: the listening socket, the clients' connections and the wake-up pipe, until shm_serve_stop.
void serve() {
    // the stop signals go to the engine's other threads, as they do from the stream threads (platform.h)
    sigset_t s;
    sigemptyset(&s);
    sigaddset(&s, SIGINT);
    sigaddset(&s, SIGTERM);
    pthread_sigmask(SIG_BLOCK, &s, nullptr);
    std::vector<int> conns;
    for (;;) {
        std::vector<pollfd> p;
        p.push_back({g_wake[0], POLLIN, 0});
        p.push_back({g_listen, POLLIN, 0});
        for (int c : conns) p.push_back({c, POLLIN, 0});
        if (poll(p.data(), static_cast<nfds_t>(p.size()), -1) < 0) {
            if (errno == EINTR) continue;
            break;
        }
        if (p[0].revents != 0) break;
        if ((p[1].revents & POLLIN) != 0) {
            const int c = accept4(g_listen, nullptr, nullptr, SOCK_CLOEXEC);
            if (c >= 0) conns.push_back(c);
        }
        for (size_t i = 2; i < p.size(); ++i) {
            if (p[i].revents == 0) continue;
            if (!serve_request(p[i].fd)) {  // the client has gone: nothing of it is cleaned up (Section 159.17)
                close(p[i].fd);
                conns.erase(std::find(conns.begin(), conns.end(), p[i].fd));
            }
        }
    }
    for (int c : conns) close(c);
}

// ---- a client's requests ---------------------------------------------------------------------------------------------

bool connect_hub(char* why, size_t n) {  // under g_conn_mu
    if (g_conn >= 0) return true;
    const int s = socket(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC, 0);
    if (s < 0) {
        std::snprintf(why, n, "socket: %s", std::strerror(errno));
        return false;
    }
    sockaddr_un a;
    const socklen_t len = hub_address(&a);
    if (connect(s, reinterpret_cast<const sockaddr*>(&a), len) != 0) {
        const int e = errno;
        close(s);
        std::snprintf(why, n, "no engine answers on its socket %s (%s)", kHubName, std::strerror(e));
        return false;
    }
    timeval tv{kRequestTimeoutMs / 1000, (kRequestTimeoutMs % 1000) * 1000};
    setsockopt(s, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof(tv));
    setsockopt(s, SOL_SOCKET, SO_SNDTIMEO, &tv, sizeof(tv));
    g_conn = s;
    return true;
}

// One request to the hub and its reply. False, with the reason in why, when there is no hub or the exchange failed;
// the connection is then closed, and the next request opens a new one.
bool ask_hub(const HubRequest& rq, int send_fd, HubReply* rp, int* recv_fd, char* why, size_t n) {
    std::lock_guard<std::mutex> lock(g_conn_mu);
    *recv_fd = -1;
    if (!connect_hub(why, n)) return false;
    if (!send_message(g_conn, &rq, sizeof(rq), send_fd)) {
        std::snprintf(why, n, "the engine's socket %s: %s", kHubName, std::strerror(errno));
        close(g_conn);
        g_conn = -1;
        return false;
    }
    const ssize_t r = receive_message(g_conn, rp, sizeof(*rp), recv_fd);
    if (r != static_cast<ssize_t>(sizeof(*rp))) {
        if (r == 0) std::snprintf(why, n, "the engine closed its socket %s", kHubName);
        else std::snprintf(why, n, "the engine's socket %s: %s", kHubName, r < 0 ? std::strerror(errno) : "a short reply");
        if (*recv_fd >= 0) close(*recv_fd);
        *recv_fd = -1;
        close(g_conn);
        g_conn = -1;
        return false;
    }
    rp->text[sizeof(rp->text) - 1] = 0;
    return true;
}

bool map_region(SharedMapping* m, int fd, const char* name, uint64_t bytes, char* err, size_t errlen) {
    void* p = mmap(nullptr, static_cast<size_t>(bytes), PROT_READ | PROT_WRITE, MAP_SHARED, fd, 0);
    if (p == MAP_FAILED) {
        set_err(err, errlen, "mmap", name, errno);
        return false;
    }
    m->base = p;
    m->bytes = bytes;
    std::snprintf(m->name, sizeof(m->name), "%s", name);
    return true;
}

}  // namespace

// ---- shm.h -----------------------------------------------------------------------------------------------------------

bool shm_create(SharedMapping* m, const char* name, uint64_t bytes, char* err, size_t errlen) {
    std::memset(m, 0, sizeof(*m));
    if (name == nullptr || name[0] == 0 || std::strlen(name) >= sizeof(HubRequest{}.name)) {
        set_err(err, errlen, "shm_create", name != nullptr ? name : "", ENAMETOOLONG);
        return false;
    }
    if (bytes == 0 || bytes > SIZE_MAX) {
        set_err(err, errlen, "shm_create", name, EINVAL);
        return false;
    }
    {
        std::lock_guard<std::mutex> lock(g_mu);
        if (find_entry(name) != nullptr) {  // as shm_open with O_EXCL refuses a name that exists
            set_err(err, errlen, "shm_create", name, EEXIST);
            return false;
        }
    }
    // The name labels the region in the process's memory map (/proc/<pid>/maps); other processes find it by the hub.
    const int fd = ASharedMemory_create(name, static_cast<size_t>(bytes));
    if (fd < 0) {
        set_err(err, errlen, "ASharedMemory_create", name, fd == -1 ? errno : -fd);
        return false;
    }
    if (!map_region(m, fd, name, bytes, err, errlen)) {
        close(fd);
        return false;
    }
    bool registered = false;
    if (!g_serving) {  // a client: the hub lists the region too, if there is a hub
        HubRequest rq{};
        rq.op = HUB_REGISTER;
        rq.bytes = bytes;
        std::snprintf(rq.name, sizeof(rq.name), "%s", name);
        HubReply rp{};
        int none = -1;
        char why[200];
        if (ask_hub(rq, fd, &rp, &none, why, sizeof(why))) {
            if (none >= 0) close(none);
            if (rp.result != 0) {
                munmap(m->base, static_cast<size_t>(bytes));
                close(fd);
                std::memset(m, 0, sizeof(*m));
                if (err != nullptr && errlen > 0) std::snprintf(err, errlen, "%s: %s", name, rp.text);
                return false;
            }
            registered = true;
        }
    }
    {
        std::lock_guard<std::mutex> lock(g_mu);
        g_list.push_back({name, fd, bytes, registered});
    }
    m->unlink_on_close = true;  // this process created it: shm_close takes it off the lists
    return true;
}

// A region already listed (in the engine, the directory of an earlier publication) is opened; none of an earlier run
// can exist.
bool shm_create_or_open(SharedMapping* m, const char* name, uint64_t bytes, char* err, size_t errlen) {
    {
        std::lock_guard<std::mutex> lock(g_mu);
        if (const Entry* e = find_entry(name)) {
            std::memset(m, 0, sizeof(*m));
            if (e->bytes < bytes) {
                set_err(err, errlen, "shm_create_or_open", name, EINVAL);
                return false;
            }
            return map_region(m, e->fd, name, bytes, err, errlen);
        }
    }
    return shm_create(m, name, bytes, err, errlen);
}

bool shm_open_existing(SharedMapping* m, const char* name, char* err, size_t errlen) {
    std::memset(m, 0, sizeof(*m));
    {
        std::lock_guard<std::mutex> lock(g_mu);
        if (const Entry* e = find_entry(name)) return map_region(m, e->fd, name, e->bytes, err, errlen);
    }
    if (g_serving) {
        if (err != nullptr && errlen > 0) std::snprintf(err, errlen, "the engine lists no region named %s", name);
        return false;
    }
    if (name == nullptr || std::strlen(name) >= sizeof(HubRequest{}.name)) {
        set_err(err, errlen, "shm_open_existing", name != nullptr ? name : "", ENAMETOOLONG);
        return false;
    }
    HubRequest rq{};
    rq.op = HUB_OPEN;
    std::snprintf(rq.name, sizeof(rq.name), "%s", name);
    HubReply rp{};
    int fd = -1;
    char why[200];
    if (!ask_hub(rq, -1, &rp, &fd, why, sizeof(why))) {
        if (err != nullptr && errlen > 0) std::snprintf(err, errlen, "%s: %s", name, why);
        return false;
    }
    if (rp.result != 0 || fd < 0) {
        if (fd >= 0) close(fd);
        if (err != nullptr && errlen > 0)
            std::snprintf(err, errlen, "%s: %s", name, rp.result != 0 ? rp.text : "the engine sent no descriptor");
        return false;
    }
    const size_t size = ASharedMemory_getSize(fd);  // the region's own size, as Linux gives the object's (0: unknown)
    const uint64_t bytes = size > 0 ? static_cast<uint64_t>(size) : rp.bytes;
    const bool ok = map_region(m, fd, name, bytes, err, errlen);
    close(fd);  // the view keeps the region
    return ok;
}

void shm_close(SharedMapping* m) {
    if (m->base != nullptr) munmap(m->base, static_cast<size_t>(m->bytes));
    if (m->unlink_on_close && m->name[0] != 0) {
        int fd = -1;
        bool withdraw = false;
        {
            std::lock_guard<std::mutex> lock(g_mu);
            for (auto it = g_list.begin(); it != g_list.end(); ++it)
                if (it->name == m->name) {
                    fd = it->fd;
                    withdraw = it->registered;
                    g_list.erase(it);
                    break;
                }
        }
        if (fd >= 0) close(fd);
        if (withdraw) {  // the hub lists it too: withdrawn, so that the hub lets go of the region
            HubRequest rq{};
            rq.op = HUB_WITHDRAW;
            std::snprintf(rq.name, sizeof(rq.name), "%s", m->name);
            HubReply rp{};
            int none = -1;
            char why[200];
            if (ask_hub(rq, -1, &rp, &none, why, sizeof(why)) && none >= 0) close(none);
        }
    }
    std::memset(m, 0, sizeof(*m));
}

int shm_remove_stale(const char*) { return 0; }

bool shm_serve_start(char* err, size_t errlen) {
    if (g_serving) return true;
    const int s = socket(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC, 0);
    if (s < 0) {
        set_err(err, errlen, "socket", kHubName, errno);
        return false;
    }
    sockaddr_un a;
    const socklen_t len = hub_address(&a);
    if (bind(s, reinterpret_cast<const sockaddr*>(&a), len) != 0 || listen(s, 16) != 0) {
        const int e = errno;
        close(s);
        if (err != nullptr && errlen > 0)
            std::snprintf(err, errlen, "the engine's socket %s could not be opened: %s%s", kHubName, std::strerror(e),
                          e == EADDRINUSE ? " (another engine holds it)" : "");
        return false;
    }
    if (pipe2(g_wake, O_CLOEXEC) != 0) {
        set_err(err, errlen, "pipe2", kHubName, errno);
        close(s);
        return false;
    }
    g_listen = s;
    g_serving = true;
    g_server = std::thread(serve);
    return true;
}

void shm_serve_stop() {
    if (!g_serving) return;
    const char one = 1;
    const ssize_t r = write(g_wake[1], &one, 1);
    (void)r;
    if (g_server.joinable()) g_server.join();
    close(g_listen);
    close(g_wake[0]);
    close(g_wake[1]);
    g_listen = g_wake[0] = g_wake[1] = -1;
    {
        std::lock_guard<std::mutex> lock(g_mu);  // the clients' registrations, and any region of the engine's left open
        for (Entry& e : g_list) close(e.fd);
        g_list.clear();
    }
    g_serving = false;
}
