"""The pages' files compressed by gzip as built (the user: "now we link zlib-ng, so let's then enable it"):
interfaces.md, Section 8.11, "The page files over a slow link"; framework_plan.md, Section 43 (its opening, item 2 of
43.3 with what page_gzip_pages.py measured, Table 84 and 43.4); and the archive index's rows for page_gzip/. Each
edit is made on HEAD's text and must match once, and a file whose working copy differs from HEAD is not touched; the
paragraphs and list items an edit touched are then filled again to 120 characters, a $...$ or `...` span never split
(the fill of am_fold/edit_notes_am_fold.py), tables left as they are. Run from the repository root.
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "am_fold"))
from edit_notes_am_fold import reflow  # noqa: E402

EDITS = {
    "notes/framework/interfaces.md": [
        ("change, and an edited page is never shown from a cache. The fonts under",
         "change, and an edited page is never shown from a cache. A gateway built with zlib-ng, as the packages are "
         "(`GATEWAY_ZLIBNG`), sends a file that is HTML, a script, a style sheet, JSON or SVG compressed by gzip to a "
         "browser whose `Accept-Encoding` takes it (`gzip` or `x-gzip`, or `*`, with a weight above 0): "
         "`Content-Encoding: gzip`, the form made by zlib-ng at level 6 once per version of the file and kept in "
         "memory (`gateway/src/page_gzip.h`), under the file's tag with `-gz` before its closing quote, "
         "`\"<size>-<mtime>-gz\"`, so that a 304 names the form the browser holds; a file that gzip would not shorten "
         "goes as it is. Every answer for such a file carries `Vary: Accept-Encoding`, so that a cache between the "
         "gateway and the browser keeps the two forms apart. A browser that does not take gzip, and a gateway without "
         "zlib-ng (a developer's build by default), get the files as they are. The main page's files, 925.0 KiB, cross "
         "the network as 271.5 KiB (framework_plan.md, Section 43.3, item 2). The fonts under"),
    ],
    "notes/framework/framework_plan.md": [
        ("the decisions, which are the user's. Two of them have been made since: the pages' caching was built (Section\n"
         "43.3, item 1) and the debug files are an option (item 5); the scripts stay as they are, not minified.",
         "the decisions, which are the user's. Three of them have been made since: the pages' caching and their\n"
         "compression by gzip were built (Section 43.3, items 1 and 2) and the debug files are an option (item 5); the\n"
         "scripts stay as they are, not minified."),
        ("   at its first load and after a change, so gzip would now save bytes only then. It is not built: the gateway sends\n"
         "   no `Content-Encoding`.\n",
         "   at its first load and after a change, so gzip would now save bytes only then. Built, as the user asked once\n"
         "   zlib-ng was linked (`gateway/src/page_gzip.h`, `http_file_reply` in `server.cpp`; interfaces.md, Section\n"
         "   8.11): a gateway with zlib-ng sends HTML, scripts, style sheets, JSON and SVG compressed by gzip to a browser\n"
         "   whose `Accept-Encoding` takes it, each file compressed at level 6 once per version and kept in memory, under\n"
         "   its own tag, `\"<size>-<mtime>-gz\"`, with `Vary: Accept-Encoding`; a file that gzip would not shorten, the\n"
         "   fonts, and every file of a gateway without zlib-ng go as they are. Compressed so, by the gateway's own code\n"
         "   (`scripts_archive/page_gzip/page_gzip_sizes.cpp` and `page_gzip_pages.py`), the main page's 22 files take\n"
         "   271.5 KiB in place of 925.0 KiB, 29 %, and all 74 page files 916.4 KiB in place of 3302.1 KiB, 28 %, which\n"
         "   the gateway keeps in memory at most. By Eq. (144), $t = 8B/R$, the main page's first load over 10 Mbit/s takes\n"
         "   $8 \\times 278\\,016 / 10^{7}\\ \\mathrm{s^{-1}} = 0.22$ s in place of $8 \\times 947\\,200 / 10^{7}\\ \\mathrm{s^{-1}} = 0.76$ s.\n"
         "   `page_gzip_check` (55 checks with zlib-ng, on Windows and Linux; 32 without) drives `http_file_reply` on files\n"
         "   it writes: the gzip form unpacking to the file, made once, the two tags and their 304s, an edited file, a file\n"
         "   gzip would not shorten, a font, a missing file, and `Accept-Encoding` read with its weights.\n"),
        ("| | gzip on request, deflated once per file and kept | 70 % fewer bytes on a network; a little memory in the gateway |\n",
         "| | gzip on request, deflated once per file and kept | 70 % fewer bytes on a network; a little memory in the gateway |\n"
         "| | gzip on request by zlib-ng at level 6, once per file version, in a gateway with zlib-ng (built; the user's "
         "choice) | The main page's files 271.5 KiB in place of 925.0 KiB on a network; at most 916.4 KiB kept in memory; "
         "a developer's build without zlib-ng sends the files as they are |\n"),
        ("Table 84 lists the decisions with their cases and consequences. Two have been made: the pages' caching, built for\n"
         "every build (Section 43.3, item 1), and the debug symbols, an option off by default (item 5). The others stand\n"
         "as they are: the scripts not minified, the pages not compressed, the archives as they are and the linking as it\n"
         "is.",
         "Table 84 lists the decisions with their cases and consequences. Three have been made: the pages' caching, built\n"
         "for every build (Section 43.3, item 1), their compression by gzip in a gateway with zlib-ng (item 2), and the\n"
         "debug symbols, an option off by default (item 5). The others stand as they are: the scripts not minified, the\n"
         "archives as they are and the linking as it is."),
    ],
    "notes/framework/scripts_archive/README.md": [
        ("## Debug files beside the package (`debug_files/`, plan Section 43.3, item 5)\n",
         "## The pages' files compressed by gzip (`page_gzip/`, plan Section 43.3, item 2)\n"
         "\n"
         "| Script | What it did | Status |\n"
         "|---|---|---|\n"
         "| `page_gzip/server_gzip_edits.py` | `http_file_reply` in `gateway/src/server.cpp` (and `gw.h`), the gzip form "
         "for a browser that takes it, with its own tag and `Vary`; `http_send_file` writing its answer. Run from the "
         "repository root. | Historical |\n"
         "| `page_gzip/test_page_gzip_windows.cmd` | The gateway built with and without zlib-ng, each in a folder of its "
         "own, and `page_gzip_check` and `queue_check` run in each. Arguments: the source tree, the two build folders, "
         "the log folder. | Current |\n"
         "| `page_gzip/test_page_gzip_linux.sh` | The same with zlib-ng on Linux, at low priority. Arguments: the source "
         "tree, the build folder, the log folder. | Current |\n"
         "| `page_gzip/page_gzip_sizes.cpp`, `page_gzip_sizes_build.cmd` | Every page file compressed by the gateway's "
         "`page_gzip.cpp` (zlib-ng, level 6), a table of its bytes and its gzip bytes. Arguments of the `.cmd`: the "
         "repository root, the output folder. | Printed |\n"
         "| `page_gzip/page_gzip_pages.py` | That table summed per page, as `web_release_numbers.py` finds a page's files. "
         "Arguments: the repository root, the table. | Printed |\n"
         "| `page_gzip/page_gzip_notes.py` | interfaces.md Section 8.11, plan Section 43 (opening, item 2, Table 84, 43.4) "
         "and these rows. Run from the repository root. | Historical |\n"
         "\n"
         "## Debug files beside the package (`debug_files/`, plan Section 43.3, item 5)\n"),
    ],
}


def marks_of(edits):
    out = []
    for old, new in edits:
        words = new.replace("\n", " ").split()
        out.append(" ".join(words[-6:]))  # the end of each new text, which no other paragraph shares
    return out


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
        if path.endswith(".md") and not path.endswith("README.md"):
            text = reflow(text, marks_of(edits))
        new[path] = (text, b"\r\n" in work)
    for path, (text, crlf) in new.items():
        Path(path).write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
        print("written", path)


if __name__ == "__main__":
    main()
