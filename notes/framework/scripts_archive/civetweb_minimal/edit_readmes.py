"""The two READMEs after CivetWeb was built without file access (framework_plan.md, Section 168).

licenses/README.txt: MD5 left out of the acknowledgement, since the programs no longer contain it (binary_scan.py finds
none of its constants); SHA-1 named for what it does, the WebSocket handshake.
gateway/README.md, section "CivetWeb": the build switches NO_FILES and NO_FILESYSTEMS, the error function that civetweb.c
then takes from civetweb_local/ (not a change to civetweb.c), the gateway's own download sender, and the linker's
removal of the code nothing calls.
Keeps each file's line ends; refuses unless each passage occurs once. Argument: the repository root.
"""
import os
import sys

README_TXT = [
    ("CivetWeb compiles in Steve Reid's SHA-1, which is in the public domain, and L. Peter Deutsch's MD5 (zlib-style licence,\n"
     "Aladdin Enterprises), both for the WebSocket handshake. The spectrogram's colour maps viridis, magma, inferno and\n"
     "plasma (N. J. Smith, S. van der Walt, E. Firing) and cividis (J. R. Nunez, C. R. Anderton, R. S. Renslow) are copied\n"
     "from matplotlib; their authors placed them in the public domain (CC0).\n",
     "CivetWeb compiles in Steve Reid's SHA-1, which is in the public domain, for the WebSocket handshake. The spectrogram's\n"
     "colour maps viridis, magma, inferno and plasma (N. J. Smith, S. van der Walt, E. Firing) and cividis (J. R. Nunez,\n"
     "C. R. Anderton, R. S. Renslow) are copied from matplotlib; their authors placed them in the public domain (CC0).\n"),
]

GATEWAY_README = [
    ("made again. CivetWeb is built with `USE_IPV6`, which builds in its IPv6 listening; the gateway uses it only when asked\n"
     "(`--ipv6`, or an IPv6 address in `--host`; `src/listen_address.h` writes CivetWeb's `listening_ports` from the two\n"
     "options).\n",
     "made again. CivetWeb is built with `USE_IPV6`, which builds in its IPv6 listening; the gateway uses it only when asked\n"
     "(`--ipv6`, or an IPv6 address in `--host`; `src/listen_address.h` writes CivetWeb's `listening_ports` from the two\n"
     "options).\n"
     "\n"
     "CivetWeb is also built without access to files, `NO_FILES` and `NO_FILESYSTEMS`\n"
     "(`notes/framework/framework_plan.md`, Section 168). That leaves out its mapping of addresses to a document root with\n"
     "WebDAV, its authentication by password files (with MD5), its directory listings, its log files and `mg_send_file`,\n"
     "none of which the gateway used. The gateway sends its files itself: the pages with `http_send_file` and the data\n"
     "folder's downloads with `http_send_download` (`src/server.cpp`), which streams a file and answers one byte range\n"
     "(206, 416), `If-Range` and `HEAD`. Without a file system civetweb.c asks for its error and access-log functions from\n"
     "outside (`MG_EXTERNAL_FUNCTION_mg_cry_internal_impl`, `MG_EXTERNAL_FUNCTION_log_access`): `civetweb_local/` holds\n"
     "CivetWeb's own two functions without their log files, so that its error messages still reach the gateway's\n"
     "`log_message` callback. These are files beside CivetWeb, which civetweb.c includes by name, not changes to it.\n"
     "The functions that remain but that nothing calls, such as `mg_md5`, are left out of the programs by the linker:\n"
     "MSVC's `/Gy` with the release link's `/OPT:REF`, and on Linux and Android `-ffunction-sections -fdata-sections`\n"
     "with `--gc-sections`, which `CMakeLists.txt` adds for CivetWeb.\n"),
]


def edit(path, edits):
    with open(path, encoding="utf-8", newline="") as f:
        text = f.read()
    crlf = "\r\n" in text
    body = text.replace("\r\n", "\n")
    for old, new in edits:
        if body.count(old) != 1:
            sys.exit(f"refused: a passage of {path} found {body.count(old)} times: {old[:70]}")
        body = body.replace(old, new)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(body.replace("\n", "\r\n") if crlf else body)
    print(f"edited {path}")


def main():
    root = sys.argv[1]
    edit(os.path.join(root, "licenses", "README.txt"), README_TXT)
    edit(os.path.join(root, "gateway", "README.md"), GATEWAY_README)


if __name__ == "__main__":
    main()
