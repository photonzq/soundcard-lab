// The gateway's HTTP and WebSocket server (CivetWeb): the pages and their files, the routes of the services, and one
// WebSocket per open page (notes/framework/interfaces.md, Sections 8 and 9).
//
// Each page has a queue of messages and a thread of its own that writes them, so that the gateway puts a message in
// the queue and never waits for a page that does not read (a frozen tab). The queue keeps only the newest of the
// messages a page needs no more of, drops time series oldest first beyond a budget of bytes, never drops replies and
// results, and closes a page that falls behind (interfaces.md, Section 8.11). Pages are named by a number, never by a
// pointer, so that a page that closes leaves nothing dangling in the gateway's state.
#pragma once

#include <cstdint>
#include <memory>
#include <string>
#include <utility>
#include <vector>

struct mg_connection;

// The views a page can show (gateway.py, VIEWS), as bits of a mask. V_READOUT is the main page's measurements every
// 0.2 s (the message readout): on by default, so that a connection that never says otherwise keeps it, and asked
// off by the pages that do not show it (performance_review.md).
enum View {
    V_SCOPE = 0, V_SPECTRUM, V_SPECTROGRAM, V_OUT_SCOPE, V_OUT_SPECTRUM, V_LOCKIN, V_FRA, V_METERS, V_IMPEDANCE,
    V_FILTER, V_CALIBRATION, V_PERSIST, V_SWEEP, V_READOUT, V_HISTOGRAM, V_XY_PERSIST, V_ZOOM, V_CORRELATION, V_COUNT
};
extern const char* const kViewNames[V_COUNT];
constexpr unsigned kDefaultViews = (1u << V_SCOPE) | (1u << V_SPECTRUM) | (1u << V_SPECTROGRAM) | (1u << V_READOUT);

// Listens on host and port, with IPv6 added by ipv6 (--ipv6; listen_address.h gives the addresses each pair takes).
// False with err when host and ipv6 do not go together or CivetWeb cannot listen; err then holds CivetWeb's reason.
bool server_start(const char* host, int port, const char* web_dir, char* err, size_t errlen, bool ipv6 = false);
// The port searched upward (--port-tries; framework_plan.md, Section 148): listens on the first of `tries` ports from
// `port` that is free, *taken getting it. A port that another socket holds moves the search on, with "PORT: REASON"
// added to *skipped; any other refusal ends it as server_start does, since every port would be refused alike. With
// every port of the range taken, false with err naming the range and --port. One try is server_start's behaviour.
bool server_start_search(const char* host, int port, int tries, const char* web_dir, char* err, size_t errlen,
                         bool ipv6, int* taken, std::vector<std::string>* skipped);
// The system's error number in CivetWeb's reason for not listening, "cannot bind to [IPv6 ]ADDRESS: NUMBER (TEXT)",
// or -1 when the reason is not a refused bind.
long server_bind_error(const std::string& reason);
// Whether a bind's error number means a port another socket holds: EADDRINUSE on Linux; WSAEADDRINUSE on Windows,
// and WSAEACCES, which Windows gives for a port another socket holds exclusively or the system keeps for itself.
bool server_port_taken(long error);
// The age limit of the time series in each page's queue (--series-age, interfaces.md, Section 8.11): seconds, 0 for
// none; for the pages that connect after the call.
void server_set_series_age(double seconds);
// The bytes a connection's socket may hold unsent in the kernel (--tcp-unsent; CivetWeb's local option
// tcp_notsent_lowat), 0 for the system's own; before server_start.
void server_set_tcp_unsent(int bytes);
void server_stop();
const std::string& web_dir();

// Messages to pages: to every page, to the pages that show a view, or to one page.
void send_all(const std::string& data, bool binary);
void send_view(int view, const std::string& data, bool binary);
void send_page(int page, const std::string& data, bool binary);
// The newest binary frame of a view that shows only its newest (scope, spectrum, persistence, output trace and
// spectrum): it takes the place of a frame of the same view still waiting in a page's queue (interfaces.md, Section 8).
void send_view_latest(int view, const std::string& data);
void send_page_latest(int page, int view, const std::string& data);

int page_count();  // the pages with a connection; the remote page is not counted
bool view_wanted(int view);  // some open page shows the view, the remote page included
std::vector<int> pages_with(int view);
std::vector<int> page_ids();  // the remote page included, once it is made
unsigned page_views(int page);  // 0 for a page that is not open
void set_page_views(int page, unsigned views);
bool page_open(int page);

// ---- the remote page (framework_plan.md, Section 50.9; interfaces.md, Section 39) ------------------------------------
// One page without a connection, through which programs control the instrument over the REST routes (remote.cpp). It
// is made at the first call of remote_page and kept until the gateway ends; it has views as a page has, none at first,
// and no writer or queue. Every message the gateway would queue for it is kept instead as the newest under its name: a
// binary message under the name of its kind (Section 8's header: "scope", "spectrum", "spectrogram", "lockin_stream",
// "out_scope", "out_spectrum", "persist", "histogram", "xy_persist", "zoom", "zoom_rows"), a text message under its
// "type"; the state
// message is not kept. Each name counts the messages it has received: the message's sequence number, from 1. Text
// messages sent to the remote page alone are also numbered in a list of their own, so that a request can collect those
// sent while it was handled.
int remote_page();     // its number; made at the first call
int remote_page_id();  // its number, 0 while it is not made
struct RemoteMessage {
    std::shared_ptr<const std::string> data;
    bool binary = false;
    uint64_t seq = 0;
    int64_t first_index = -1, end_index = -1;  // the engine's input span of a scope trace or a spectrum; -1: none
};
// The newest message under name whose sequence number is above `after`, waiting up to wait_s seconds for one (the
// caller holds no lock); false when none came.
bool remote_latest(const std::string& name, uint64_t after, double wait_s, RemoteMessage* out);
// Every name with its newest sequence number.
std::vector<std::pair<std::string, uint64_t>> remote_sequences();
// The number of the last text message sent to the remote page alone, and the texts of those after a number.
uint64_t remote_direct_mark();
std::vector<std::shared_ptr<const std::string>> remote_direct_since(uint64_t mark);
// The name a message is kept under: the kind's name for a binary message, the "type" of a text message; "" for none.
std::string remote_name_of(const std::string& data, bool binary);

// A route of a service: a CivetWeb request handler for URIs that match the pattern (CivetWeb's syntax: "/files$" for
// the path alone, "/api/" for a prefix). Register before server_start.
typedef int (*RouteHandler)(mg_connection* conn, void* cbdata);
void server_route(const char* pattern, RouteHandler handler);

// Helpers for route handlers.
void http_send(mg_connection* conn, int status, const char* content_type, const std::string& body,
               const char* extra_headers = nullptr);
void http_send_file(mg_connection* conn, const std::string& path, const char* extra_headers = nullptr);
// A file of the data folder as a download, streamed, with HEAD, Last-Modified, an entity tag and one byte range (206,
// 416): the gateway's own, since its CivetWeb is built without file access (server.cpp). Returns the status it sent.
int http_send_download(mg_connection* conn, const std::string& path, const char* content_type,
                       const char* extra_headers = nullptr);
void http_not_found(mg_connection* conn);
std::string http_body(mg_connection* conn);  // the request's body (POST)
std::string http_query(mg_connection* conn, const char* name);  // a query parameter, "" if absent
const char* mime_type(const std::string& path);
