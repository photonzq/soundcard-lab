// Announcing the gateway on the network by multicast DNS and DNS service discovery (notes/framework/framework_plan.md,
// Section 112; interfaces.md, Section 8.9): the pages' service, _http._tcp, registered with the system's own
// responder, the DNS Client on Windows (DnsServiceRegister, announce_win.cpp) and Avahi on Linux (libavahi-client,
// announce_linux.cpp), each loaded when the gateway starts, so that a computer without it still runs the gateway,
// unannounced. The system's responder answers for the computer's own name, HOST.local, so that http://HOST.local:PORT/
// opens the page. On by default; --no-mdns switches it off and --mdns-name sets the instance name. Every outcome is a
// console line that begins with "mDNS:".
#pragma once

#include <functional>
#include <string>
#include <utility>
#include <vector>

// The service type announced: the pages and the REST routes, over HTTP (RFC 6763, Section 7; LXI Device
// Specification 1.6.2, Section 10.4.3, p. 69).
constexpr const char* kAnnounceServiceType = "_http._tcp";

// The longest instance name, in bytes of UTF-8 (RFC 6763, Section 4.1.1).
constexpr size_t kAnnounceNameMax = 63;

// The text cut to at most max bytes, never inside a UTF-8 character.
std::string announce_cut_utf8(const std::string& s, size_t max);

// The instance name by default: "soundcardlab on HOST", cut to kAnnounceNameMax bytes; "soundcardlab" without a host.
std::string announce_default_name(const std::string& host_label);

// Why a name given by --mdns-name is not taken, or empty text when it is: an instance name is UTF-8 of at most 63
// bytes without control characters (RFC 6763, Section 4.1.1); the gateway also takes no dot or backslash, which a
// name ending in ._http._tcp.local would have to escape.
std::string announce_name_problem(const std::string& name);

// What the gateway's --host and --no-mdns ask for: whether to announce; the console's reason when not; and the one
// address to announce on (empty: every interface). A gateway on this computer only (--local-only, 127.0.0.1,
// localhost, ::1) is not announced, since nothing outside the computer reaches it.
struct AnnouncePlan {
    bool announce = false;
    std::string why_not;
    std::string address;
};
AnnouncePlan announce_plan(const std::string& host, bool no_mdns);

// The TXT entries of _http._tcp: txtvers=1 and path=/ (LXI Device Specification 1.6.2, Section 10.4.3, p. 69).
std::vector<std::pair<std::string, std::string>> announce_txt();

// The instance's label from a full service instance name such as "NAME._http._tcp.local" (the suffix compared without
// regard to case); the text as it is when it has no such suffix.
std::string announce_instance_label(const std::string& full);

// The console lines (without the gateway's time stamp).
std::string announce_line_start(const std::string& name, const std::string& responder, const std::string& host_label,
                                int port);
std::string announce_line_done(const std::string& name);
std::string announce_line_renamed(const std::string& wanted, const std::string& got);
std::string announce_line_failed(const std::string& reason);

// The computer's own host name, the label before .local: Windows's DNS host name, Linux's gethostname; empty when the
// system does not give it.
std::string announce_host_label();

// A console line from the announcement, called from the responder's thread.
typedef std::function<void(const std::string&)> AnnounceLog;

// What the gateway announces.
struct AnnounceRequest {
    std::string name;        // the instance name, taken by announce_name_problem
    std::string host_label;  // the computer's own name, for the console's address
    int port = 0;            // the gateway's port
    std::string address;     // the one address it listens on, or empty for every interface (AnnouncePlan)
};

// Registers the service with the system's responder; the outcome reaches log later, from the responder's thread: the
// start line at once, then the name announced, a new name when the one asked for is taken, or why it failed. False,
// with the reason in *why, when it cannot be started at all (no responder interface on this system); nothing is
// logged then.
bool announce_start(const AnnounceRequest& request, AnnounceLog log, std::string* why);

// Withdraws the service (the responder sends its goodbye) and waits a little for the responder to confirm; nothing
// without a registration.
void announce_stop();

#if defined(__ANDROID__)
// Android (announce_android.cpp; framework_plan.md, Section 159.37): the app registers the service with NsdManager.
// The request standing: the instance name, cut to capacity - 1 bytes of UTF-8 and zero-terminated, and the port as the
// return value; 0 while there is none (before announce_start, after announce_stop, or a gateway not started by the
// app, which sets SCM_APP_ANNOUNCES=1).
int announce_android_request(char* name, int capacity);
// The registration's outcome, written as the console line the other systems write: kAnnounceAndroidDone with the name
// Android announced (got; another than the one asked for when that was taken), or kAnnounceAndroidFailed with the
// reason. Nothing once announce_stop has withdrawn the request.
constexpr int kAnnounceAndroidDone = 1;
constexpr int kAnnounceAndroidFailed = 2;
void announce_android_outcome(int kind, const char* got, const char* reason);
#endif
