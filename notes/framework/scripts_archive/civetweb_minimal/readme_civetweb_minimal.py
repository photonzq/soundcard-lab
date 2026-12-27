"""This section's heading, its note on the edits made by hand, and its rows after civetweb_guards.py's, in the index.
Refuses unless each anchor occurs once; keeps CRLF. Argument: this index's path.
"""
import sys

p = sys.argv[1]
t = open(p, encoding="utf-8", newline="").read()
old_head = "## CivetWeb's build switches for a smaller gateway (`civetweb_minimal/`)\r\n"
new_head = ("## CivetWeb without access to files, and the gateway's own download sender (`civetweb_minimal/`, plan "
            "Section 168)\r\n\r\n"
            "`gateway/src/server.cpp`'s `http_send_download` and its declaration in `server.h`, `gateway/CMakeLists.txt`, "
            "the two files of `gateway/civetweb_local/` and the licence page's sentence in `packaging/web_licenses.cmake` "
            "were written by hand; the scripts below made the other edits and the checks.\r\n")
anchor = ("and/or `NO_FILESYSTEMS`; unknown macros are printed, not guessed. Reads only. Argument: the path of "
          "`civetweb.c`. | Check |\r\n")
rows = [
    "| `civetweb_minimal/edit_download_callers.py` | The three downloads of the data folder's files (`files.cpp`'s "
    "`files_download_route` and `data_file_route`, `record_web.cpp`'s `download`) moved from CivetWeb's "
    "`mg_send_mime_file2` to the gateway's `http_send_download`. Run from the repository root. | Historical |",
    "| `civetweb_minimal/edit_files_check_ranges.py` | `files_check.cpp`: its HTTP helper sends extra headers and keeps "
    "the reply's headers, and the downloads are checked for one byte range in each form, unsatisfiable and ignored "
    "ranges, If-Range and HEAD, on a file whose name is not ASCII. Run from the repository root. | Historical |",
    "| `civetweb_minimal/build_gateway_checks.ps1` | Builds the gateway and every gateway check in the msvc-release "
    "preset with Visual Studio's tools, counts the compiler's warnings, and runs every check program as `build.ps1 "
    "-RunChecks` does. Argument: `-Root`, the repository root. | Check |",
    "| `civetweb_minimal/binary_scan.py` | Each program's size, and the counts in it of MD5's constants T1 to T3 "
    "(RFC 1321, Section 3.4), SHA-1's round constants (FIPS 180-4, Section 4.2.1) and three strings (`.htpasswd`, "
    "CivetWeb's message on ranges of gzipped files, `Sec-WebSocket-Accept`). Arguments: the programs' paths. | Check |",
    "| `civetweb_minimal/edit_readmes.py` | `licenses/README.txt` without MD5 and with SHA-1's use named; "
    "`gateway/README.md`'s section \"CivetWeb\" with the two switches, the external log functions, the download sender "
    "and the linker's removal of unused code. Argument: the repository root. | Historical |",
    "| `civetweb_minimal/section168.md` | Plan Section 168 as committed: why SHA-1 and MD5 are in CivetWeb, what the two "
    "switches remove (Table 393), the download sender, the external log functions and the link, the two texts, the "
    "checks added, and what ran and what remains. | Historical |",
    "| `civetweb_minimal/append_section_168.py` | Appends `section168.md` at the end of the plan, refusing unless the "
    "last section is 167 and Section 168 is absent. Argument: the plan's path. | Historical |",
    "| `civetweb_minimal/readme_civetweb_minimal.py` | This section's heading, its note and these rows. Argument: this "
    "index's path. | Historical |",
]
for a in (old_head, anchor):
    if t.count(a) != 1:
        sys.exit(f"refused: an anchor found {t.count(a)} times: {a[:60]!r}")
t = t.replace(old_head, new_head).replace(anchor, anchor + "\r\n".join(rows) + "\r\n")
with open(p, "w", encoding="utf-8", newline="") as f:
    f.write(t)
print("rows added")
