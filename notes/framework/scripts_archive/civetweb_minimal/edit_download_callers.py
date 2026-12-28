"""The three downloads of the data folder's files moved from CivetWeb's mg_send_mime_file2, which a CivetWeb built with
NO_FILESYSTEMS lacks, to the gateway's own http_send_download (server.cpp): files_download_route and data_file_route in
gateway/src/files.cpp, and download() in gateway/src/record_web.cpp. Refuses unless each passage occurs once; keeps
the files' CRLF line ends. Run from the repository root.
"""

EDITS = {
    "gateway/src/files.cpp": [
        ("    mg_send_mime_file2(conn, p.c_str(), mime_type(p), attachment(path_name(p)).c_str());\r\n    return 200;\r\n}"
         "\r\n\r\n// ---- the user's files",
         "    return http_send_download(conn, p, mime_type(p), attachment(path_name(p)).c_str());\r\n}\r\n\r\n"
         "// ---- the user's files"),
        ("    mg_send_mime_file2(conn, p.c_str(), mime_type(p), attachment(path_name(p)).c_str());\r\n    return 200;\r\n}"
         "\r\n\r\n// An uploaded file's name",
         "    return http_send_download(conn, p, mime_type(p), attachment(path_name(p)).c_str());\r\n}\r\n\r\n"
         "// An uploaded file's name"),
    ],
    "gateway/src/record_web.cpp": [
        ("    mg_send_mime_file2(conn, path.c_str(), mime, headers.c_str());\r\n",
         "    http_send_download(conn, path, mime, headers.c_str());\r\n"),
    ],
}

for path, edits in EDITS.items():
    text = open(path, "rb").read().decode("utf-8")
    for old, new in edits:
        if text.count(old) != 1:
            raise SystemExit(f"refused: {path}: a passage found {text.count(old)} times: {old[:60]!r}")
        text = text.replace(old, new)
    open(path, "wb").write(text.encode("utf-8"))
    print("edited", path)
