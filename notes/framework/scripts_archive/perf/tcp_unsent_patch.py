"""The cap on a connection's unsent bytes in the kernel (the user's choice of 12 December 2026: a local change to the
vendored CivetWeb, driven by a gateway option, 128 KiB by default). Measured on the Linux mini PC, a slow page's
socket held 2.5 MB unsent in Linux's send buffer, so that the gateway's queue never saw a backlog and its age limit
dropped nothing; TCP_NOTSENT_LOWAT keeps the unsent part small and the backlog in the gateway's queue, where it can be
dropped. civetweb.c gets the option "tcp_notsent_lowat" (TCP_NOTSENT_LOWAT where the system has it, SO_SNDBUF
elsewhere, on every accepted connection); the gateway passes --tcp-unsent (bytes, 0 for the system's own) to it.
Run once from the repository's root; the files keep their line ends:

    python notes/framework/scripts_archive/perf/tcp_unsent_patch.py"""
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


edit("gateway/third_party/civetweb/civetweb.c", [
    ("""	CONFIG_TCP_NODELAY, /* Prepended CONFIG_ to avoid conflict with the
	                     * socket option typedef TCP_NODELAY. */
	MAX_REQUEST_SIZE,
""", """	CONFIG_TCP_NODELAY, /* Prepended CONFIG_ to avoid conflict with the
	                     * socket option typedef TCP_NODELAY. */
	CONFIG_TCP_NOTSENT_LOWAT, /* local change of the sound-card gateway */
	MAX_REQUEST_SIZE,
"""),
    ("""    {"tcp_nodelay", MG_CONFIG_TYPE_NUMBER, "0"},
    {"max_request_size", MG_CONFIG_TYPE_NUMBER, "16384"},
""", """    {"tcp_nodelay", MG_CONFIG_TYPE_NUMBER, "0"},
    {"tcp_notsent_lowat", MG_CONFIG_TYPE_NUMBER, NULL}, /* local change */
    {"max_request_size", MG_CONFIG_TYPE_NUMBER, "16384"},
"""),
    ("""		if ((ctx->dd.config[CONFIG_TCP_NODELAY] != NULL)
		    && (!strcmp(ctx->dd.config[CONFIG_TCP_NODELAY], "1"))) {
			if (set_tcp_nodelay(&so, 1) != 0) {
				mg_cry_ctx_internal(
				    ctx,
				    "%s: setsockopt(IPPROTO_TCP TCP_NODELAY) failed: %s",
				    __func__,
				    strerror(ERRNO));
			}
		}
""", """		if ((ctx->dd.config[CONFIG_TCP_NODELAY] != NULL)
		    && (!strcmp(ctx->dd.config[CONFIG_TCP_NODELAY], "1"))) {
			if (set_tcp_nodelay(&so, 1) != 0) {
				mg_cry_ctx_internal(
				    ctx,
				    "%s: setsockopt(IPPROTO_TCP TCP_NODELAY) failed: %s",
				    __func__,
				    strerror(ERRNO));
			}
		}

		/* Local change of the sound-card gateway (not in upstream CivetWeb
		 * 1.16; gateway/README.md, "CivetWeb"): "tcp_notsent_lowat" caps the
		 * bytes that may wait unsent in the kernel for this connection, so
		 * that a slow client's backlog stays in the application's own queue,
		 * where it can be dropped, instead of in a send buffer of megabytes.
		 * TCP_NOTSENT_LOWAT where the system has it (Linux, macOS); elsewhere
		 * (Windows) the send buffer's size. 0 or no value: the system's own. */
		if (ctx->dd.config[CONFIG_TCP_NOTSENT_LOWAT] != NULL) {
			int unsent = atoi(ctx->dd.config[CONFIG_TCP_NOTSENT_LOWAT]);
			if (unsent > 0) {
#if defined(TCP_NOTSENT_LOWAT)
				int r = setsockopt(so.sock,
				                   IPPROTO_TCP,
				                   TCP_NOTSENT_LOWAT,
				                   (SOCK_OPT_TYPE)&unsent,
				                   sizeof(unsent));
#else
				int r = setsockopt(so.sock,
				                   SOL_SOCKET,
				                   SO_SNDBUF,
				                   (SOCK_OPT_TYPE)&unsent,
				                   sizeof(unsent));
#endif
				if (r != 0) {
					mg_cry_ctx_internal(
					    ctx,
					    "%s: setsockopt(tcp_notsent_lowat %d) failed: %s",
					    __func__,
					    unsent,
					    strerror(ERRNO));
				}
			}
		}
"""),
])

edit("gateway/CMakeLists.txt", [
    ("""# CivetWeb (MIT licence): HTTP, files and WebSocket, without TLS, CGI, Lua or server-side includes.
""", """# CivetWeb (MIT licence): HTTP, files and WebSocket, without TLS, CGI, Lua or server-side includes. One local change:
# the option tcp_notsent_lowat (README.md, "CivetWeb").
"""),
])

edit("gateway/src/gw.h", [
    ("""constexpr double kSeriesMaxAge = 2.0;             // s a time series may wait for a page, by default (--series-age)
""", """constexpr double kSeriesMaxAge = 2.0;             // s a time series may wait for a page, by default (--series-age)
constexpr int kTcpUnsent = 131072;                // bytes a page's socket may hold unsent in the kernel (--tcp-unsent)
"""),
])

edit("gateway/src/server.h", [
    ("""// The age limit of the time series in each page's queue (--series-age, interfaces.md, Section 8.11): seconds, 0 for
// none; for the pages that connect after the call.
void server_set_series_age(double seconds);
""", """// The age limit of the time series in each page's queue (--series-age, interfaces.md, Section 8.11): seconds, 0 for
// none; for the pages that connect after the call.
void server_set_series_age(double seconds);
// The bytes a connection's socket may hold unsent in the kernel (--tcp-unsent; CivetWeb's local option
// tcp_notsent_lowat), 0 for the system's own; before server_start.
void server_set_tcp_unsent(int bytes);
"""),
])

edit("gateway/src/server.cpp", [
    ("""bool server_start(const char* host, int port, const char* dir, char* err, size_t errlen) {
    g_web_dir = dir;
    mg_init_library(0);
    char ports[96];
    std::snprintf(ports, sizeof(ports), "%s:%d", host, port);
""", """static int g_tcp_unsent = kTcpUnsent;  // --tcp-unsent: bytes a socket may hold unsent in the kernel, 0 the system's

void server_set_tcp_unsent(int bytes) { g_tcp_unsent = bytes > 0 ? bytes : 0; }

bool server_start(const char* host, int port, const char* dir, char* err, size_t errlen) {
    g_web_dir = dir;
    mg_init_library(0);
    char ports[96];
    std::snprintf(ports, sizeof(ports), "%s:%d", host, port);
    char unsent[24];
    std::snprintf(unsent, sizeof(unsent), "%d", g_tcp_unsent);
"""),
    ("""                             "tcp_nodelay",  // a small message is sent at once, not after the last one's ACK
                             "1",
                             nullptr};
""", """                             "tcp_nodelay",  // a small message is sent at once, not after the last one's ACK
                             "1",
                             // a slow page's backlog stays in its queue, where time series can be dropped, instead of
                             // megabytes in the kernel's send buffer (interfaces.md, Section 8.11; CivetWeb's local option)
                             "tcp_notsent_lowat",
                             unsent,
                             nullptr};
"""),
])

edit("gateway/src/main.cpp", [
    ("""    double fps = 30.0, persist_rate = 10.0, series_age = kSeriesMaxAge;
""", """    double fps = 30.0, persist_rate = 10.0, series_age = kSeriesMaxAge, tcp_unsent = kTcpUnsent;
"""),
    ("""        else if (a == "--series-age" && i + 1 < argc) series_age = std::atof(argv[++i]);
""", """        else if (a == "--series-age" && i + 1 < argc) series_age = std::atof(argv[++i]);
        else if (a == "--tcp-unsent" && i + 1 < argc) tcp_unsent = std::atof(argv[++i]);
"""),
    ("""                        "[--persist-rate 10] [--series-age 2] [--web DIR]\\n"
""", """                        "[--persist-rate 10] [--series-age 2] [--tcp-unsent 131072] [--web DIR]\\n"
"""),
    ("""    server_set_series_age(series_age);
""", """    server_set_series_age(series_age);
    // The bytes a page's socket may hold unsent in the kernel: a slow page's backlog then stays in the gateway's queue,
    // where the age limit and the budget act (interfaces.md, Section 8.11).
    if (!(tcp_unsent >= 0.0 && tcp_unsent <= 16777216.0)) {
        std::printf("--tcp-unsent %g: the bytes a page's socket may hold unsent must lie from 0 (the system's own) to "
                    "16777216\\n", tcp_unsent);
        return 2;
    }
    server_set_tcp_unsent(static_cast<int>(tcp_unsent));
"""),
])

edit("gateway/README.md", [
    ("""gateway [--local-only | --host 0.0.0.0] [--port 8765] [--fps 30] [--persist-rate 10] [--series-age 2] [--web DIR]
""", """gateway [--local-only | --host 0.0.0.0] [--port 8765] [--fps 30] [--persist-rate 10] [--series-age 2]
        [--tcp-unsent 131072] [--web DIR]
"""),
    ("""- `--web`: the folder of the pages.""", """- `--tcp-unsent`: the bytes a page's connection may hold unsent in the operating system's send buffer, 131072 (128
  KiB) by default, 0 for the system's own, at most 16777216. Without a cap Linux lets a slow page's socket take
  megabytes, which the gateway counts as sent, so that neither the age limit nor the budget can act: measured, 2.5 MB
  waiting there for a page that read at 0.5 Mbit/s, 40 s of delay. With the cap a slow page's backlog stays in the
  gateway's queue. It is TCP_NOTSENT_LOWAT on Linux and macOS, which leaves the bytes in flight free, so a fast link
  is not slowed; on Windows it sets the send buffer's size instead (CivetWeb's option `tcp_notsent_lowat`, below).
- `--web`: the folder of the pages."""),
    ("""## Style
""", """## CivetWeb

`third_party/civetweb` is CivetWeb 1.16 (MIT licence, its `LICENSE.md` beside it) with one local change: the option
`tcp_notsent_lowat`, which `accept_new_connection` in `civetweb.c` sets on every accepted connection, after
`tcp_nodelay` (a block marked "Local change of the sound-card gateway", the option's line in `config_options` and its
entry in the enum before it). A number of bytes above 0 sets TCP_NOTSENT_LOWAT where the system has it (Linux, macOS)
and the send buffer's size (SO_SNDBUF) elsewhere (Windows); no value or 0 leaves the system's own. The gateway passes
`--tcp-unsent` to it. A newer CivetWeb needs the change made again.

## Style
"""),
])
