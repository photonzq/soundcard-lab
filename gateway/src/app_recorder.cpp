// The app's recorder on Android (app_recorder.h; framework_plan.md, Section 159.24): the gateway's side.
#include "app_recorder.h"

#if defined(__ANDROID__)
#include <errno.h>
#include <stddef.h>
#include <sys/socket.h>
#include <sys/time.h>
#include <sys/un.h>
#include <unistd.h>

#include <cstdio>
#include <cstdlib>
#include <cstring>

namespace {

std::string socket_name() {
    const char* v = std::getenv("SCM_APP_RECORDER");
    return v != nullptr ? std::string(v) : std::string();
}

}  // namespace

bool app_recorder_present() {
    return !socket_name().empty();
}

uint32_t app_recorder_start(const std::vector<std::string>& args, int log_fd, int* link, std::string* error) {
    using namespace app_recorder_protocol;
    *link = -1;
    const std::string name = socket_name();
    std::string request(8, '\0');
    const uint32_t head[2] = {kRequest, static_cast<uint32_t>(args.size())};
    std::memcpy(&request[0], head, sizeof(head));
    for (const std::string& a : args) {
        request += a;
        request.push_back('\0');
    }
    sockaddr_un addr{};
    addr.sun_family = AF_UNIX;
    if (request.size() > kRequestMax || name.size() + 1 > sizeof(addr.sun_path)) {
        *error = "The recording's arguments do not fit the app's recorder.";
        return 0;
    }
    std::memcpy(addr.sun_path + 1, name.data(), name.size());  // the abstract namespace: a null byte first
    const auto addr_len = static_cast<socklen_t>(offsetof(sockaddr_un, sun_path) + 1 + name.size());
    const int s = socket(AF_UNIX, SOCK_SEQPACKET | SOCK_CLOEXEC, 0);
    if (s < 0) {
        *error = std::string("The app's recorder could not be reached: ") + std::strerror(errno);
        return 0;
    }
    if (connect(s, reinterpret_cast<sockaddr*>(&addr), addr_len) != 0) {
        const int e = errno;
        close(s);
        *error = e == ECONNREFUSED || e == ENOENT
                     ? "The app's recorder is not free: the app records one recording at a time, and the next recorder "
                       "is ready a moment after the last one has ended."
                     : std::string("The app's recorder could not be reached: ") + std::strerror(e);
        return 0;
    }
    // The request and its reply within 3 s, as the hub's requests (shm_android.cpp).
    timeval limit{3, 0};
    setsockopt(s, SOL_SOCKET, SO_RCVTIMEO, &limit, sizeof(limit));
    setsockopt(s, SOL_SOCKET, SO_SNDTIMEO, &limit, sizeof(limit));
    iovec iov{&request[0], request.size()};
    char control[CMSG_SPACE(sizeof(int))] = {};
    msghdr msg{};
    msg.msg_iov = &iov;
    msg.msg_iovlen = 1;
    msg.msg_control = control;
    msg.msg_controllen = sizeof(control);
    cmsghdr* c = CMSG_FIRSTHDR(&msg);
    c->cmsg_level = SOL_SOCKET;
    c->cmsg_type = SCM_RIGHTS;
    c->cmsg_len = CMSG_LEN(sizeof(int));
    std::memcpy(CMSG_DATA(c), &log_fd, sizeof(int));
    Message reply{};
    if (sendmsg(s, &msg, MSG_NOSIGNAL) != static_cast<ssize_t>(request.size()) ||
        recv(s, &reply, sizeof(reply), 0) != static_cast<ssize_t>(sizeof(reply)) || reply.what != kStarted ||
        reply.value == 0) {
        close(s);
        *error = "The app's recorder did not take the recording.";
        return 0;
    }
    *link = s;
    return reply.value;
}

bool app_recorder_running(int link, uint32_t* code) {
    using namespace app_recorder_protocol;
    Message m{};
    const ssize_t n = recv(link, &m, sizeof(m), MSG_DONTWAIT);
    if (n < 0 && (errno == EAGAIN || errno == EWOULDBLOCK || errno == EINTR)) return true;
    *code = n == static_cast<ssize_t>(sizeof(m)) && m.what == kEnded ? m.value : 1u;
    return false;
}

void app_recorder_close(int link) {
    if (link >= 0) close(link);
}

bool app_recorder_process(int64_t pid) {
    char path[48], name[256] = "";
    std::snprintf(path, sizeof(path), "/proc/%lld/cmdline", static_cast<long long>(pid));
    if (FILE* f = std::fopen(path, "r")) {
        const size_t n = std::fread(name, 1, sizeof(name) - 1, f);
        name[n] = 0;  // the cmdline's first string, the process's name
        std::fclose(f);
    }
    const char* colon = std::strrchr(name, ':');
    return colon != nullptr && std::strcmp(colon, ":recorder") == 0;
}
#endif
