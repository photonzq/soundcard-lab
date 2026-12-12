#include "server.h"

#include <condition_variable>
#include <cstdio>
#include <cstring>
#include <deque>
#include <mutex>
#include <thread>

#include "civetweb.h"
#include "gw.h"

const char* const kViewNames[V_COUNT] = {"scope",   "spectrum", "spectrogram", "out_scope",   "out_spectrum",
                                         "lockin",  "fra",      "meters",      "impedance",   "filter",
                                         "calibration", "persist", "sweep", "readout", "histogram"};

static const size_t kSendQueue = 64;  // messages waiting for one page, about two seconds of its traces

struct OutMsg {
    std::string data;
    bool binary;
    int latest;  // the view whose newest frame this is (a newer one takes its place in the queue), or -1
};

struct Page {
    int id;
    mg_connection* conn;
    unsigned views;
    std::mutex mu;
    std::condition_variable cv;
    std::deque<OutMsg> queue;
    bool closing;
    unsigned dropped;   // messages not queued because the queue was full
    unsigned replaced;  // frames replaced in the queue by a newer frame of their view before they went out
    std::thread writer;
    std::string partial;  // a text message arriving in several frames
};

static mg_context* g_ctx = nullptr;
static std::string g_web_dir;
static std::mutex g_pages_mu;  // guards g_pages and every page's views
static std::vector<Page*> g_pages;
static int g_next_page = 1;

struct Route {
    std::string pattern;
    RouteHandler handler;
};
static std::vector<Route> g_routes;

const std::string& web_dir() { return g_web_dir; }

void server_route(const char* pattern, RouteHandler handler) { g_routes.push_back(Route{pattern, handler}); }

// ---- pages ------------------------------------------------------------------------------------------------------------

static void writer_loop(Page* p) {
    for (;;) {
        OutMsg m;
        {
            std::unique_lock<std::mutex> lock(p->mu);
            p->cv.wait(lock, [p] { return p->closing || !p->queue.empty(); });
            if (p->closing) return;
            m = std::move(p->queue.front());
            p->queue.pop_front();
        }
        int r = mg_websocket_write(p->conn, m.binary ? MG_WEBSOCKET_OPCODE_BINARY : MG_WEBSOCKET_OPCODE_TEXT,
                                   m.data.data(), m.data.size());
        if (r <= 0) {  // the connection is gone; its close handler stops this thread
            std::lock_guard<std::mutex> lock(p->mu);
            p->closing = true;
            p->queue.clear();
            return;
        }
    }
}

// A frame of a view that shows only its newest (`latest` >= 0) takes the place of one of the same view still waiting
// in the page's queue, so that a slow connection gets the newest trace or picture next rather than a backlog of old
// ones; every other message waits its turn.
static void put(Page* p, const std::string& data, bool binary, int latest = -1) {
    std::lock_guard<std::mutex> lock(p->mu);
    if (p->closing) return;
    if (latest >= 0) {
        for (OutMsg& m : p->queue) {
            if (m.latest == latest) {
                m.data = data;
                ++p->replaced;
                return;
            }
        }
    }
    if (p->queue.size() >= kSendQueue) {
        ++p->dropped;
        return;
    }
    p->queue.push_back(OutMsg{data, binary, latest});
    p->cv.notify_one();
}

void send_all(const std::string& data, bool binary) {
    std::lock_guard<std::mutex> lock(g_pages_mu);
    for (Page* p : g_pages) put(p, data, binary);
}

void send_view(int view, const std::string& data, bool binary) {
    std::lock_guard<std::mutex> lock(g_pages_mu);
    for (Page* p : g_pages)
        if (p->views >> view & 1u) put(p, data, binary);
}

void send_page(int page, const std::string& data, bool binary) {
    std::lock_guard<std::mutex> lock(g_pages_mu);
    for (Page* p : g_pages)
        if (p->id == page) put(p, data, binary);
}

void send_view_latest(int view, const std::string& data) {
    std::lock_guard<std::mutex> lock(g_pages_mu);
    for (Page* p : g_pages)
        if (p->views >> view & 1u) put(p, data, true, view);
}

void send_page_latest(int page, int view, const std::string& data) {
    std::lock_guard<std::mutex> lock(g_pages_mu);
    for (Page* p : g_pages)
        if (p->id == page) put(p, data, true, view);
}

int page_count() {
    std::lock_guard<std::mutex> lock(g_pages_mu);
    return static_cast<int>(g_pages.size());
}

bool view_wanted(int view) {
    std::lock_guard<std::mutex> lock(g_pages_mu);
    for (Page* p : g_pages)
        if (p->views >> view & 1u) return true;
    return false;
}

std::vector<int> pages_with(int view) {
    std::lock_guard<std::mutex> lock(g_pages_mu);
    std::vector<int> out;
    for (Page* p : g_pages)
        if (p->views >> view & 1u) out.push_back(p->id);
    return out;
}

std::vector<int> page_ids() {
    std::lock_guard<std::mutex> lock(g_pages_mu);
    std::vector<int> out;
    for (Page* p : g_pages) out.push_back(p->id);
    return out;
}

unsigned page_views(int page) {
    std::lock_guard<std::mutex> lock(g_pages_mu);
    for (Page* p : g_pages)
        if (p->id == page) return p->views;
    return 0;
}

void set_page_views(int page, unsigned views) {
    std::lock_guard<std::mutex> lock(g_pages_mu);
    for (Page* p : g_pages)
        if (p->id == page) p->views = views;
}

bool page_open(int page) {
    std::lock_guard<std::mutex> lock(g_pages_mu);
    for (Page* p : g_pages)
        if (p->id == page) return true;
    return false;
}

// ---- the WebSocket ----------------------------------------------------------------------------------------------------

static int ws_connect(const mg_connection*, void*) { return 0; }  // accept

static void ws_ready(mg_connection* conn, void*) {
    Page* p = new Page();
    p->conn = conn;
    p->views = kDefaultViews;  // the lock-in and generator pages ask for their views
    p->closing = false;
    p->dropped = 0;
    p->replaced = 0;
    {
        std::lock_guard<std::mutex> lock(g_pages_mu);
        p->id = g_next_page++;
        // The page's number first (interfaces.md, Section 8): queued before the page joins the pages, so that no state
        // message or trace sent meanwhile can come before it.
        put(p, gw_page_id_message(p->id), false);
        g_pages.push_back(p);
    }
    mg_set_user_connection_data(conn, p);
    p->writer = std::thread(writer_loop, p);
    gw_page_opened(p->id);
}

static int ws_data(mg_connection* conn, int bits, char* data, size_t len, void*) {
    Page* p = static_cast<Page*>(mg_get_user_connection_data(conn));
    if (p == nullptr) return 0;
    const int opcode = bits & 0x0F;
    const bool fin = (bits & 0x80) != 0;
    if (opcode == MG_WEBSOCKET_OPCODE_CONNECTION_CLOSE) return 0;
    if (opcode == MG_WEBSOCKET_OPCODE_TEXT || opcode == MG_WEBSOCKET_OPCODE_CONTINUATION) {
        p->partial.append(data, len);
        if (p->partial.size() > (1u << 16)) {  // longer than any page message (the Python gateway's limit)
            p->partial.clear();
            return 1;
        }
        if (fin) {
            std::string text;
            text.swap(p->partial);
            gw_page_message(p->id, text.data(), text.size());
        }
    }
    return 1;
}

static void ws_close(const mg_connection* conn, void*) {
    Page* p = static_cast<Page*>(mg_get_user_connection_data(conn));
    if (p == nullptr) return;
    {
        std::lock_guard<std::mutex> lock(g_pages_mu);
        for (size_t i = 0; i < g_pages.size(); ++i)
            if (g_pages[i] == p) {
                g_pages.erase(g_pages.begin() + static_cast<long>(i));
                break;
            }
    }
    {
        std::lock_guard<std::mutex> lock(p->mu);
        p->closing = true;
        p->queue.clear();
        p->cv.notify_one();
    }
    if (p->writer.joinable()) p->writer.join();
    gw_page_closed(p->id);
    delete p;
}

// ---- HTTP helpers -----------------------------------------------------------------------------------------------------

const char* mime_type(const std::string& path) {
    size_t dot = path.rfind('.');
    std::string ext = dot == std::string::npos ? "" : path.substr(dot + 1);
    if (ext == "html") return "text/html; charset=utf-8";
    if (ext == "js") return "text/javascript; charset=utf-8";
    if (ext == "css") return "text/css; charset=utf-8";
    if (ext == "json") return "application/json";
    if (ext == "svg") return "image/svg+xml";
    if (ext == "png") return "image/png";
    if (ext == "csv") return "text/csv; charset=utf-8";
    if (ext == "md") return "text/markdown; charset=utf-8";
    if (ext == "txt") return "text/plain; charset=utf-8";
    if (ext == "woff2") return "font/woff2";
    if (ext == "ttf") return "font/ttf";
    if (ext == "wav") return "audio/wav";
    if (ext == "zip") return "application/zip";
    return "application/octet-stream";
}

void http_send(mg_connection* conn, int status, const char* content_type, const std::string& body,
               const char* extra_headers) {
    const char* reason = status == 200 ? "OK" : status == 204 ? "No Content" : status == 404 ? "Not Found" :
                         status == 400 ? "Bad Request" : status == 405 ? "Method Not Allowed" :
                         status == 409 ? "Conflict" : status == 415 ? "Unsupported Media Type" :
                         status == 500 ? "Internal Server Error" : status == 501 ? "Not Implemented" :
                         status == 503 ? "Service Unavailable" : "Error";
    mg_printf(conn, "HTTP/1.1 %d %s\r\nContent-Type: %s\r\nContent-Length: %llu\r\nConnection: close\r\n%s\r\n", status,
              reason, content_type, static_cast<unsigned long long>(body.size()), extra_headers ? extra_headers : "");
    if (!body.empty()) mg_write(conn, body.data(), body.size());
}

void http_not_found(mg_connection* conn) { http_send(conn, 404, "text/plain", "404: Not Found"); }

void http_send_file(mg_connection* conn, const std::string& path, const char* extra_headers) {
    FILE* f = std::fopen(path.c_str(), "rb");
    if (f == nullptr) {
        http_not_found(conn);
        return;
    }
    std::string body;
    char buf[65536];
    size_t n;
    while ((n = std::fread(buf, 1, sizeof(buf), f)) > 0) body.append(buf, n);
    std::fclose(f);
    http_send(conn, 200, mime_type(path), body, extra_headers);
}

std::string http_body(mg_connection* conn) {
    std::string body;
    char buf[8192];
    int n;
    while ((n = mg_read(conn, buf, sizeof(buf))) > 0) body.append(buf, static_cast<size_t>(n));
    return body;
}

std::string http_query(mg_connection* conn, const char* name) {
    const mg_request_info* ri = mg_get_request_info(conn);
    if (ri == nullptr || ri->query_string == nullptr) return "";
    char value[1024];
    int n = mg_get_var(ri->query_string, std::strlen(ri->query_string), name, value, sizeof(value));
    return n >= 0 ? std::string(value, static_cast<size_t>(n)) : std::string();
}

// The page files (no-store, as the Python gateway serves them, so that an edited page is never shown from a cache).
// The fonts in fonts/ (interfaces.md, Section 9) change only with a new release of the pages: a day's cache, so that
// a page loaded on a system without the Windows fonts does not fetch them again each time.
static int static_handler(mg_connection* conn, void*) {
    const mg_request_info* ri = mg_get_request_info(conn);
    std::string uri = ri->local_uri ? ri->local_uri : "";
    std::string rel = uri.substr(std::strlen("/static/"));
    if (rel.empty() || rel.find("..") != std::string::npos || rel.find('\\') != std::string::npos) {
        http_not_found(conn);
        return 404;
    }
    const bool is_font = rel.compare(0, 6, "fonts/") == 0;
    http_send_file(conn, g_web_dir + "/" + rel,
                   is_font ? "Cache-Control: max-age=86400\r\n" : "Cache-Control: no-store\r\n");
    return 200;
}

// An HTTP route answers its own request: a reply it stores for the state is tagged as the route's, which no page shows
// (reply.h, kGwRouteOrigin; interfaces.md, Section 8.3).
static int route_dispatch(mg_connection* conn, void* cbdata) {
    RouteHandler h = reinterpret_cast<RouteHandler>(cbdata);
    GwOrigin origin(kGwRouteOrigin);
    return h(conn, nullptr);
}

bool server_start(const char* host, int port, const char* dir, char* err, size_t errlen) {
    g_web_dir = dir;
    mg_init_library(0);
    char ports[96];
    std::snprintf(ports, sizeof(ports), "%s:%d", host, port);
    const char* options[] = {"listening_ports",
                             ports,
                             "num_threads",
                             "64",
                             "enable_websocket_ping_pong",
                             "yes",
                             "websocket_timeout_ms",
                             "10000",
                             "request_timeout_ms",
                             "30000",
                             "tcp_nodelay",  // a small message is sent at once, not after the last one's ACK
                             "1",
                             nullptr};
    mg_callbacks callbacks;
    std::memset(&callbacks, 0, sizeof(callbacks));
    g_ctx = mg_start(&callbacks, nullptr, options);
    if (g_ctx == nullptr) {
        std::snprintf(err, errlen, "the server could not listen on %s", ports);
        return false;
    }
    mg_set_request_handler(g_ctx, "/static/", static_handler, nullptr);
    for (const Route& r : g_routes)
        mg_set_request_handler(g_ctx, r.pattern.c_str(), route_dispatch, reinterpret_cast<void*>(r.handler));
    mg_set_websocket_handler(g_ctx, "/ws$", ws_connect, ws_ready, ws_data, ws_close, nullptr);
    return true;
}

void server_stop() {
    if (g_ctx != nullptr) mg_stop(g_ctx);
    g_ctx = nullptr;
    mg_exit_library();
}
