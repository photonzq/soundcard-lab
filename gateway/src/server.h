// The gateway's HTTP and WebSocket server (CivetWeb): the pages and their files, the routes of the services, and one
// WebSocket per open page (notes/framework/interfaces.md, Sections 8 and 9).
//
// Each page has a queue of messages and a thread of its own that writes them, so that the gateway puts a message in
// the queue and never waits for a page that does not read (a frozen tab). The queue keeps only the newest of the
// messages a page needs no more of, drops time series oldest first beyond a budget of bytes, never drops replies and
// results, and closes a page that falls behind (interfaces.md, Section 8.11). Pages are named by a number, never by a
// pointer, so that a page that closes leaves nothing dangling in the gateway's state.
#pragma once

#include <string>
#include <vector>

struct mg_connection;

// The views a page can show (gateway.py, VIEWS), as bits of a mask. V_READOUT is the main page's measurements every
// 0.2 s (the message readout): on by default, so that a connection that never says otherwise keeps it, and asked
// off by the pages that do not show it (performance_review.md).
enum View {
    V_SCOPE = 0, V_SPECTRUM, V_SPECTROGRAM, V_OUT_SCOPE, V_OUT_SPECTRUM, V_LOCKIN, V_FRA, V_METERS, V_IMPEDANCE,
    V_FILTER, V_CALIBRATION, V_PERSIST, V_SWEEP, V_READOUT, V_HISTOGRAM, V_XY_PERSIST, V_COUNT
};
extern const char* const kViewNames[V_COUNT];
constexpr unsigned kDefaultViews = (1u << V_SCOPE) | (1u << V_SPECTRUM) | (1u << V_SPECTROGRAM) | (1u << V_READOUT);

// Listens on host and port, with IPv6 added by ipv6 (--ipv6; listen_address.h gives the addresses each pair takes).
// False with err when host and ipv6 do not go together or CivetWeb cannot listen; err then holds CivetWeb's reason.
bool server_start(const char* host, int port, const char* web_dir, char* err, size_t errlen, bool ipv6 = false);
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

int page_count();
bool view_wanted(int view);  // some open page shows the view
std::vector<int> pages_with(int view);
std::vector<int> page_ids();
unsigned page_views(int page);  // 0 for a page that is not open
void set_page_views(int page, unsigned views);
bool page_open(int page);

// A route of a service: a CivetWeb request handler for URIs that match the pattern (CivetWeb's syntax: "/files$" for
// the path alone, "/api/" for a prefix). Register before server_start.
typedef int (*RouteHandler)(mg_connection* conn, void* cbdata);
void server_route(const char* pattern, RouteHandler handler);

// Helpers for route handlers.
void http_send(mg_connection* conn, int status, const char* content_type, const std::string& body,
               const char* extra_headers = nullptr);
void http_send_file(mg_connection* conn, const std::string& path, const char* extra_headers = nullptr);
void http_not_found(mg_connection* conn);
std::string http_body(mg_connection* conn);  // the request's body (POST)
std::string http_query(mg_connection* conn, const char* name);  // a query parameter, "" if absent
const char* mime_type(const std::string& path);
