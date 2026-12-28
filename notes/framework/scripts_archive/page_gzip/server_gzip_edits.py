"""gzip for the pages' files (framework_plan.md, Section 43.3, item 2; interfaces.md, Section 8.11), the user's choice
once the packages linked zlib-ng: http_send_file's choices (status, headers, body) move into http_file_reply, which
needs no connection, so that the checks can drive it, and which sends a compressible file's gzip form (page_gzip.h)
to a browser that accepts it, with that form's own entity tag and "Vary: Accept-Encoding". Each edit is made on
HEAD's text and must match once; a file whose working copy differs from HEAD is not touched. Run from the repository
root.
"""
import subprocess
import sys
from pathlib import Path

OLD_SEND_FILE = '''// A file of the pages: every caller serves one (the page routes and /static/). It carries a validator, an entity tag
// from its size and modification time, and a request that already holds this version (If-None-Match) gets 304 Not
// Modified without the file, so that a page opened again over a slow link asks for each file but loads none that did
// not change (interfaces.md, Section 8.11). The callers' "Cache-Control: no-store" (so that an edited page is never
// shown from a cache) is served as no-cache, which with the validator does the same: the browser may keep the file but
// asks every time, and an edited file has a new tag. Other headers, such as the fonts' max-age, are kept.
void http_send_file(mg_connection* conn, const std::string& path, const char* extra_headers) {
    static const char kNoStore[] = "Cache-Control: no-store\\r\\n";
    std::string headers = extra_headers ? extra_headers : "";
    const size_t at = headers.find(kNoStore);
    if (at != std::string::npos) headers.replace(at, sizeof(kNoStore) - 1, "Cache-Control: no-cache\\r\\n");
    std::string etag;
    if (http_etag_of(path, &etag)) {
        headers += "ETag: " + etag + "\\r\\n";
        if (http_etag_matches(mg_get_header(conn, "If-None-Match"), etag)) {
            // no Content-Length: a 304's would have to be the file's (RFC 9110, Section 8.6)
            mg_printf(conn, "HTTP/1.1 304 Not Modified\\r\\nConnection: close\\r\\n%s\\r\\n", headers.c_str());
            return;
        }
    }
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
    http_send(conn, 200, mime_type(path), body, headers.c_str());
}
'''

NEW_SEND_FILE = '''// A file of the pages: every caller serves one (the page routes and /static/). It carries a validator, an entity tag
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
    static const char kNoStore[] = "Cache-Control: no-store\\r\\n";
    HttpFileReply r;
    r.content_type = mime_type(path);
    r.headers = extra_headers ? extra_headers : "";
    const size_t at = r.headers.find(kNoStore);
    if (at != std::string::npos) r.headers.replace(at, sizeof(kNoStore) - 1, "Cache-Control: no-cache\\r\\n");
    const bool gz_type = page_gzip_available() && page_gzip_type(r.content_type);
    if (gz_type) r.headers += "Vary: Accept-Encoding\\r\\n";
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
        r.headers += "ETag: " + tag + "\\r\\n";
        if (http_etag_matches(if_none_match, tag)) {
            r.status = 304;
            r.body.clear();
            return r;
        }
    }
    if (use_gz) {
        r.headers += "Content-Encoding: gzip\\r\\n";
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
        mg_printf(conn, "HTTP/1.1 304 Not Modified\\r\\nConnection: close\\r\\n%s\\r\\n", r.headers.c_str());
        return;
    }
    if (r.status != 200) {
        http_not_found(conn);
        return;
    }
    http_send(conn, 200, r.content_type, r.body, r.headers.c_str());
}
'''

EDITS = {
    "gateway/src/server.cpp": [
        (OLD_SEND_FILE, NEW_SEND_FILE),
    ],
    "gateway/src/gw.h": [
        ("// Whether a request's If-None-Match (a list of entity tags, or \"*\") names the tag (weak comparison, RFC 9110 8.8.3.2).\n"
         "bool http_etag_matches(const char* if_none_match, const std::string& etag);\n",
         "// Whether a request's If-None-Match (a list of entity tags, or \"*\") names the tag (weak comparison, RFC 9110 8.8.3.2).\n"
         "bool http_etag_matches(const char* if_none_match, const std::string& etag);\n"
         "// The answer to a request for a file of the pages, which http_send_file writes (server.cpp) and the checks call:\n"
         "// 200 with the file, or with its gzip form and \"Content-Encoding: gzip\" for a browser whose Accept-Encoding takes\n"
         "// it (page_gzip.h); 304 when If-None-Match names the version that would be sent; 404 without a file. headers: the\n"
         "// extra headers given (\"Cache-Control: no-store\" served as no-cache), then Vary, ETag and Content-Encoding as they\n"
         "// apply, each line ending in \\r\\n.\n"
         "struct HttpFileReply {\n"
         "    int status = 404;\n"
         "    const char* content_type = \"text/plain\";\n"
         "    std::string headers;\n"
         "    std::string body;\n"
         "};\n"
         "HttpFileReply http_file_reply(const std::string& path, const char* extra_headers, const char* accept_encoding,\n"
         "                              const char* if_none_match);\n"),
    ],
}

INCLUDE_AFTER = '#include "listen_address.h"\n'


def main():
    new = {}
    for path, edits in EDITS.items():
        head = subprocess.run(["git", "--no-optional-locks", "show", f"HEAD:{path}"], capture_output=True,
                              check=True).stdout.decode("utf-8").replace("\r\n", "\n")
        work = Path(path).read_bytes()
        if b"\x00" in work or work.decode("utf-8").replace("\r\n", "\n") != head:
            sys.exit(f"{path}: the working file differs from HEAD; nothing written")
        text = head
        for old, rep in edits:
            n = text.count(old)
            if n != 1:
                sys.exit(f"{path}: {n} matches for {old[:70]!r}; nothing written")
            text = text.replace(old, rep)
        new[path] = (text, b"\r\n" in work)
    # page_gzip.h among server.cpp's own includes, in their order (after listen_address.h)
    text, crlf = new["gateway/src/server.cpp"]
    if text.count(INCLUDE_AFTER) != 1:
        sys.exit("server.cpp: listen_address.h's include not found once; nothing written")
    new["gateway/src/server.cpp"] = (text.replace(INCLUDE_AFTER, INCLUDE_AFTER + '#include "page_gzip.h"\n'), crlf)
    for path, (text, crlf) in new.items():
        Path(path).write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
        print("written", path)


if __name__ == "__main__":
    main()
