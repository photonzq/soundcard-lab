"""The time series' age limit in the gateway's queue (interfaces.md, Section 8.11; the user's choice of 12 December 2026:
2 s by default, a command-line option of the gateway, 0 for no limit): each time-series message keeps the time it
entered the page's queue, and one that has waited longer than the limit is dropped when the writer takes the next
message (and at the queue's service), counted and reported like a drop beyond the budget, the spectrogram's next rows
marked with a break. gw.h, server.h, server.cpp, main.cpp, the gateway's README and queue_check's twelfth group.
Run once from the repository's root; the files keep their CRLF line ends:

    python notes/framework/scripts_archive/perf/series_age_gateway.py"""
from pathlib import Path

ROOT = Path.cwd()


def edit(rel, pairs):
    p = ROOT / rel
    s = p.read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in s else "\n"
    for a, b in pairs:
        a = a.replace("\n", nl)
        b = b.replace("\n", nl)
        k = s.count(a)
        if k != 1:
            raise SystemExit(f"{rel}: {k} matches for:\n{a[:300]}")
        s = s.replace(a, b)
    p.write_bytes(s.encode("utf-8"))
    print("edited", rel)


edit("gateway/src/gw.h", [
    ("""constexpr size_t kPageBudget = size_t{2} << 20;  // bytes of a page's backlog beyond which time series are dropped
""", """constexpr size_t kPageBudget = size_t{2} << 20;  // bytes of a page's backlog beyond which time series are dropped
constexpr double kSeriesMaxAge = 2.0;             // s a time series may wait for a page, by default (--series-age)
"""),
    ("""    int key;  // SEND_NEWEST: its SendKey (a view's number for a frame); SEND_SERIES: its SendSeries; SEND_MUST: -1
};
""", """    int key;  // SEND_NEWEST: its SendKey (a view's number for a frame); SEND_SERIES: its SendSeries; SEND_MUST: -1
    double at = 0.0;  // a time series: when it entered the page's queue (mono_seconds), for the age limit
};
"""),
    ("""    size_t budget;
    size_t newest_bytes;   // bytes of the newest-only messages waiting or held
""", """    size_t budget;
    double max_age;        // s a time series may wait before it is dropped; 0 for no limit
    size_t newest_bytes;   // bytes of the newest-only messages waiting or held
"""),
    ("""void sq_init(SendQueue* q, double now, size_t budget);
""", """void sq_init(SendQueue* q, double now, size_t budget);  // no age limit until sq_set_max_age
// The time series' age limit: a time-series message that has waited longer than `seconds` is dropped (0: no limit).
void sq_set_max_age(SendQueue* q, double seconds);
"""),
])

edit("gateway/src/server.h", [
    ("""bool server_start(const char* host, int port, const char* web_dir, char* err, size_t errlen);
""", """bool server_start(const char* host, int port, const char* web_dir, char* err, size_t errlen);
// The age limit of the time series in each page's queue (--series-age, interfaces.md, Section 8.11): seconds, 0 for none;
// for the pages that connect after the call.
void server_set_series_age(double seconds);
"""),
])

edit("gateway/src/server.cpp", [
    ("""        q->held[k] = SendMsg{nullptr, true, SEND_NEWEST, k};
""", """        q->held[k] = SendMsg{nullptr, true, SEND_NEWEST, k, 0.0};
"""),
    ("""    q->budget = budget;
    q->newest_bytes = q->backlog_bytes = 0;
""", """    q->budget = budget;
    q->max_age = 0.0;
    q->newest_bytes = q->backlog_bytes = 0;
"""),
    ("""void sq_set_rate(SendQueue* q, double frames_per_s) {""", """void sq_set_max_age(SendQueue* q, double seconds) { q->max_age = seconds > 0.0 ? seconds : 0.0; }

void sq_set_rate(SendQueue* q, double frames_per_s) {"""),
    ("""            m = SendMsg{std::make_shared<const std::string>(spectrogram_join(&q->rows[i], j - i)), true, SEND_SERIES,
                        SERIES_SPECTROGRAM};
""", """            m = SendMsg{std::make_shared<const std::string>(spectrogram_join(&q->rows[i], j - i)), true, SEND_SERIES,
                        SERIES_SPECTROGRAM, q->rows[i].at};  // as old as its oldest row
"""),
    ("""static void note_over(SendQueue* q, double now) {""", """// The time series that have waited longer than the age limit, in either lane of time series (the lane and the rows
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

static void note_over(SendQueue* q, double now) {"""),
    ("""    SendMsg m{std::make_shared<const std::string>(std::move(t)), false, SEND_MUST, -1};
""", """    SendMsg m{std::make_shared<const std::string>(std::move(t)), false, SEND_MUST, -1, 0.0};
"""),
    ("""    if (q->stalled != STALL_NONE) return;
    release_due(q, now);
    note_over(q, now);
""", """    if (q->stalled != STALL_NONE) return;
    release_due(q, now);
    drop_aged(q, now);
    note_over(q, now);
"""),
    ("""    } else if (m.cls == SEND_SERIES) {
        const bool rows = key == SERIES_SPECTROGRAM && q->rate > 0.0;
""", """    } else if (m.cls == SEND_SERIES) {
        m.at = now;  // its age counts from here
        const bool rows = key == SERIES_SPECTROGRAM && q->rate > 0.0;
"""),
    ("""bool sq_take(SendQueue* q, double now, SendMsg* out) {
    if (q->stalled != STALL_NONE) return false;
""", """bool sq_take(SendQueue* q, double now, SendMsg* out) {
    if (q->stalled != STALL_NONE) return false;
    // what has waited too long goes before the next message is chosen, and the page hears of it
    drop_aged(q, now);
    if (drops_pending(q) && now >= q->report_at + kReportPeriod) report(q, now);
"""),
    ("""        put(p, now, SendMsg{data, binary, cls, key});
""", """        put(p, now, SendMsg{data, binary, cls, key, 0.0});
"""),
    ("""    sq_init(&p->q, now, kPageBudget);
""", """    sq_init(&p->q, now, kPageBudget);
    sq_set_max_age(&p->q, g_series_age);
"""),
    ("""        sq_put(&p->q, now, SendMsg{std::make_shared<const std::string>(gw_page_id_message(p->id)), false, SEND_MUST, -1});
""", """        sq_put(&p->q, now,
               SendMsg{std::make_shared<const std::string>(gw_page_id_message(p->id)), false, SEND_MUST, -1, 0.0});
"""),
    ("""static int ws_connect(const mg_connection*, void*) { return 0; }  // accept
""", """static int ws_connect(const mg_connection*, void*) { return 0; }  // accept

static double g_series_age = kSeriesMaxAge;  // --series-age: s a time series may wait for a page, 0 for no limit

void server_set_series_age(double seconds) { g_series_age = seconds > 0.0 ? seconds : 0.0; }
"""),
])

edit("gateway/src/main.cpp", [
    ("""    double fps = 30.0, persist_rate = 10.0;
""", """    double fps = 30.0, persist_rate = 10.0, series_age = kSeriesMaxAge;
"""),
    ("""        else if (a == "--persist-rate" && i + 1 < argc) persist_rate = std::atof(argv[++i]);
""", """        else if (a == "--persist-rate" && i + 1 < argc) persist_rate = std::atof(argv[++i]);
        else if (a == "--series-age" && i + 1 < argc) series_age = std::atof(argv[++i]);
"""),
    ("""                        "[--persist-rate 10] [--web DIR]\\n"
""", """                        "[--persist-rate 10] [--series-age 2] [--web DIR]\\n"
"""),
    ("""    main_set_persist_rate(persist_rate);
""", """    main_set_persist_rate(persist_rate);
    // A time series (the spectrogram's rows, the lock-in stream, the meters) that has waited this long for a page is
    // dropped, so that a page on a slow link sees gaps instead of a growing delay (interfaces.md, Section 8.11).
    if (!(series_age >= 0.0 && series_age <= 3600.0)) {
        std::printf("--series-age %g: the seconds a time series may wait for a page must lie from 0 (no limit) to "
                    "3600\\n", series_age);
        return 2;
    }
    server_set_series_age(series_age);
"""),
])

edit("gateway/README.md", [
    ("""gateway [--local-only | --host 0.0.0.0] [--port 8765] [--fps 30] [--persist-rate 10] [--web DIR]
""", """gateway [--local-only | --host 0.0.0.0] [--port 8765] [--fps 30] [--persist-rate 10] [--series-age 2] [--web DIR]
"""),
    ("""- `--web`: the folder of the pages.""", """- `--series-age`: the seconds a time series (the spectrogram's rows, the lock-in stream, the meters) may wait for a
  page, 2 by default, 0 for no limit, at most 3600. One that has waited longer is dropped and the page is told, so that
  a page on a slow link (a WAN, a VPN) sees gaps instead of a growing delay; on a LAN a pause of the link shorter than
  this loses nothing (`notes/framework/interfaces.md`, Section 8.11).
- `--web`: the folder of the pages."""),
])

edit("gateway/checks/queue_check.cpp", [
    ("""//  11. A persistence picture sent again from the frame cache: its fade aged by the time it waited (Section 24.5), in a
//      copy, every other byte as cached; no change without bit 17, at a rate of 0, or for another kind.
""", """//  11. A persistence picture sent again from the frame cache: its fade aged by the time it waited (Section 24.5), in a
//      copy, every other byte as cached; no change without bit 17, at a rate of 0, or for another kind.
//  12. The time series' age limit: a time series that has waited longer than the limit is dropped when the next
//      message is taken, reported with the budget's drops, the next rows marked with a break; rows joined at the
//      page's rate as old as their oldest row; nothing dropped for its age with the limit at 0; newest-only and
//      must-deliver messages never dropped for their age.
"""),
    ("""    return SendMsg{std::make_shared<const std::string>(bytes), binary, cls, key};
""", """    return SendMsg{std::make_shared<const std::string>(bytes), binary, cls, key, 0.0};
"""),
    ("""int main() {
    check_classes();""", """// ---- 12. the time series' age limit ------------------------------------------------------------------------------------

static void check_series_age() {
    // A slow page: messages put at t = 0 to 4.5 s, one every 0.5 s, nothing taken until t = 5 s, limit 2 s.
    SendQueue q;
    sq_init(&q, 0.0, kPageBudget);
    sq_set_max_age(&q, 2.0);
    for (int k = 0; k < 10; ++k) {
        const double t = 0.5 * k;
        sq_put(&q, t, msg(SEND_SERIES, SERIES_LOCKIN, body(k, 100), true));
        if (k == 3) sq_put(&q, t, msg(SEND_MUST, -1, body(100, 50)));
        if (k == 4) sq_put(&q, t, msg(SEND_NEWEST, KEY_STATE, body(200, 50)));
    }
    std::vector<Taken> got;
    drain(&q, 5.0, &got);
    std::vector<int> series, others;
    std::string rep;
    for (const Taken& t : got) {
        if (is_report(t.m)) rep = *t.m.data;
        else if (t.m.cls == SEND_SERIES) series.push_back(id_of(t.m));
        else others.push_back(id_of(t.m));
    }
    // waited more than 2 s at t = 5 s: put before t = 3 s, ids 0 to 5
    check_int("age 2 s, taken at 5 s: time series left (put at 3, 3.5, 4 and 4.5 s)", static_cast<long long>(series.size()), 4);
    check_int("age 2 s: the oldest left is the one put at 3 s", series.empty() ? -1 : series.front(), 6);
    check_int("age 2 s: the must-deliver message and the state kept, whatever their age", static_cast<long long>(others.size()), 2);
    check_num("age 2 s: the report counts the 6 dropped", field(rep, "dropped"), 6.0, 0.0);
    check_num("age 2 s: their bytes", field(rep, "dropped_bytes"), 600.0, 0.0);
    check_bool("age 2 s: the report names the lock-in stream", rep.find("\"lockin_stream\":{\"messages\":6") != std::string::npos,
               true);

    // The same with no limit: nothing dropped.
    SendQueue n;
    sq_init(&n, 0.0, kPageBudget);
    sq_set_max_age(&n, 0.0);
    for (int k = 0; k < 10; ++k) sq_put(&n, 0.5 * k, msg(SEND_SERIES, SERIES_LOCKIN, body(k, 100), true));
    got.clear();
    drain(&n, 60.0, &got);
    check_int("no limit (0): every time series delivered after 60 s", static_cast<long long>(got.size()), 10);

    // Spectrogram rows at a page's rate of 1 a second: rows put at 0, 0.1 and 0.2 s are joined into one message when
    // released at 1 s, as old as its oldest row; taken at 2.05 s it has waited more than 2 s since its oldest row.
    SendQueue r;
    sq_init(&r, 0.0, kPageBudget);
    sq_set_max_age(&r, 2.0);
    sq_set_rate(&r, 1.0);
    sq_put(&r, 0.0, msg(SEND_SERIES, SERIES_SPECTROGRAM, rows_msg(8, 1, 1), true));  // goes into the lane at once
    sq_put(&r, 0.1, msg(SEND_SERIES, SERIES_SPECTROGRAM, rows_msg(8, 2, 1), true));  // gathered
    sq_put(&r, 0.2, msg(SEND_SERIES, SERIES_SPECTROGRAM, rows_msg(8, 3, 1), true));
    sq_service(&r, 1.0);  // the gathered rows released as one message
    sq_put(&r, 1.5, msg(SEND_SERIES, SERIES_SPECTROGRAM, rows_msg(8, 4, 1), true));  // gathered for t = 2 s
    got.clear();
    drain(&r, 2.15, &got);
    std::vector<int> ids, flags;
    for (const Taken& t : got) {
        Rows rw;
        if (t.m.cls == SEND_SERIES && parse_rows(*t.m.data, &rw)) {
            ids.insert(ids.end(), rw.ids.begin(), rw.ids.end());
            flags.insert(flags.end(), rw.flags.begin(), rw.flags.end());
        }
    }
    // at 2.15 s: row 1 (put at 0) and rows 2 and 3 (joined, oldest at 0.1 s) are older than 2 s; row 4 (put at 1.5 s)
    // is released at 2.15 s and goes
    check_int("rows at a rate: rows left after the age limit", static_cast<long long>(ids.size()), 1);
    check_int("rows at a rate: the row left is row 4", ids.empty() ? -1 : ids.front(), 4);
    check_int("rows at a rate: it carries the break flag (the rows before it were dropped)", flags.empty() ? -1 : flags.front(), 1);
}

int main() {
    check_classes();"""),
    ("""    check_persist_aged();
    std::printf""", """    check_persist_aged();
    check_series_age();
    std::printf"""),
])
