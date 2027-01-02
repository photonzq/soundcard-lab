#include "server.h"

#include <algorithm>
#include <cerrno>
#include <chrono>
#include <cmath>
#include <condition_variable>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <ctime>
#include <deque>
#include <limits>
#include <map>
#include <mutex>
#include <thread>

#include "civetweb.h"
#include "gw.h"
#include "listen_address.h"
#include "page_gzip.h"

#ifdef _WIN32
#include <windows.h>
#else
#include <sys/stat.h>
#endif

const char* const kViewNames[V_COUNT] = {"scope",   "spectrum", "spectrogram", "out_scope",   "out_spectrum",
                                         "lockin",  "fra",      "meters",      "impedance",   "filter",
                                         "calibration", "persist", "sweep", "readout", "histogram", "xy_persist",
                                         "zoom", "correlation"};

const char* const kSeriesNames[SERIES_COUNT] = {"spectrogram", "lockin_stream", "meters", "zoom_rows"};

static const double kInf = std::numeric_limits<double>::infinity();
static const double kReportPeriod = 1.0;  // at most one report of dropped messages a second to a page
static const uint32_t KIND_SPECTROGRAM = 3;  // the binary messages' kind of spectrogram rows (interfaces.md, Section 8)
static const uint16_t kCloseFellBehind = 4000;  // the close code of a page given up (Section 8.11; RFC 6455's private range)

// ---- a page's queue (interfaces.md, Section 8.11) ---------------------------------------------------------------------
// Pure: the functions take the time as an argument and touch nothing but the queue, so that the check program
// (checks/queue_check.cpp) drives them with a clock of its own. The server keeps one queue per page under the page's lock.

static size_t bytes_of(const SendMsg& m) { return m.data ? m.data->size() : 0; }

static void count_in(SendQueue* q, const SendMsg& m) {
    (m.cls == SEND_NEWEST ? q->newest_bytes : q->backlog_bytes) += bytes_of(m);
}

static void count_out(SendQueue* q, const SendMsg& m) {
    size_t& b = m.cls == SEND_NEWEST ? q->newest_bytes : q->backlog_bytes;
    b -= std::min(b, bytes_of(m));
}

void sq_init(SendQueue* q, double now, size_t budget) {
    q->line.clear();
    q->series.clear();
    q->rows.clear();
    for (int k = 0; k < V_COUNT; ++k) {
        q->held[k] = SendMsg{nullptr, true, SEND_NEWEST, k, 0.0};
        q->next_at[k] = 0.0;
    }
    q->rows_next_at = 0.0;
    q->rate = 0.0;
    q->budget = budget;
    q->max_age = 0.0;
    q->newest_bytes = q->backlog_bytes = 0;
    q->series_turn = false;
    // A new connection's first rows follow a pause: a page that connects again may hold rows from before it
    // (framework_plan.md, Section 186.6, the way G2), so they carry the break flag.
    q->rows_gap = true;
    q->over_since = -1.0;
    q->writing_since = -1.0;
    q->stalled = STALL_NONE;
    for (int s = 0; s < SERIES_COUNT; ++s) q->dropped[s] = q->dropped_bytes[s] = 0;
    q->dropped_total = q->replaced = 0;
    q->period_start = now;
    q->report_at = -kInf;
}

void sq_clear(SendQueue* q) {
    q->line.clear();
    q->series.clear();
    q->rows.clear();
    for (int k = 0; k < V_COUNT; ++k) q->held[k].data.reset();
    q->newest_bytes = q->backlog_bytes = 0;
    q->over_since = -1.0;
}

size_t sq_waiting(const SendQueue* q) {
    size_t n = q->line.size() + q->series.size() + q->rows.size();
    for (int k = 0; k < V_COUNT; ++k) n += q->held[k].data ? 1 : 0;
    return n;
}

void sq_set_max_age(SendQueue* q, double seconds) { q->max_age = seconds > 0.0 ? seconds : 0.0; }

void sq_rows_again(SendQueue* q) { q->rows_gap = true; }

void sq_set_rate(SendQueue* q, double frames_per_s) {
    q->rate = frames_per_s > 0.0 ? frames_per_s : 0.0;
    // what the old rate held goes at the next service, and the new rate counts from the next frame
    for (int k = 0; k < V_COUNT; ++k) q->next_at[k] = 0.0;
    q->rows_next_at = 0.0;
}

// A newest-only message takes the place of the waiting one of its key, in that one's place in the line, so that a slow
// page gets the newest next rather than after everything queued since (a newer one that went to the end each time
// could wait behind the other messages for ever); otherwise it joins the line's end.
static void enter_line(SendQueue* q, SendMsg m) {
    for (SendMsg& w : q->line) {
        if (w.cls == SEND_NEWEST && w.key == m.key) {
            count_out(q, w);
            count_in(q, m);
            w = std::move(m);
            ++q->replaced;
            return;
        }
    }
    count_in(q, m);
    q->line.push_back(std::move(m));
}

// A spectrogram message's layout (interfaces.md, Section 8): kind 3, the bins at byte 8, the flags at byte 12, the rows
// at byte 32, the rows' flags from byte 56 padded to a multiple of 4, then rows x bins levels, 16-bit integers of
// 0.01 dB with the flag kBinSgramCentiDb and 32-bit floats without it; false for anything else. Two messages of the
// two forms differ in their flags and are never joined (spectrogram_joinable).
static bool sgram_layout(const std::string& s, uint32_t* rows, size_t* data_at) {
    if (s.size() < 56) return false;
    uint32_t kind, bins, flags, n;
    std::memcpy(&kind, s.data(), 4);
    std::memcpy(&bins, s.data() + 8, 4);
    std::memcpy(&flags, s.data() + 12, 4);
    std::memcpy(&n, s.data() + 32, 4);
    if (kind != KIND_SPECTROGRAM || n > s.size() || bins > s.size()) return false;
    const size_t at = 56 + size_t{n} + (4 - n % 4) % 4, size = (flags & kBinSgramCentiDb) ? 2 : 4;
    if (s.size() != at + size_t{n} * bins * size) return false;
    *rows = n;
    *data_at = at;
    return true;
}

bool spectrogram_joinable(const std::string& a, const std::string& b) {
    uint32_t ra, rb;
    size_t da, db;
    if (!sgram_layout(a, &ra, &da) || !sgram_layout(b, &rb, &db)) return false;
    // channels, bins, flags, x0 and the bin width; then the input channel and the row interval
    return std::memcmp(a.data() + 4, b.data() + 4, 28) == 0 && std::memcmp(a.data() + 36, b.data() + 36, 12) == 0;
}

std::string spectrogram_join(const SendMsg* parts, size_t n) {
    std::vector<uint32_t> rows(n);
    std::vector<size_t> at(n);
    uint32_t total = 0;
    for (size_t i = 0; i < n; ++i) {
        if (!sgram_layout(*parts[i].data, &rows[i], &at[i])) return std::string();  // the callers join joinable ones
        total += rows[i];
    }
    const std::string& first = *parts[0].data;
    std::string out(first.data(), 32);
    out.append(reinterpret_cast<const char*>(&total), 4);
    out.append(first.data() + 36, 20);  // channel, row interval, the first row's time
    for (size_t i = 0; i < n; ++i) out.append(parts[i].data->data() + 56, rows[i]);
    out.append((4 - total % 4) % 4, '\0');
    for (size_t i = 0; i < n; ++i) out.append(parts[i].data->data() + at[i], parts[i].data->size() - at[i]);
    return out;
}

// The rows gathered for the page's rate, into the time series' lane as one message per run of joinable messages (a
// change of the spectrogram's settings between them starts a new one), in their order.
static void gather_rows(SendQueue* q) {
    for (const SendMsg& m : q->rows) count_out(q, m);
    const size_t n = q->rows.size();
    size_t i = 0;
    while (i < n) {
        size_t j = i + 1;
        while (j < n && spectrogram_joinable(*q->rows[i].data, *q->rows[j].data)) ++j;
        SendMsg m;
        if (j - i == 1)
            m = std::move(q->rows[i]);
        else
            m = SendMsg{std::make_shared<const std::string>(spectrogram_join(&q->rows[i], j - i)), true, SEND_SERIES,
                        SERIES_SPECTROGRAM, q->rows[i].at};  // as old as its oldest row
        count_in(q, m);
        q->series.push_back(std::move(m));
        i = j;
    }
    q->rows.clear();
}

// The frames and the rows that the page's rate held, once due.
static void release_due(SendQueue* q, double now) {
    for (int k = 0; k < V_COUNT; ++k) {
        if (!q->held[k].data || (q->rate > 0.0 && now < q->next_at[k])) continue;
        SendMsg m = std::move(q->held[k]);
        q->held[k].data.reset();
        count_out(q, m);
        enter_line(q, std::move(m));
        if (q->rate > 0.0) q->next_at[k] = now + 1.0 / q->rate;
    }
    if (!q->rows.empty() && (q->rate <= 0.0 || now >= q->rows_next_at)) {
        gather_rows(q);
        if (q->rate > 0.0) q->rows_next_at = now + 1.0 / q->rate;
    }
}

static void drop_series(SendQueue* q, const SendMsg& m) {
    const int s = m.key >= 0 && m.key < SERIES_COUNT ? m.key : SERIES_METERS;
    ++q->dropped[s];
    q->dropped_bytes[s] += bytes_of(m);
    ++q->dropped_total;
    count_out(q, m);
    if (s == SERIES_SPECTROGRAM) q->rows_gap = true;  // the page is told of the gap by the next rows' break flag
}

// Beyond the budget, the time series nearest the front of the page's line go first (the oldest waiting), then the rows
// gathered for the rate, which would go after them. Must-deliver messages count toward the backlog but are never
// dropped; newest-only messages, of which at most two per key wait (one in the line, one held), do not count.
static void trim(SendQueue* q) {
    while (q->backlog_bytes > q->budget) {
        if (!q->series.empty()) {
            drop_series(q, q->series.front());
            q->series.pop_front();
        } else if (!q->rows.empty()) {
            drop_series(q, q->rows.front());
            q->rows.erase(q->rows.begin());
        } else {
            break;
        }
    }
}

// The time series that have waited longer than the age limit, in either lane of time series (the lane and the rows
// gathered for the rate), dropped as beyond the budget: a slow page then sees gaps instead of a growing delay
// (interfaces.md, Section 8.11). The lane is in the order the messages came but for rows joined at the page's rate,
// which carry their oldest row's time, so every message is looked at.
static void drop_aged(SendQueue* q, double now) {
    if (!(q->max_age > 0.0)) return;
    const double cutoff = now - q->max_age;
    for (auto it = q->series.begin(); it != q->series.end();) {
        if (it->at < cutoff) {
            drop_series(q, *it);
            it = q->series.erase(it);
        } else {
            ++it;
        }
    }
    for (auto it = q->rows.begin(); it != q->rows.end();) {
        if (it->at < cutoff) {
            drop_series(q, *it);
            it = q->rows.erase(it);
        } else {
            ++it;
        }
    }
}

static void note_over(SendQueue* q, double now) {
    if (q->backlog_bytes > q->budget) {
        if (q->over_since < 0.0) q->over_since = now;
    } else {
        q->over_since = -1.0;
    }
}

static bool drops_pending(const SendQueue* q) {
    for (int s = 0; s < SERIES_COUNT; ++s)
        if (q->dropped[s] != 0) return true;
    return false;
}

// The report {"type":"queue", ...} of the messages dropped since the last one (interfaces.md, Section 8.11), as a
// must-deliver message at the end of the line.
static void report(SendQueue* q, double now) {
    char buf[200];
    std::string kinds;
    unsigned long long n = 0, b = 0;
    for (int s = 0; s < SERIES_COUNT; ++s) {
        if (q->dropped[s] == 0) continue;
        std::snprintf(buf, sizeof(buf), "%s\"%s\":{\"messages\":%llu,\"bytes\":%llu}", kinds.empty() ? "" : ",",
                      kSeriesNames[s], static_cast<unsigned long long>(q->dropped[s]),
                      static_cast<unsigned long long>(q->dropped_bytes[s]));
        kinds += buf;
        n += q->dropped[s];
        b += q->dropped_bytes[s];
        q->dropped[s] = q->dropped_bytes[s] = 0;
    }
    std::string t = "{\"type\":\"queue\"";
    std::snprintf(buf, sizeof(buf), ",\"dropped\":%llu,\"dropped_bytes\":%llu,\"kinds\":{", n, b);
    t += buf;
    t += kinds;
    std::snprintf(buf, sizeof(buf), "},\"waiting_bytes\":%llu,\"backlog_bytes\":%llu,\"budget_bytes\":%llu,\"seconds\":%.3f}",
                  static_cast<unsigned long long>(q->newest_bytes + q->backlog_bytes),
                  static_cast<unsigned long long>(q->backlog_bytes), static_cast<unsigned long long>(q->budget),
                  now - q->period_start);
    t += buf;
    q->report_at = now;
    q->period_start = now;
    SendMsg m{std::make_shared<const std::string>(std::move(t)), false, SEND_MUST, -1, 0.0};
    count_in(q, m);
    q->line.push_back(std::move(m));
}

static void stall(SendQueue* q, int why) {
    sq_clear(q);
    q->stalled = why;
}

static void check_stall(SendQueue* q, double now) {
    if (q->stalled != STALL_NONE) return;
    // the times compared as sq_next_due gives them, so that the writer never wakes for a check that is not yet due
    if (q->writing_since >= 0.0 && now >= q->writing_since + kStallSeconds)
        stall(q, STALL_WRITE);
    else if (q->over_since >= 0.0 && now >= q->over_since + kStallSeconds)
        stall(q, STALL_BACKLOG);
    else if (q->backlog_bytes > kHardLimitBudgets * q->budget && sq_waiting(q) > 1)
        stall(q, STALL_LIMIT);  // one message alone never closes a page: it would be sent again after the reconnection
}

void sq_service(SendQueue* q, double now) {
    if (q->stalled != STALL_NONE) return;
    release_due(q, now);
    drop_aged(q, now);
    note_over(q, now);
    if (drops_pending(q) && now >= q->report_at + kReportPeriod) report(q, now);
    check_stall(q, now);
}

bool sq_put(SendQueue* q, double now, SendMsg m) {
    if (q->stalled != STALL_NONE || !m.data) return false;
    release_due(q, now);  // what was due goes before this message
    const int key = m.key;
    if (m.cls == SEND_NEWEST) {
        const bool frame = key >= 0 && key < V_COUNT;
        if (frame && q->rate > 0.0 && now < q->next_at[key]) {
            // too early for the page's rate: it waits as the view's newest, in place of an older one held
            SendMsg& h = q->held[key];
            if (h.data) {
                count_out(q, h);
                ++q->replaced;
            }
            count_in(q, m);
            h = std::move(m);
        } else {
            enter_line(q, std::move(m));
            if (frame && q->rate > 0.0) q->next_at[key] = now + 1.0 / q->rate;
        }
    } else if (m.cls == SEND_SERIES) {
        m.at = now;  // its age counts from here
        const bool rows = key == SERIES_SPECTROGRAM && q->rate > 0.0;
        if (rows && (now < q->rows_next_at || !q->rows.empty())) {
            count_in(q, m);
            q->rows.push_back(std::move(m));  // gathered until the page's rate lets them go, as one message
        } else {
            if (rows) q->rows_next_at = now + 1.0 / q->rate;
            count_in(q, m);
            q->series.push_back(std::move(m));
        }
        trim(q);
    } else {
        count_in(q, m);
        q->line.push_back(std::move(m));
        trim(q);  // a must-deliver message counts toward the backlog: the time series make room for it
    }
    note_over(q, now);
    if (drops_pending(q) && now >= q->report_at + kReportPeriod) report(q, now);
    check_stall(q, now);
    return q->stalled == STALL_NONE;
}

bool sq_take(SendQueue* q, double now, SendMsg* out) {
    if (q->stalled != STALL_NONE) return false;
    // what has waited too long goes before the next message is chosen, and the page hears of it
    drop_aged(q, now);
    if (drops_pending(q) && now >= q->report_at + kReportPeriod) report(q, now);
    // The two lanes take turns while both have a message, so that neither a backlog of time series delays the newest
    // frames, the state and the results, nor the newest-only views use up a slow link and starve the time series.
    bool from_series;
    if (!q->line.empty() && !q->series.empty())
        from_series = q->series_turn;
    else if (!q->line.empty())
        from_series = false;
    else if (!q->series.empty())
        from_series = true;
    else
        return false;
    std::deque<SendMsg>& lane = from_series ? q->series : q->line;
    *out = std::move(lane.front());
    lane.pop_front();
    count_out(q, *out);
    q->series_turn = !from_series;
    if (out->cls == SEND_SERIES && out->key == SERIES_SPECTROGRAM && q->rows_gap) {
        uint32_t rows;
        size_t at;
        if (sgram_layout(*out->data, &rows, &at) && rows > 0) {
            // rows before these were dropped: their first row says the data before it do not follow on (Section 8)
            std::string s = *out->data;
            s[56] = static_cast<char>(s[56] | 1);
            out->data = std::make_shared<const std::string>(std::move(s));
            q->rows_gap = false;
        }
    }
    q->writing_since = now;
    note_over(q, now);
    return true;
}

void sq_progress(SendQueue* q, double now) {
    if (q->writing_since >= 0.0) q->writing_since = now;
}

void sq_wrote(SendQueue* q) { q->writing_since = -1.0; }

double sq_next_due(const SendQueue* q) {
    if (q->stalled != STALL_NONE) return -kInf;
    double t = kInf;
    for (int k = 0; k < V_COUNT; ++k)
        if (q->held[k].data) t = std::min(t, q->rate > 0.0 ? q->next_at[k] : -kInf);
    if (!q->rows.empty()) t = std::min(t, q->rate > 0.0 ? q->rows_next_at : -kInf);
    if (drops_pending(q)) t = std::min(t, q->report_at + kReportPeriod);
    if (q->over_since >= 0.0) t = std::min(t, q->over_since + kStallSeconds);
    return t;
}

size_t ws_frame_header(unsigned char* h, int opcode, size_t len) {
    h[0] = static_cast<unsigned char>(0x80u | (static_cast<unsigned>(opcode) & 0x0Fu));  // FIN, one frame per message
    if (len < 126) {
        h[1] = static_cast<unsigned char>(len);
        return 2;
    }
    if (len <= 0xFFFF) {
        h[1] = 126;
        h[2] = static_cast<unsigned char>(len >> 8);
        h[3] = static_cast<unsigned char>(len & 0xFF);
        return 4;
    }
    h[1] = 127;
    const uint64_t n = len;
    for (int i = 0; i < 8; ++i) h[2 + i] = static_cast<unsigned char>(n >> (8 * (7 - i)));
    return 10;
}

// ---- pages ------------------------------------------------------------------------------------------------------------

// Lock order: g_pages_mu before a page's mu; a page's mu may be taken inside the connection's CivetWeb lock (the
// writer's progress), and never the other way round; nobody holds g_pages_mu or a page's mu while waiting for a write.
struct Page {
    int id;
    mg_connection* conn;
    unsigned views;
    std::mutex mu;  // guards q and closing
    std::condition_variable cv;
    SendQueue q;
    bool closing;
    std::thread writer;
    std::string partial;               // a text message arriving in several frames
    std::vector<unsigned char> chunk;  // the writer's buffer: a frame's header and the first part of its payload
    bool remote = false;               // the remote page: no connection, no writer; its messages are kept (below)
};

static mg_context* g_ctx = nullptr;
static std::string g_web_dir;
static std::mutex g_pages_mu;  // guards g_pages and every page's views
static std::vector<Page*> g_pages;
static int g_next_page = 1;
static int g_remote_id = 0;  // the remote page's number, 0 until it is made (guarded by g_pages_mu)

// ---- the remote page's messages (framework_plan.md, Section 50.9) ------------------------------------------------------
// The newest message under each name, and the numbered text messages sent to the remote page alone. g_remote_mu is
// taken inside g_pages_mu (deliver) and on its own by the routes that read or wait, never the other way round.
struct RemoteEntry {
    SendData data;
    bool binary = false;
    uint64_t seq = 0;
    int64_t first_index = -1, end_index = -1;
};
static std::mutex g_remote_mu;
static std::condition_variable g_remote_cv;
static std::map<std::string, RemoteEntry> g_remote_latest;
static std::deque<std::pair<uint64_t, SendData>> g_remote_direct;
static uint64_t g_remote_direct_seq = 0;
static bool g_remote_stopping = false;  // the server stops: no route waits any longer
constexpr size_t kRemoteDirectKept = 256;  // text messages to the remote page alone kept for the requests' answers

// The binary kinds by their number in the header (interfaces.md, Section 8), as the remote page names them.
static const char* const kKindNames[] = {"",         "scope",        "spectrum", "spectrogram", "lockin_stream",
                                         "out_scope", "out_spectrum", "persist",  "histogram",   "xy_persist",
                                         "zoom",      "zoom_rows",    "correlation"};

std::string remote_name_of(const std::string& data, bool binary) {
    if (binary) {
        if (data.size() < 4) return "";
        uint32_t kind = 0;
        std::memcpy(&kind, data.data(), 4);  // little-endian, as every computer the gateway runs on
        const size_t n = sizeof(kKindNames) / sizeof(kKindNames[0]);
        return kind > 0 && kind < n ? kKindNames[kind] : "kind" + std::to_string(kind);
    }
    // the gateway's messages begin with their type, as yyjson writes them: {"type":"NAME",...
    static const char kStart[] = "{\"type\":\"";
    const size_t start = sizeof(kStart) - 1;
    if (data.compare(0, start, kStart) == 0) {
        const size_t q = data.find('"', start);
        if (q != std::string::npos) return data.substr(start, q - start);
    }
    yyjson_doc* doc = yyjson_read(data.data(), data.size(), YYJSON_READ_ALLOW_INF_AND_NAN);
    if (doc == nullptr) return "";
    yyjson_val* t = yyjson_obj_get(yyjson_doc_get_root(doc), "type");
    std::string name = yyjson_is_str(t) ? yyjson_get_str(t) : "";
    yyjson_doc_free(doc);
    return name;
}

// A message for the remote page: kept as the newest under its name, and, a text message to this page alone, also in
// the numbered list. Called by deliver with g_pages_mu held.
static void remote_keep(const SendData& data, bool binary, bool to_page_alone, int64_t first_index, int64_t end_index) {
    const std::string name = remote_name_of(*data, binary);
    if (name.empty()) return;
    std::lock_guard<std::mutex> lock(g_remote_mu);
    RemoteEntry& e = g_remote_latest[name];
    e.data = data;
    e.binary = binary;
    ++e.seq;
    e.first_index = first_index;
    e.end_index = end_index;
    if (to_page_alone && !binary) {
        g_remote_direct.emplace_back(++g_remote_direct_seq, data);
        while (g_remote_direct.size() > kRemoteDirectKept) g_remote_direct.pop_front();
    }
    g_remote_cv.notify_all();
}

int remote_page() {
    std::lock_guard<std::mutex> lock(g_pages_mu);
    if (g_remote_id > 0) return g_remote_id;
    Page* p = new Page();
    p->conn = nullptr;
    p->remote = true;
    p->views = 0;  // none at first: the gateway does no work for a program that asks for nothing
    p->closing = false;
    sq_init(&p->q, mono_seconds(), kPageBudget);  // never used; set_page_rate may touch it
    p->id = g_next_page++;
    g_pages.push_back(p);
    g_remote_id = p->id;
    return p->id;
}

int remote_page_id() {
    std::lock_guard<std::mutex> lock(g_pages_mu);
    return g_remote_id;
}

bool remote_latest(const std::string& name, uint64_t after, double wait_s, RemoteMessage* out) {
    // a wait of more than about three years is taken as that (the steady clock's nanoseconds hold 292 years)
    const double wait = std::isfinite(wait_s) && wait_s > 0.0 ? std::min(wait_s, 1e8) : 0.0;
    const auto deadline = std::chrono::steady_clock::now() +
                          std::chrono::duration_cast<std::chrono::steady_clock::duration>(std::chrono::duration<double>(wait));
    std::unique_lock<std::mutex> lock(g_remote_mu);
    for (;;) {
        const auto it = g_remote_latest.find(name);
        if (it != g_remote_latest.end() && it->second.seq > after) {
            out->data = it->second.data;
            out->binary = it->second.binary;
            out->seq = it->second.seq;
            out->first_index = it->second.first_index;
            out->end_index = it->second.end_index;
            return true;
        }
        if (g_remote_stopping || std::chrono::steady_clock::now() >= deadline) return false;
        g_remote_cv.wait_until(lock, deadline);
    }
}

std::vector<std::pair<std::string, uint64_t>> remote_sequences() {
    std::lock_guard<std::mutex> lock(g_remote_mu);
    std::vector<std::pair<std::string, uint64_t>> out;
    for (const auto& kv : g_remote_latest) out.emplace_back(kv.first, kv.second.seq);
    return out;
}

uint64_t remote_direct_mark() {
    std::lock_guard<std::mutex> lock(g_remote_mu);
    return g_remote_direct_seq;
}

std::vector<SendData> remote_direct_since(uint64_t mark) {
    std::lock_guard<std::mutex> lock(g_remote_mu);
    std::vector<SendData> out;
    for (const auto& m : g_remote_direct)
        if (m.first > mark) out.push_back(m.second);
    return out;
}

struct Route {
    std::string pattern;
    RouteHandler handler;
};
static std::vector<Route> g_routes;

const std::string& web_dir() { return g_web_dir; }

void server_route(const char* pattern, RouteHandler handler) { g_routes.push_back(Route{pattern, handler}); }

// One message as one WebSocket frame, written as CivetWeb's mg_websocket_write writes it (under the connection's lock,
// so that CivetWeb's pings go between frames), but in parts of kWriteChunk bytes, the frame's header with the first.
// A small message is then one send(): mg_websocket_write writes the header on its own, which with tcp_nodelay went as a
// packet of its own. And the progress of each part tells a slow connection from a stalled one (Section 8.11). False if
// the connection failed or CivetWeb gave up on it (request_timeout_ms without progress).
static bool page_write(Page* p, int opcode, const char* data, size_t len) {
    unsigned char* buf = p->chunk.data();
    const size_t head = ws_frame_header(buf, opcode, len);
    const size_t first = std::min(len, kWriteChunk - head);
    if (first > 0) std::memcpy(buf + head, data, first);
    mg_lock_connection(p->conn);
    bool ok = mg_write(p->conn, buf, head + first) == static_cast<int>(head + first);
    for (size_t off = first; ok && off < len;) {
        {
            std::lock_guard<std::mutex> lock(p->mu);
            sq_progress(&p->q, mono_seconds());
        }
        const size_t n = std::min(kWriteChunk, len - off);
        ok = mg_write(p->conn, data + off, n) == static_cast<int>(n);
        off += n;
    }
    mg_unlock_connection(p->conn);
    return ok;
}

// A page given up (Section 8.11): a close frame with the reason, then CivetWeb's close, which ends the connection's
// read loop at its next pass (at most websocket_timeout_ms). Only the writer does this, after its last write returned:
// nothing waits for a write while it holds a lock, so a write blocked in a stalled connection holds up nothing but
// this thread, until CivetWeb's request timeout ends it.
static void page_give_up(Page* p, int why) {
    const char* text = why == STALL_WRITE     ? "nothing went out for 5 s"
                       : why == STALL_BACKLOG ? "its backlog stayed over the budget for 5 s"
                                              : "its backlog passed the limit";
    gw_log("page %d fell behind (%s): its connection is closed, so that it connects again", p->id, text);
    std::string payload;
    payload += static_cast<char>(kCloseFellBehind >> 8);
    payload += static_cast<char>(kCloseFellBehind & 0xFF);
    payload += "the connection fell behind: ";
    payload += text;
    page_write(p, MG_WEBSOCKET_OPCODE_CONNECTION_CLOSE, payload.data(), payload.size());
    mg_close_connection(p->conn);
}

static void writer_loop(Page* p) {
    std::unique_lock<std::mutex> lock(p->mu);
    for (;;) {
        if (p->closing) return;
        const double now = mono_seconds();
        sq_service(&p->q, now);
        if (p->q.stalled != STALL_NONE) {
            const int why = p->q.stalled;
            lock.unlock();
            page_give_up(p, why);
            return;
        }
        SendMsg m;
        if (sq_take(&p->q, now, &m)) {
            lock.unlock();
            const int opcode = m.binary ? MG_WEBSOCKET_OPCODE_BINARY : MG_WEBSOCKET_OPCODE_TEXT;
            const bool ok = page_write(p, opcode, m.data->data(), m.data->size());
            m.data.reset();  // its last page frees a large frame here, outside the lock
            lock.lock();
            sq_wrote(&p->q);
            if (!ok) {
                // The connection is gone, or a frame went out in part: nothing more can be sent on it. The close
                // handler stops this thread if it runs already; otherwise CivetWeb's close ends the read loop, which
                // would else wait for the page or ping it (which waits for this connection's lock in turn).
                const bool closing = p->closing;
                p->closing = true;
                sq_clear(&p->q);
                lock.unlock();
                if (!closing) {
                    gw_log("page %d: a write failed; its connection is closed", p->id);
                    mg_close_connection(p->conn);
                }
                return;
            }
            continue;
        }
        const double due = sq_next_due(&p->q);
        if (due == kInf)
            p->cv.wait(lock);
        else if (due > now)
            p->cv.wait_for(lock, std::chrono::duration<double>(due - now));
    }
}

static void put(Page* p, double now, const SendMsg& m) {
    std::lock_guard<std::mutex> lock(p->mu);
    if (p->closing) return;
    sq_put(&p->q, now, m);
    p->cv.notify_one();
}

// A message to every page (page 0, view -1), the pages that show a view (view >= 0) or one page (page > 0). The bytes
// are shared by the pages: data when given, or else one copy of *text made for the first page that takes it. The
// remote page keeps the message instead (remote_keep), with the input span of a scope trace or a spectrum, and takes no
// state message, which a program asks for when it wants it (framework_plan.md, Section 50.9).
static void deliver(int page, int view, SendData data, const std::string* text, bool binary, int cls, int key,
                    int64_t first_index = -1, int64_t end_index = -1) {
    const double now = mono_seconds();
    std::lock_guard<std::mutex> lock(g_pages_mu);
    for (Page* p : g_pages) {
        if (page > 0 ? p->id != page : (view >= 0 && !(p->views >> view & 1u))) continue;
        if (p->remote && cls == SEND_NEWEST && key == KEY_STATE) continue;
        if (!data) data = std::make_shared<const std::string>(*text);
        if (p->remote)
            remote_keep(data, binary, page > 0, first_index, end_index);
        else
            put(p, now, SendMsg{data, binary, cls, key, 0.0});
    }
}

void send_all(const std::string& data, bool binary) { deliver(0, -1, nullptr, &data, binary, SEND_MUST, -1); }

// The meters' readings are the only messages to the meters view (meters.cpp, meters_tick): a time series.
void send_view(int view, const std::string& data, bool binary) {
    if (view == V_METERS)
        deliver(0, view, nullptr, &data, binary, SEND_SERIES, SERIES_METERS);
    else
        deliver(0, view, nullptr, &data, binary, SEND_MUST, -1);
}

void send_page(int page, const std::string& data, bool binary) {
    if (page > 0) deliver(page, -1, nullptr, &data, binary, SEND_MUST, -1);
}

void send_view_latest(int view, const std::string& data) { deliver(0, view, nullptr, &data, true, SEND_NEWEST, view); }

void send_page_latest(int page, int view, const std::string& data) {
    if (page > 0) deliver(page, -1, nullptr, &data, true, SEND_NEWEST, view);
}

void send_view_frame(int view, const SendData& data, int64_t first_index, int64_t end_index) {
    deliver(0, view, data, nullptr, true, SEND_NEWEST, view, first_index, end_index);
}

void send_page_frame(int page, int view, const SendData& data, int64_t first_index, int64_t end_index) {
    if (page > 0) deliver(page, -1, data, nullptr, true, SEND_NEWEST, view, first_index, end_index);
}

void send_all_newest(int key, std::string data) {
    deliver(0, -1, std::make_shared<const std::string>(std::move(data)), nullptr, false, SEND_NEWEST, key);
}

void send_view_newest(int view, int key, std::string data) {
    deliver(0, view, std::make_shared<const std::string>(std::move(data)), nullptr, false, SEND_NEWEST, key);
}

void send_view_series(int view, int series, std::string data, bool binary) {
    deliver(0, view, std::make_shared<const std::string>(std::move(data)), nullptr, binary, SEND_SERIES, series);
}

void set_page_rate(int page, double frames_per_s) {
    std::lock_guard<std::mutex> lock(g_pages_mu);
    for (Page* p : g_pages) {
        if (p->id != page) continue;
        std::lock_guard<std::mutex> page_lock(p->mu);
        sq_set_rate(&p->q, frames_per_s);
        p->cv.notify_one();
    }
}

int page_count() {
    std::lock_guard<std::mutex> lock(g_pages_mu);
    int n = 0;
    for (Page* p : g_pages) n += p->remote ? 0 : 1;
    return n;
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
    for (Page* p : g_pages) {
        if (p->id != page) continue;
        // A page that asks for the spectrogram's rows again after it did not: the rows it gets first follow a pause
        // (framework_plan.md, Section 186.6, the way G2). A page's mu is taken inside g_pages_mu, as deliver does.
        if ((views & ~p->views) >> V_SPECTROGRAM & 1u) {
            std::lock_guard<std::mutex> q_lock(p->mu);
            sq_rows_again(&p->q);
        }
        p->views = views;
    }
}

bool page_open(int page) {
    std::lock_guard<std::mutex> lock(g_pages_mu);
    for (Page* p : g_pages)
        if (p->id == page) return true;
    return false;
}

// ---- the WebSocket ----------------------------------------------------------------------------------------------------

static int ws_connect(const mg_connection*, void*) { return 0; }  // accept

static double g_series_age = kSeriesMaxAge;  // --series-age: s a time series may wait for a page, 0 for no limit

void server_set_series_age(double seconds) { g_series_age = seconds > 0.0 ? seconds : 0.0; }

static void ws_ready(mg_connection* conn, void*) {
    Page* p = new Page();
    p->conn = conn;
    p->views = kDefaultViews;  // the lock-in and generator pages ask for their views
    p->closing = false;
    p->chunk.resize(kWriteChunk);
    const double now = mono_seconds();
    sq_init(&p->q, now, kPageBudget);
    sq_set_max_age(&p->q, g_series_age);
    {
        std::lock_guard<std::mutex> lock(g_pages_mu);
        p->id = g_next_page++;
        // The page's number first (interfaces.md, Section 8): queued before the page joins the pages, so that no state
        // message or trace sent meanwhile can come before it (the line goes first while both lanes have a message).
        sq_put(&p->q, now,
               SendMsg{std::make_shared<const std::string>(gw_page_id_message(p->id)), false, SEND_MUST, -1, 0.0});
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
        // longer than any page message: 1 MiB, room for a curve fit's request with the measurement it fits
        // (interfaces.md, Section 13.8)
        if (p->partial.size() > (1u << 20)) {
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

// The page is found by its connection, not by the connection's user data: a writer that closes its connection just as
// CivetWeb's read loop ends runs CivetWeb's own close, which clears the user data before this handler may read it. The
// connection stays this page's until the handler returns, and the handler waits for the writer, so the writer's close
// never touches a connection that serves another page.
static void ws_close(const mg_connection* conn, void*) {
    Page* p = nullptr;
    {
        std::lock_guard<std::mutex> lock(g_pages_mu);
        for (size_t i = 0; i < g_pages.size(); ++i)
            if (g_pages[i]->conn == conn) {
                p = g_pages[i];
                g_pages.erase(g_pages.begin() + static_cast<long>(i));
                break;
            }
    }
    if (p == nullptr) return;
    {
        std::lock_guard<std::mutex> lock(p->mu);
        p->closing = true;
        sq_clear(&p->q);
        p->cv.notify_one();
    }
    if (p->writer.joinable()) p->writer.join();  // no lock held: a writer blocked in a write ends at CivetWeb's timeout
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
    if (ext == "ico") return "image/vnd.microsoft.icon";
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
                         status == 409 ? "Conflict" : status == 413 ? "Content Too Large" :
                         status == 415 ? "Unsupported Media Type" :
                         status == 500 ? "Internal Server Error" : status == 501 ? "Not Implemented" :
                         status == 503 ? "Service Unavailable" : "Error";
    mg_printf(conn, "HTTP/1.1 %d %s\r\nContent-Type: %s\r\nContent-Length: %llu\r\nConnection: close\r\n%s\r\n", status,
              reason, content_type, static_cast<unsigned long long>(body.size()), extra_headers ? extra_headers : "");
    if (!body.empty()) mg_write(conn, body.data(), body.size());
}

void http_not_found(mg_connection* conn) { http_send(conn, 404, "text/plain", "404: Not Found"); }

bool http_etag_of(const std::string& path, std::string* etag) {
    unsigned long long size = 0, mtime = 0;
#ifdef _WIN32
    WIN32_FILE_ATTRIBUTE_DATA a;
    if (!GetFileAttributesExA(path.c_str(), GetFileExInfoStandard, &a) || (a.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY))
        return false;
    size = (static_cast<unsigned long long>(a.nFileSizeHigh) << 32) | a.nFileSizeLow;
    // in units of 100 ns
    mtime = (static_cast<unsigned long long>(a.ftLastWriteTime.dwHighDateTime) << 32) | a.ftLastWriteTime.dwLowDateTime;
#else
    struct stat st;
    if (stat(path.c_str(), &st) != 0 || !S_ISREG(st.st_mode)) return false;
    size = static_cast<unsigned long long>(st.st_size);
#if defined(__linux__)
    mtime = static_cast<unsigned long long>(st.st_mtim.tv_sec) * 1000000000ull + static_cast<unsigned long long>(st.st_mtim.tv_nsec);
#else
    mtime = static_cast<unsigned long long>(st.st_mtime);
#endif
#endif
    char buf[48];
    std::snprintf(buf, sizeof(buf), "\"%llx-%llx\"", size, mtime);
    *etag = buf;
    return true;
}

bool http_etag_matches(const char* h, const std::string& etag) {
    if (h == nullptr) return false;
    const char* s = h;
    while (*s != 0) {
        while (*s == ' ' || *s == '\t' || *s == ',') ++s;
        if (*s == 0) break;
        if (*s == '*') return true;  // any version: the file exists
        if (s[0] == 'W' && s[1] == '/') s += 2;  // a weak tag compares by its opaque part
        if (*s == '"') {
            const char* e = std::strchr(s + 1, '"');
            if (e == nullptr) return false;
            const size_t n = static_cast<size_t>(e - s) + 1;
            if (n == etag.size() && std::memcmp(s, etag.data(), n) == 0) return true;
            s = e + 1;
        } else {
            while (*s != 0 && *s != ',') ++s;  // not an entity tag: skipped
        }
    }
    return false;
}

// A file of the pages: every caller serves one (the page routes and /static/). It carries a validator, an entity tag
// from its size and modification time, and a request that already holds this version (If-None-Match) gets 304 Not
// Modified without the file, so that a page opened again over a slow link asks for each file but loads none that did
// not change (interfaces.md, Section 8.11). The callers' "Cache-Control: no-store" (so that an edited page is never
// shown from a cache) is served as no-cache, which with the validator does the same: the browser may keep the file but
// asks every time, and an edited file has a new tag. Other headers, such as the fonts' max-age, are kept. A text, a
// script, a style sheet, JSON or SVG goes compressed by gzip to a browser whose Accept-Encoding takes it, when the
// gateway has zlib-ng (page_gzip.h; framework_plan.md, Section 43.3, item 2): its gzip form, made once per version and
// kept, with that form's own tag, and with "Vary: Accept-Encoding" on every answer for such a file, so that a cache
// between the gateway and the browser keeps the two forms apart. The choices are http_file_reply's, which needs no
// connection (the checks call it); http_send_file writes them.
HttpFileReply http_file_reply(const std::string& path, const char* extra_headers, const char* accept_encoding,
                              const char* if_none_match) {
    static const char kNoStore[] = "Cache-Control: no-store\r\n";
    HttpFileReply r;
    r.content_type = mime_type(path);
    r.headers = extra_headers ? extra_headers : "";
    const size_t at = r.headers.find(kNoStore);
    if (at != std::string::npos) r.headers.replace(at, sizeof(kNoStore) - 1, "Cache-Control: no-cache\r\n");
    const bool gz_type = page_gzip_available() && page_gzip_type(r.content_type);
    if (gz_type) r.headers += "Vary: Accept-Encoding\r\n";
    bool have_body = false;
    auto read_body = [&]() {
        FILE* f = std::fopen(path.c_str(), "rb");
        if (f == nullptr) return false;
        char buf[65536];
        size_t n;
        while ((n = std::fread(buf, 1, sizeof(buf), f)) > 0) r.body.append(buf, n);
        std::fclose(f);
        have_body = true;
        return true;
    };
    std::string etag, gz;
    const bool tagged = http_etag_of(path, &etag);
    bool use_gz = false;
    if (gz_type && tagged && page_gzip_accepted(accept_encoding) && !page_gzip_lookup(path, etag, &gz, &use_gz)) {
        if (!read_body()) return HttpFileReply{};  // gone since its tag was read: 404
        use_gz = page_gzip_store(path, etag, r.body, &gz);
    }
    if (tagged) {
        const std::string tag = use_gz ? page_gzip_tag(etag) : etag;
        r.headers += "ETag: " + tag + "\r\n";
        if (http_etag_matches(if_none_match, tag)) {
            r.status = 304;
            r.body.clear();
            return r;
        }
    }
    if (use_gz) {
        r.headers += "Content-Encoding: gzip\r\n";
        r.body = std::move(gz);
    } else if (!have_body && !read_body()) {
        return HttpFileReply{};  // no file: 404
    }
    r.status = 200;
    return r;
}

void http_send_file(mg_connection* conn, const std::string& path, const char* extra_headers) {
    const HttpFileReply r = http_file_reply(path, extra_headers, mg_get_header(conn, "Accept-Encoding"),
                                            mg_get_header(conn, "If-None-Match"));
    if (r.status == 304) {
        // no Content-Length: a 304's would have to be the file's (RFC 9110, Section 8.6)
        mg_printf(conn, "HTTP/1.1 304 Not Modified\r\nConnection: close\r\n%s\r\n", r.headers.c_str());
        return;
    }
    if (r.status != 200) {
        http_not_found(conn);
        return;
    }
    http_send(conn, 200, r.content_type, r.body, r.headers.c_str());
}

// ---- a file of the data folder as a download ------------------------------------------------------------------------
//
// The gateway's CivetWeb is built without access to files (NO_FILES, NO_FILESYSTEMS; framework_plan.md, Section 168),
// so that it has no mg_send_mime_file2, and the downloads of the data folder's files (a recording, a snapshot's file,
// one of the user's files) come from here. A file is streamed in pieces, never held whole, with what a download uses of
// HTTP (RFC 9110): HEAD; Last-Modified (Section 8.8.2) and an entity tag made as http_etag_of makes it (Section 8.8.3);
// and one byte range (Section 14), so that a browser can resume a broken download. "bytes=first-last", "bytes=first-"
// and "bytes=-length" (Section 14.1.1) are answered 206 with Content-Range (Sections 15.3.7, 14.4); a range that cannot
// be satisfied (Section 14.1.2) 416 with "bytes */length" (Section 15.5.17); anything else, such as several ranges or
// another unit, gets the whole file, as Section 14.2 allows ("A server MAY ignore the Range header field").

namespace {

struct DownloadStat {
    unsigned long long size = 0;
    unsigned long long stamp = 0;  // the modification time in http_etag_of's units: 100 ns since 1601 (Windows), ns
                                   // since 1970 (Linux, Android), s since 1970 (other systems)
    long long unix_s = 0;          // the modification time in seconds since 1970, for Last-Modified
};

#ifdef _WIN32
std::wstring download_wide(const std::string& utf8) {
    if (utf8.empty()) return std::wstring();
    const int n = MultiByteToWideChar(CP_UTF8, 0, utf8.data(), static_cast<int>(utf8.size()), nullptr, 0);
    if (n <= 0) return std::wstring();
    std::wstring w(static_cast<size_t>(n), L'\0');
    MultiByteToWideChar(CP_UTF8, 0, utf8.data(), static_cast<int>(utf8.size()), &w[0], n);
    return w;
}
#endif

// The file's size and modification time; false for a missing file or a folder. On Windows through the file's wide
// name, so that a name in any script works, as CivetWeb's mg_stat did.
bool download_stat(const std::string& path, DownloadStat* st) {
#ifdef _WIN32
    WIN32_FILE_ATTRIBUTE_DATA a;
    if (!GetFileAttributesExW(download_wide(path).c_str(), GetFileExInfoStandard, &a) ||
        (a.dwFileAttributes & FILE_ATTRIBUTE_DIRECTORY))
        return false;
    st->size = (static_cast<unsigned long long>(a.nFileSizeHigh) << 32) | a.nFileSizeLow;
    st->stamp = (static_cast<unsigned long long>(a.ftLastWriteTime.dwHighDateTime) << 32) |
                a.ftLastWriteTime.dwLowDateTime;
    // a FILETIME counts 100 ns from 1601-01-01 UTC, and 1970-01-01 lies 369 years later, 89 of them leap years
    // (1604 to 1968 by fours, less 1700, 1800 and 1900): (369 * 365 + 89) * 86400 s = 11644473600 s
    st->unix_s = static_cast<long long>(st->stamp / 10000000ull) - 11644473600ll;
#else
    struct stat s;
    if (stat(path.c_str(), &s) != 0 || !S_ISREG(s.st_mode)) return false;
    st->size = static_cast<unsigned long long>(s.st_size);
#if defined(__linux__)
    st->stamp = static_cast<unsigned long long>(s.st_mtim.tv_sec) * 1000000000ull +
                static_cast<unsigned long long>(s.st_mtim.tv_nsec);
#else
    st->stamp = static_cast<unsigned long long>(s.st_mtime);
#endif
    st->unix_s = static_cast<long long>(s.st_mtime);
#endif
    return true;
}

// A time as HTTP writes it, an IMF-fixdate (RFC 9110, Section 5.6.7: "Sun, 06 Nov 1994 08:49:37 GMT"), with the English
// names whatever the locale; "" for a time the system cannot convert.
std::string http_date(long long unix_s) {
    static const char* const kDays[] = {"Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"};
    static const char* const kMonths[] = {"Jan", "Feb", "Mar", "Apr", "May", "Jun",
                                          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"};
    const std::time_t t = static_cast<std::time_t>(unix_s);
    std::tm tm{};
#ifdef _WIN32
    if (gmtime_s(&tm, &t) != 0) return "";
#else
    if (gmtime_r(&t, &tm) == nullptr) return "";
#endif
    char buf[40];
    std::snprintf(buf, sizeof(buf), "%s, %02d %s %04d %02d:%02d:%02d GMT", kDays[tm.tm_wday % 7], tm.tm_mday,
                  kMonths[tm.tm_mon % 12], tm.tm_year + 1900, tm.tm_hour, tm.tm_min, tm.tm_sec);
    return buf;
}

// A decimal number at p, which moves past it; false when there is none or it does not fit.
bool range_number(const char*& p, unsigned long long* v) {
    if (*p < '0' || *p > '9') return false;
    unsigned long long x = 0;
    while (*p >= '0' && *p <= '9') {
        const unsigned long long d = static_cast<unsigned long long>(*p - '0');
        if (x > (std::numeric_limits<unsigned long long>::max() - d) / 10) return false;
        x = x * 10 + d;
        ++p;
    }
    *v = x;
    return true;
}

// The one byte range a Range header asks of a file of size bytes (RFC 9110, Section 14.1.1), as its first and last
// byte. 1: a range to send. -1: a range that cannot be satisfied (Section 14.1.2: only an int-range whose first byte
// lies within the file, or a suffix of non-zero length, can be), answered 416. 0: nothing to honour (no header, another
// unit, several ranges, an int-range whose last byte comes before its first, which Section 14.1.1 calls invalid, or a
// malformed header), answered with the whole file.
int range_of(const char* h, unsigned long long size, unsigned long long* first, unsigned long long* last) {
    if (h == nullptr) return 0;
    while (*h == ' ' || *h == '\t') ++h;
    if (mg_strncasecmp(h, "bytes=", 6) != 0) return 0;  // range units are case-insensitive (Section 14.1)
    const char* p = h + 6;
    if (std::strchr(p, ',') != nullptr) return 0;
    while (*p == ' ' || *p == '\t') ++p;
    unsigned long long a = 0, b = 0;
    const bool suffix = *p == '-';
    bool open = false;
    if (suffix) {
        ++p;
        if (!range_number(p, &b)) return 0;
    } else {
        if (!range_number(p, &a) || *p != '-') return 0;
        ++p;
        if (*p >= '0' && *p <= '9') {
            if (!range_number(p, &b)) return 0;
        } else {
            open = true;
        }
    }
    while (*p == ' ' || *p == '\t') ++p;
    if (*p != 0) return 0;
    if (suffix) {
        if (b == 0 || size == 0) return -1;
        *first = size - std::min(b, size);
        *last = size - 1;
        return 1;
    }
    if (!open && b < a) return 0;
    if (a >= size) return -1;
    *first = a;
    *last = open ? size - 1 : std::min(b, size - 1);
    return 1;
}

// Whether an If-Range lets the range through (RFC 9110, Section 13.1.5): without one, yes; with an entity tag, when it
// equals the file's by the strong comparison. A date there counts as a mismatch, which sends the whole file: a
// modification time to the second is weak unless it can be shown to be strong (Section 8.8.2.2), and a browser resumes
// with the entity tag that every download carries.
bool if_range_holds(const char* h, const std::string& etag) {
    if (h == nullptr) return true;
    while (*h == ' ' || *h == '\t') ++h;
    size_t n = std::strlen(h);
    while (n > 0 && (h[n - 1] == ' ' || h[n - 1] == '\t')) --n;
    return n == etag.size() && std::memcmp(h, etag.data(), n) == 0;
}

}  // namespace

int http_send_download(mg_connection* conn, const std::string& path, const char* content_type,
                       const char* extra_headers) {
    const mg_request_info* ri = mg_get_request_info(conn);
    const char* method = ri != nullptr && ri->request_method != nullptr ? ri->request_method : "";
    DownloadStat st;
    if (!download_stat(path, &st)) {
        http_send(conn, 404, "text/plain; charset=utf-8", "no such file in the data folder");
        return 404;
    }
#ifdef _WIN32
    std::FILE* f = _wfopen(download_wide(path).c_str(), L"rb");
#else
    std::FILE* f = std::fopen(path.c_str(), "rb");
#endif
    if (f == nullptr) {
        http_send(conn, 500, "text/plain; charset=utf-8",
                  "The file could not be opened: " + std::string(std::strerror(errno)) + ".");
        return 500;
    }
    char etag[48];
    std::snprintf(etag, sizeof(etag), "\"%llx-%llx\"", st.size, st.stamp);
    // Range is defined for GET alone (RFC 9110, Section 14.2), and If-Range only with a Range (Section 13.1.5)
    unsigned long long first = 0, last = 0;
    int range = std::strcmp(method, "GET") == 0 ? range_of(mg_get_header(conn, "Range"), st.size, &first, &last) : 0;
    if (range != 0 && !if_range_holds(mg_get_header(conn, "If-Range"), etag)) range = 0;
    // an origin server with a clock sends Date in every 2xx and 4xx reply (Section 6.6.1)
    const std::string now = http_date(static_cast<long long>(std::time(nullptr)));
    const std::string date = now.empty() ? std::string() : "Date: " + now + "\r\n";
    if (range < 0) {
        std::fclose(f);
        mg_printf(conn,
                  "HTTP/1.1 416 Range Not Satisfiable\r\n%sContent-Range: bytes */%llu\r\nContent-Length: 0\r\n"
                  "Connection: close\r\n\r\n",
                  date.c_str(), st.size);
        return 416;
    }
    const unsigned long long length = range > 0 ? last - first + 1 : st.size;
    const std::string modified = http_date(st.unix_s);
    std::string h = range > 0 ? "HTTP/1.1 206 Partial Content\r\n" : "HTTP/1.1 200 OK\r\n";
    h += date;
    h += std::string("Content-Type: ") + (content_type ? content_type : "application/octet-stream") + "\r\n";
    h += "Content-Length: " + std::to_string(length) + "\r\n";
    if (range > 0)
        h += "Content-Range: bytes " + std::to_string(first) + "-" + std::to_string(last) + "/" +
             std::to_string(st.size) + "\r\n";
    h += "Accept-Ranges: bytes\r\n";
    if (!modified.empty()) h += "Last-Modified: " + modified + "\r\n";
    h += std::string("ETag: ") + etag + "\r\n";
    if (extra_headers != nullptr) h += extra_headers;
    h += "Connection: close\r\n\r\n";
    mg_write(conn, h.data(), h.size());
    if (std::strcmp(method, "HEAD") != 0 && length > 0) {
        // from the range's first byte only when a range is sent: a range that If-Range turned down left its first
        // byte behind in first, and the whole file starts at 0
        const unsigned long long from = range > 0 ? first : 0;
#ifdef _WIN32
        bool ok = _fseeki64(f, static_cast<long long>(from), SEEK_SET) == 0;
#else
        bool ok = fseeko(f, static_cast<off_t>(from), SEEK_SET) == 0;
#endif
        std::vector<char> buf(1 << 16);
        unsigned long long left = length;
        while (ok && left > 0) {
            const size_t want = static_cast<size_t>(std::min<unsigned long long>(left, buf.size()));
            const size_t n = std::fread(buf.data(), 1, want, f);
            if (n == 0) break;                              // the file got shorter: the reply ends short of its length
            ok = mg_write(conn, buf.data(), n) == static_cast<int>(n);  // false: the client went away
            left -= n;
        }
    }
    std::fclose(f);
    return range > 0 ? 206 : 200;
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

// The page files with a validator and no-cache (http_send_file): the browser keeps them and asks each time, and gets
// 304 for a file that did not change, so that an edited page is never shown from a cache and a page opened again over
// a slow link loads nothing twice. The fonts in fonts/ (interfaces.md, Section 9) change only with a new release of the
// pages: a day's cache, so that a page loaded on a system without the Windows fonts does not ask for them each time.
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
                   is_font ? "Cache-Control: max-age=86400\r\n" : "Cache-Control: no-cache\r\n");
    return 200;
}

// An HTTP route answers its own request: a reply it stores for the state is tagged as the route's, which no page shows
// (reply.h, kGwRouteOrigin; interfaces.md, Section 8.3).
static int route_dispatch(mg_connection* conn, void* cbdata) {
    RouteHandler h = reinterpret_cast<RouteHandler>(cbdata);
    GwOrigin origin(kGwRouteOrigin);
    // fix E (framework_plan.md, Section 147.5): a request that throws is answered 500, not the end of the gateway; a
    // handler that held the lock when it threw has it released here
    std::string what;
    try {
        return h(conn, nullptr);
    } catch (const std::exception& e) {
        what = e.what();
    } catch (...) {
        what = "an error that is not a standard exception";
    }
    if (gw_lock_held()) gw_unlock();
    gw_caught("an HTTP request", what.c_str());
    http_send(conn, 500, "text/plain; charset=utf-8", "Not done: " + what);
    return 500;
}

static int g_tcp_unsent = kTcpUnsent;  // --tcp-unsent: bytes a socket may hold unsent in the kernel, 0 the system's

void server_set_tcp_unsent(int bytes) { g_tcp_unsent = bytes > 0 ? bytes : 0; }

// CivetWeb's messages while it starts (its log_message callback): the first one says why it could not listen, such as
// a port in use, an address this computer does not have, or IPv6 switched off. Outside the start they go where they
// always went, nowhere (no error_log_file).
static std::mutex g_start_mutex;
static bool g_starting = false;
static std::string g_start_error;

static int start_message(const mg_connection*, const char* message) {
    std::lock_guard<std::mutex> lock(g_start_mutex);
    if (!g_starting) return 0;
    // the first message, or the first refused bind after another message, which says why no port was taken
    if (message != nullptr &&
        (g_start_error.empty() ||
         (server_bind_error(g_start_error) < 0 && server_bind_error(message) >= 0)))
        g_start_error = message;
    return 1;
}

long server_bind_error(const std::string& reason) {
    const size_t at = reason.find("cannot bind to ");
    if (at == std::string::npos) return -1;
    const size_t colon = reason.find(": ", at);  // after the address, whose own colons have no space after them
    if (colon == std::string::npos) return -1;
    const char* p = reason.c_str() + colon + 2;
    char* end = nullptr;
    const long n = std::strtol(p, &end, 10);
    return end != p && n >= 0 ? n : -1;
}

bool server_port_taken(long error) {
#ifdef _WIN32
    return error == 10048 || error == 10013;  // WSAEADDRINUSE, WSAEACCES (winerror.h)
#else
    return error == EADDRINUSE;
#endif
}

#ifdef _WIN32
// CivetWeb ends a failed bind with the Winsock error's number and, in parentheses, strerror(errno), whose text
// belongs to another error: WSAEADDRNOTAVAIL (10049) came out as "No such file or directory". Windows's own text for
// the number (FormatMessage) takes the parentheses' place; a message without such an ending stays as it is.
static std::string winsock_reason(const std::string& reason) {
    const size_t open = reason.rfind(" (");
    if (open == std::string::npos || open == 0 || reason.back() != ')') return reason;
    const size_t start = reason.rfind(' ', open - 1);
    if (start == std::string::npos) return reason;
    const std::string number = reason.substr(start + 1, open - start - 1);
    if (number.empty() || number.find_first_not_of("0123456789") != std::string::npos) return reason;
    const unsigned long code = std::strtoul(number.c_str(), nullptr, 10);
    if (code < 10000) return reason;  // the Winsock errors start at WSABASEERR, 10000 (winerror.h)
    char text[256] = {};
    DWORD n = FormatMessageA(FORMAT_MESSAGE_FROM_SYSTEM | FORMAT_MESSAGE_IGNORE_INSERTS, nullptr,
                             static_cast<DWORD>(code), 0, text, sizeof(text), nullptr);
    while (n > 0 && std::strchr("\r\n .", text[n - 1]) != nullptr) text[--n] = 0;  // the line end and full stop
    if (n == 0) return reason;
    return reason.substr(0, open) + " (" + text + ")";
}
#endif

// One start on one port; *bind_error gets the system's error number of a refused bind, -1 for any other failure.
static bool start_once(const char* host, int port, const char* dir, char* err, size_t errlen, bool ipv6,
                       long* bind_error) {
    *bind_error = -1;
    std::string ports, why;
    if (!listen_address::spec(host, ipv6, port, &ports, &why)) {
        std::snprintf(err, errlen, "%s", why.c_str());
        return false;
    }
    g_web_dir = dir;
    {
        std::lock_guard<std::mutex> lock(g_remote_mu);
        g_remote_stopping = false;  // a server started again (the checks) lets the routes wait again
    }
    mg_init_library(0);
    char unsent[24];
    std::snprintf(unsent, sizeof(unsent), "%d", g_tcp_unsent);
    const char* options[] = {"listening_ports",
                             ports.c_str(),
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
                             // a slow page's backlog stays in its queue, where time series can be dropped, instead of
                             // megabytes in the kernel's send buffer (interfaces.md, Section 8.11; CivetWeb's local option)
                             "tcp_notsent_lowat",
                             unsent,
                             nullptr};
    mg_callbacks callbacks;
    std::memset(&callbacks, 0, sizeof(callbacks));
    callbacks.log_message = start_message;
    {
        std::lock_guard<std::mutex> lock(g_start_mutex);
        g_starting = true;
        g_start_error.clear();
    }
    g_ctx = mg_start(&callbacks, nullptr, options);
    std::string reason;
    {
        std::lock_guard<std::mutex> lock(g_start_mutex);
        g_starting = false;
        reason = g_start_error;
    }
#ifdef _WIN32
    reason = winsock_reason(reason);
#endif
    if (g_ctx == nullptr) {
        *bind_error = server_bind_error(reason);
        std::snprintf(err, errlen, "the server could not listen on %s: %s%s", ports.c_str(),
                      reason.empty() ? "CivetWeb gave no reason" : reason.c_str(),
                      listen_address::takes_ipv6(host, ipv6)
                          ? " (IPv6 needs the address on this computer and IPv6 switched on)"
                          : "");
        return false;
    }
    mg_set_request_handler(g_ctx, "/static/", static_handler, nullptr);
    for (const Route& r : g_routes)
        mg_set_request_handler(g_ctx, r.pattern.c_str(), route_dispatch, reinterpret_cast<void*>(r.handler));
    mg_set_websocket_handler(g_ctx, "/ws$", ws_connect, ws_ready, ws_data, ws_close, nullptr);
    return true;
}

bool server_start(const char* host, int port, const char* dir, char* err, size_t errlen, bool ipv6) {
    long bind_error = -1;
    return start_once(host, port, dir, err, errlen, ipv6, &bind_error);
}

bool server_start_search(const char* host, int port, int tries, const char* dir, char* err, size_t errlen, bool ipv6,
                         int* taken, std::vector<std::string>* skipped) {
    // the last port tried: the range's end, but never past 65535 (a port outside 1 to 65535 is tried once and refused)
    const int last = port >= 1 && port <= 65535 ? std::min(65535, port + std::max(tries, 1) - 1) : port;
    for (int p = port;; ++p) {
        long bind_error = -1;
        if (start_once(host, p, dir, err, errlen, ipv6, &bind_error)) {
            *taken = p;
            return true;
        }
        if (!server_port_taken(bind_error)) return false;  // refused for another reason: every port alike
        if (p >= last) {
            if (last > port) {  // the whole range taken: name it, and the way out
                const std::string reason = err;
                std::snprintf(err, errlen,
                              "every port from %d to %d is taken (the last: %s); free one, or give another first port "
                              "with --port",
                              port, last, reason.c_str());
            }
            return false;
        }
        skipped->push_back(std::to_string(p) + ": " + err);
    }
}

void server_stop() {
    {  // a route that waits for the remote page's messages answers now, so that CivetWeb's threads can end
        std::lock_guard<std::mutex> lock(g_remote_mu);
        g_remote_stopping = true;
        g_remote_cv.notify_all();
    }
    if (g_ctx != nullptr) mg_stop(g_ctx);
    g_ctx = nullptr;
    mg_exit_library();
}
