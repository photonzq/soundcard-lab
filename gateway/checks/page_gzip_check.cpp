// Checks of the pages' files compressed by gzip (gateway/src/page_gzip.h, http_file_reply in server.cpp;
// notes/framework/interfaces.md, Section 8.11; framework_plan.md, Section 43.3, item 2). No socket, no engine: the
// answers are made for files the check writes into the folder it runs in and removes at the end.
//   1. Accept-Encoding read as RFC 9110, Section 12.5.3 reads it: gzip and x-gzip in any case, "*", the weights, a
//      refusal by q=0, and codings that only begin like gzip.
//   2. The media types compressed (text, scripts, style sheets, JSON, SVG) and those not (fonts, pictures, archives).
//   3. The gzip form's entity tag.
//   4. With zlib-ng: a script asked for with gzip comes compressed, with Content-Encoding, Vary and its own tag, and
//      unpacks to the file; asked again it is not compressed again; If-None-Match with that tag gives 304; without
//      gzip the file comes as it is with its own tag (and its 304); the other form's tag does not give 304; an edited
//      file has a new tag and is compressed anew; a file that gzip would not shorten goes as it is; a font goes as it
//      is with its max-age; a missing file gives 404. Without zlib-ng: no file is compressed and no answer has Vary.
// Each check prints ok or FAIL, its name, the value and the reference; at the end the number that failed, and exit
// code 1 if any failed.
#include <chrono>
#include <cstdio>
#include <string>
#include <thread>

#include "gw.h"
#include "page_gzip.h"

static int g_checks = 0, g_failed = 0;

static void check(const std::string& name, const std::string& value, const std::string& reference) {
    ++g_checks;
    const bool ok = value == reference;
    if (!ok) ++g_failed;
    std::printf("%s  %s: value %s, reference %s\n", ok ? "ok  " : "FAIL", name.c_str(), value.c_str(),
                reference.c_str());
}

static void check_bool(const std::string& name, bool value, bool reference) {
    check(name, value ? "true" : "false", reference ? "true" : "false");
}

static bool has(const std::string& headers, const std::string& line) { return headers.find(line) != std::string::npos; }

static std::string header_value(const std::string& headers, const std::string& name) {
    const size_t at = headers.find(name + ": ");
    if (at == std::string::npos) return "";
    const size_t end = headers.find("\r\n", at);
    return headers.substr(at + name.size() + 2, end - at - name.size() - 2);
}

static bool write_file(const char* path, const std::string& text) {
    FILE* f = std::fopen(path, "wb");
    if (f == nullptr) return false;
    std::fwrite(text.data(), 1, text.size(), f);
    std::fclose(f);
    return true;
}

static void accept_encoding() {
    std::printf("-- 1. Accept-Encoding\n");
    struct Case {
        const char* header;
        bool taken;
    } cases[] = {{"gzip", true},
                 {"gzip, deflate, br, zstd", true},
                 {"GZip", true},
                 {"x-gzip", true},
                 {"deflate, br", false},
                 {"*", true},
                 {"identity", false},
                 {"gzip;q=0", false},
                 {"gzip ; q=0.000", false},
                 {"gzip;q=0.5", true},
                 {"br;q=1.0, gzip;q=0.001", true},
                 {"*;q=0, gzip", true},
                 {"gzip;q=0, *", false},
                 {"gzipx, gzi", false},
                 {"", false}};
    for (const Case& c : cases) check_bool(std::string("\"") + c.header + "\"", page_gzip_accepted(c.header), c.taken);
    check_bool("absent", page_gzip_accepted(nullptr), false);
}

static void types_and_tag() {
    std::printf("-- 2. The media types compressed\n");
    for (const char* t : {"text/html; charset=utf-8", "text/javascript; charset=utf-8", "text/css; charset=utf-8",
                          "application/json", "image/svg+xml", "text/plain; charset=utf-8"})
        check_bool(t, page_gzip_type(t), true);
    for (const char* t : {"font/woff2", "font/ttf", "image/png", "application/zip", "audio/wav",
                          "application/octet-stream"})
        check_bool(t, page_gzip_type(t), false);
    std::printf("-- 3. The gzip form's entity tag\n");
    check("\"3-1f\"", page_gzip_tag("\"3-1f\""), "\"3-1f-gz\"");
}

static std::string script_text(int variant) {
    std::string s;
    for (int i = 0; i < 400; ++i)
        s += "function f" + std::to_string(i) + "(x) { return x * " + std::to_string(variant) + " + " +
             std::to_string(i % 7) + "; }  // a line of the page's script\n";
    return s;
}

static void replies() {
    const char* js = "page_gzip_check.js";
    const char* tiny = "page_gzip_check.txt";
    const char* font = "page_gzip_check.woff2";
    const std::string text0 = script_text(1), text1 = script_text(2);
    write_file(js, text0);
    write_file(tiny, "ab");
    write_file(font, std::string("wOF2\x00\x01\x02\x03 a font's bytes", 22));
    const char* no_store = "Cache-Control: no-store\r\n";
    const char* gzip = "gzip, deflate, br, zstd";
    if (!page_gzip_available()) {
        std::printf("-- 4. Built without zlib-ng: the files go as they are\n");
        const HttpFileReply r = http_file_reply(js, no_store, gzip, nullptr);
        check("200", std::to_string(r.status), "200");
        check_bool("the file as it is", r.body == text0, true);
        check_bool("no Content-Encoding, no Vary", has(r.headers, "Content-Encoding") || has(r.headers, "Vary"), false);
    } else {
        std::printf("-- 4. The answers, with zlib-ng\n");
        const unsigned long made0 = page_gzip_made();
        const HttpFileReply a = http_file_reply(js, no_store, gzip, nullptr);
        check("a script asked for with gzip: 200", std::to_string(a.status), "200");
        check_bool("  Content-Encoding: gzip", has(a.headers, "Content-Encoding: gzip\r\n"), true);
        check_bool("  Vary: Accept-Encoding", has(a.headers, "Vary: Accept-Encoding\r\n"), true);
        check_bool("  no-store served as no-cache", has(a.headers, "Cache-Control: no-cache\r\n"), true);
        const std::string tag_gz = header_value(a.headers, "ETag");
        check_bool("  its own tag, ending in -gz\"",
                   tag_gz.size() > 4 && tag_gz.compare(tag_gz.size() - 4, 4, "-gz\"") == 0, true);
        std::string unpacked;
        check_bool("  unpacks", page_gunzip(a.body, &unpacked), true);
        check_bool("  to the file", unpacked == text0, true);
        check_bool("  shorter than the file (" + std::to_string(a.body.size()) + " of " + std::to_string(text0.size()) +
                       " bytes)", a.body.size() < text0.size(), true);
        check("  compressed once", std::to_string(page_gzip_made() - made0), "1");
        const HttpFileReply b = http_file_reply(js, no_store, gzip, nullptr);
        check_bool("asked again: the same bytes", b.body == a.body && b.status == 200, true);
        check("  not compressed again", std::to_string(page_gzip_made() - made0), "1");
        const HttpFileReply c = http_file_reply(js, no_store, gzip, tag_gz.c_str());
        check("If-None-Match with the gzip form's tag: 304", std::to_string(c.status), "304");
        check_bool("  no body, the tag and Vary", c.body.empty() && header_value(c.headers, "ETag") == tag_gz &&
                                                     has(c.headers, "Vary: Accept-Encoding\r\n"), true);
        const HttpFileReply d = http_file_reply(js, no_store, nullptr, nullptr);
        check("no Accept-Encoding: 200", std::to_string(d.status), "200");
        check_bool("  the file as it is", d.body == text0, true);
        check_bool("  no Content-Encoding, Vary kept", !has(d.headers, "Content-Encoding") &&
                                                          has(d.headers, "Vary: Accept-Encoding\r\n"), true);
        const std::string tag = header_value(d.headers, "ETag");
        check("  the file's own tag", page_gzip_tag(tag), tag_gz);
        check("If-None-Match with the file's tag, without gzip: 304",
              std::to_string(http_file_reply(js, no_store, "identity", tag.c_str()).status), "304");
        const HttpFileReply e = http_file_reply(js, no_store, gzip, tag.c_str());
        check_bool("the file's tag while gzip is taken: 200 and the gzip form",
                   e.status == 200 && e.body == a.body, true);
        std::this_thread::sleep_for(std::chrono::milliseconds(50));
        write_file(js, text1);
        const HttpFileReply f = http_file_reply(js, no_store, gzip, tag_gz.c_str());
        check("the file edited: 200, not 304", std::to_string(f.status), "200");
        check_bool("  a new tag", header_value(f.headers, "ETag") != tag_gz, true);
        check("  compressed anew", std::to_string(page_gzip_made() - made0), "2");
        check_bool("  unpacks to the edited file", page_gunzip(f.body, &unpacked) && unpacked == text1, true);
        const HttpFileReply g = http_file_reply(tiny, no_store, gzip, nullptr);
        check_bool("a file gzip would not shorten (2 bytes): as it is, its own tag, Vary",
                   g.status == 200 && g.body == "ab" && !has(g.headers, "Content-Encoding") &&
                       header_value(g.headers, "ETag").find("-gz") == std::string::npos &&
                       has(g.headers, "Vary: Accept-Encoding\r\n"), true);
        const HttpFileReply h = http_file_reply(font, "Cache-Control: max-age=86400\r\n", gzip, nullptr);
        check_bool("a font: as it is, no Vary, max-age kept",
                   h.status == 200 && h.body.size() == 22 && !has(h.headers, "Content-Encoding") &&
                       !has(h.headers, "Vary") && has(h.headers, "Cache-Control: max-age=86400\r\n"), true);
        check("a missing file: 404",
              std::to_string(http_file_reply("page_gzip_check_none.js", no_store, gzip, nullptr).status), "404");
    }
    std::remove(js);
    std::remove(tiny);
    std::remove(font);
}

int main() {
    std::printf("page_gzip_check: zlib-ng %s\n", page_gzip_available() ? "linked" : "not linked");
    accept_encoding();
    types_and_tag();
    replies();
    std::printf("%d of %d checks failed\n", g_failed, g_checks);
    return g_failed == 0 ? 0 : 1;
}
