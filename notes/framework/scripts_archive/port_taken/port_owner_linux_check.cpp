// Check of launcher/port_owner.h on Linux: port_listener_owned_by(pid, port) against listening sockets this program
// opens itself, in its own process and in a child, as the launcher asks it about its gateway. Each check prints ok or
// FAIL, its name, value and reference.
//
//     g++ -std=c++20 -O1 -Wall -Wextra -I <repository>/launcher port_owner_linux_check.cpp -o port_owner_check
//     ./port_owner_check
#include <arpa/inet.h>
#include <netinet/in.h>
#include <sys/socket.h>
#include <sys/wait.h>
#include <unistd.h>

#include <cstdio>

#include "port_owner.h"

static int failed = 0;

static void check(const char* name, bool value, bool reference) {
    const bool ok = value == reference;
    if (!ok) ++failed;
    std::printf("  %s %s: value %d, reference %d\n", ok ? "ok  " : "FAIL", name, value ? 1 : 0, reference ? 1 : 0);
}

// A socket listening on a free port at the loopback address of the family; the port, or -1.
static int listen_on(int family, int* fd_out) {
    const int fd = socket(family, SOCK_STREAM, 0);
    if (fd < 0) return -1;
    int port = -1;
    if (family == AF_INET) {
        sockaddr_in a = {};
        a.sin_family = AF_INET;
        a.sin_addr.s_addr = htonl(INADDR_LOOPBACK);
        socklen_t n = sizeof(a);
        if (bind(fd, reinterpret_cast<sockaddr*>(&a), sizeof(a)) == 0 && listen(fd, 4) == 0 &&
            getsockname(fd, reinterpret_cast<sockaddr*>(&a), &n) == 0)
            port = ntohs(a.sin_port);
    } else {
        sockaddr_in6 a = {};
        a.sin6_family = AF_INET6;
        a.sin6_addr = in6addr_loopback;
        socklen_t n = sizeof(a);
        if (bind(fd, reinterpret_cast<sockaddr*>(&a), sizeof(a)) == 0 && listen(fd, 4) == 0 &&
            getsockname(fd, reinterpret_cast<sockaddr*>(&a), &n) == 0)
            port = ntohs(a.sin6_port);
    }
    *fd_out = fd;
    return port;
}

int main() {
    const uint32_t me = static_cast<uint32_t>(getpid());
    std::printf("this process\n");
    int fd4 = -1;
    const int p4 = listen_on(AF_INET, &fd4);
    std::printf("  (an IPv4 listener on 127.0.0.1:%d)\n", p4);
    check("its own IPv4 listener is found", port_listener_owned_by(me, p4), true);
    check("  not under another process's id (its parent's)", port_listener_owned_by(static_cast<uint32_t>(getppid()), p4),
          false);
    check("  nor on the next port, where nothing listens", port_listener_owned_by(me, p4 + 1), false);
    int fd6 = -1;
    const int p6 = listen_on(AF_INET6, &fd6);
    if (p6 > 0) {
        std::printf("  (an IPv6 listener on [::1]:%d)\n", p6);
        check("its own IPv6 listener is found (tcp6)", port_listener_owned_by(me, p6), true);
    } else {
        std::printf("  (no IPv6 loopback here: the IPv6 case is left out)\n");
    }
    close(fd4);
    check("a listener closed is no longer found", port_listener_owned_by(me, p4), false);

    std::printf("a child process, as the launcher's gateway\n");
    int ready[2], done[2];
    if (pipe(ready) != 0 || pipe(done) != 0) return 2;
    const pid_t child = fork();
    if (child == 0) {
        int fd = -1;
        int port = listen_on(AF_INET, &fd);
        (void)!write(ready[1], &port, sizeof(port));
        char c;
        (void)!read(done[0], &c, 1);  // holds the port until the parent has looked
        _exit(0);
    }
    int port = -1;
    if (read(ready[0], &port, sizeof(port)) != static_cast<ssize_t>(sizeof(port))) return 2;
    std::printf("  (the child listens on 127.0.0.1:%d)\n", port);
    check("the child's listener is found under the child's id", port_listener_owned_by(static_cast<uint32_t>(child), port),
          true);
    check("  and not under the parent's", port_listener_owned_by(me, port), false);
    (void)!write(done[1], "x", 1);
    waitpid(child, nullptr, 0);
    check("once the child has ended, not found", port_listener_owned_by(static_cast<uint32_t>(child), port), false);

    std::printf(failed ? "%d checks failed\n" : "all checks passed\n", failed);
    return failed ? 1 : 0;
}
