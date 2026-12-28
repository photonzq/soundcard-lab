"""gateway/checks/files_check.cpp: its HTTP helper sends extra request headers and keeps every reply header, and the
data folder's downloads are checked for what http_send_download (server.cpp) gives in place of CivetWeb's
mg_send_mime_file2: the whole file with Accept-Ranges, Content-Length, an entity tag and Last-Modified; one byte range
in each of RFC 9110's three forms (206 with Content-Range), ranges that cannot be satisfied (416, "bytes */16"), the
headers it ignores (several ranges, an invalid range, another unit: 200 with the whole file), If-Range with the entity
tag (206), another tag and a date (200), and HEAD with and without a range; on a file whose name is not ASCII, which
the gateway must open through its wide name on Windows. Refuses unless each passage occurs once; keeps CRLF.
Run from the repository root.
"""

PATH = "gateway/checks/files_check.cpp"

EDITS = [
    # the header comment
    ("//      files.folder_message (the deletions), their levels and their tags by the requesting page, one line left alone\n"
     "//      by a reply on the other (the reference's deletion steps were edited by hand for this split, ui_audit.md FIL-10);\n",
     "//      files.folder_message (the deletions), their levels and their tags by the requesting page, one line left alone\n"
     "//      by a reply on the other (the reference's deletion steps were edited by hand for this split, ui_audit.md FIL-10);\n"
     "//      the downloads of the data folder's files with one byte range, If-Range and HEAD (server.cpp,\n"
     "//      http_send_download), on a file whose name is not ASCII;\n"),
    ("#include <limits>\n#include <string>\n", "#include <limits>\n#include <map>\n#include <string>\n"),
    # the helper
    ("struct Reply {\n    int status = 0;\n    std::string body, attachment;\n};\n\n"
     "static Reply http(int port, const char* method, const std::string& path) {\n",
     "struct Reply {\n    int status = 0;\n    std::string body, attachment;\n"
     "    std::map<std::string, std::string> headers;  // by name as sent\n};\n\n"
     "// A reply header, \"\" when absent.\n"
     "static std::string header(const Reply& r, const char* name) {\n"
     "    const auto it = r.headers.find(name);\n"
     "    return it == r.headers.end() ? std::string() : it->second;\n"
     "}\n\n"
     "// A request with headers, each line ending in CRLF, added to the request's own.\n"
     "static Reply http(int port, const char* method, const std::string& path, const std::string& headers = \"\") {\n"),
    ("                                   \"%s %s HTTP/1.0\\r\\nHost: localhost\\r\\nContent-Length: 0\\r\\nConnection: close\\r\\n\\r\\n\",\n"
     "                                   method, path.c_str());\n",
     "                                   \"%s %s HTTP/1.0\\r\\nHost: localhost\\r\\n%s\"\n"
     "                                   \"Content-Length: 0\\r\\nConnection: close\\r\\n\\r\\n\",\n"
     "                                   method, path.c_str(), headers.c_str());\n"),
    ("        for (int i = 0; i < info->num_headers; ++i)\n"
     "            if (std::strcmp(info->http_headers[i].name, \"Content-Disposition\") == 0)\n"
     "                out.attachment = info->http_headers[i].value;\n",
     "        for (int i = 0; i < info->num_headers; ++i) {\n"
     "            out.headers[info->http_headers[i].name] = info->http_headers[i].value;\n"
     "            if (std::strcmp(info->http_headers[i].name, \"Content-Disposition\") == 0)\n"
     "                out.attachment = info->http_headers[i].value;\n"
     "        }\n"),
    # the checks, after the download from a folder of the program's
    ("    check_int(\"a download from a folder of the program's: HTTP status\",\n"
     "              http(port, \"GET\", \"/api/data/file/presets/bench.json\").status, 404);\n",
     "    check_int(\"a download from a folder of the program's: HTTP status\",\n"
     "              http(port, \"GET\", \"/api/data/file/presets/bench.json\").status, 404);\n"
     "    // A download as the gateway sends it (server.cpp, http_send_download; framework_plan.md, Section 168): one byte\n"
     "    // range (RFC 9110, Section 14), If-Range and HEAD, on a file whose name is not ASCII (a u with diaeresis and a\n"
     "    // sharp s, in UTF-8), which Windows opens by its wide name. The status, the body and Content-Range, each after a\n"
     "    // space.\n"
     "    {\n"
     "        const std::string rname = \"Gr\\xC3\\xBC\\xC3\\x9F\" \"e range.bin\";\n"
     "        const std::string rpath = path_join(path_join(data, \"sounds\"), rname);\n"
     "        std::string werr;\n"
     "        check_int(\"a file for the ranges written (1 = yes)\", write_text(rpath, \"0123456789abcdef\", &werr) ? 1 : 0, 1);\n"
     "        const std::string url = \"/api/data/file/sounds/\" + url_encode(rname);\n"
     "        const Reply whole = http(port, \"GET\", url);\n"
     "        check_text(\"a download: status, body, Accept-Ranges, Content-Length\",\n"
     "                   std::to_string(whole.status) + \" \" + whole.body + \" \" + header(whole, \"Accept-Ranges\") + \" \" +\n"
     "                       header(whole, \"Content-Length\"),\n"
     "                   \"200 0123456789abcdef bytes 16\");\n"
     "        const std::string etag = header(whole, \"ETag\"), modified = header(whole, \"Last-Modified\");\n"
     "        check_int(\"  it carries an entity tag, Last-Modified and Date (1 = all)\",\n"
     "                  !etag.empty() && !modified.empty() && !header(whole, \"Date\").empty() ? 1 : 0, 1);\n"
     "        const auto ranged = [&](const std::string& headers) {\n"
     "            const Reply r = http(port, \"GET\", url, headers);\n"
     "            return std::to_string(r.status) + \" \" + r.body + \" \" + header(r, \"Content-Range\");\n"
     "        };\n"
     "        const char* const cases[][2] = {\n"
     "            {\"bytes=2-5\", \"206 2345 bytes 2-5/16\"},\n"
     "            {\"bytes=10-\", \"206 abcdef bytes 10-15/16\"},\n"
     "            {\"bytes=-3\", \"206 def bytes 13-15/16\"},\n"
     "            {\"bytes=12-100\", \"206 cdef bytes 12-15/16\"},\n"
     "            {\"BYTES=0-0\", \"206 0 bytes 0-0/16\"},\n"
     "            {\"bytes=16-\", \"416  bytes */16\"},\n"
     "            {\"bytes=-0\", \"416  bytes */16\"},\n"
     "            {\"bytes=5-2\", \"200 0123456789abcdef \"},\n"
     "            {\"bytes=0-1,4-5\", \"200 0123456789abcdef \"},\n"
     "            {\"items=0-1\", \"200 0123456789abcdef \"},\n"
     "        };\n"
     "        for (const auto& c : cases)\n"
     "            check_text(std::string(\"  Range: \") + c[0], ranged(std::string(\"Range: \") + c[0] + \"\\r\\n\"), c[1]);\n"
     "        check_text(\"  Range with If-Range of its entity tag\", ranged(\"Range: bytes=2-5\\r\\nIf-Range: \" + etag + \"\\r\\n\"),\n"
     "                   \"206 2345 bytes 2-5/16\");\n"
     "        check_text(\"  Range with If-Range of another tag\", ranged(\"Range: bytes=2-5\\r\\nIf-Range: \\\"0-0\\\"\\r\\n\"),\n"
     "                   \"200 0123456789abcdef \");\n"
     "        check_text(\"  Range with If-Range of a date\", ranged(\"Range: bytes=2-5\\r\\nIf-Range: \" + modified + \"\\r\\n\"),\n"
     "                   \"200 0123456789abcdef \");\n"
     "        const Reply head = http(port, \"HEAD\", url), head_ranged = http(port, \"HEAD\", url, \"Range: bytes=2-5\\r\\n\");\n"
     "        check_text(\"  HEAD, without and with a Range: status, body, Content-Length, Content-Range\",\n"
     "                   std::to_string(head.status) + \" \" + head.body + \" \" + header(head, \"Content-Length\") + \" | \" +\n"
     "                       std::to_string(head_ranged.status) + \" \" + header(head_ranged, \"Content-Length\") + \" \" +\n"
     "                       header(head_ranged, \"Content-Range\"),\n"
     "                   \"200  16 | 200 16 \");\n"
     "        path_unlink(rpath);\n"
     "    }\n"),
]

text = open(PATH, "rb").read().decode("utf-8")
crlf = "\r\n" in text
body = text.replace("\r\n", "\n")
for old, new in EDITS:
    if body.count(old) != 1:
        raise SystemExit(f"refused: a passage found {body.count(old)} times: {old[:70]!r}")
    body = body.replace(old, new)
open(PATH, "wb").write((body.replace("\n", "\r\n") if crlf else body).encode("utf-8"))
print("edited", PATH)
