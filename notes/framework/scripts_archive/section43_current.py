"""Plan Section 43 brought up to date: the page caching it proposed instead of minifying (Section 43.3, item 1) was
built the same day for every build (interfaces.md, Section 8.11, "The page files over a slow link": no-cache with an
ETag of the file's size and time, 304 while unchanged), and the debug files are an option since (item 5); the opening
said nothing was built and Table 84 gave no-store as the present case. Each edit is made on HEAD's text and must match
once; a file whose working copy differs from HEAD is not touched. Also the archive index's row. Run from the
repository root.
"""
import subprocess
import sys
from pathlib import Path

EDITS = {
    "notes/framework/framework_plan.md": [
        ("the decisions, which are the user's. Nothing of it is built. The numbers come from\n",
         "the decisions, which are the user's. Two of them have been made since: the pages' caching was built (Section\n"
         "43.3, item 1) and the debug files are an option (item 5); the scripts stay as they are, not minified. The numbers\n"
         "come from\n"),
        ("(`gateway/src/server.cpp`, `static_handler`), so that an edited page is never shown from a cache; only the fonts, 50.9 KiB\n"
         "in six WOFF2 files, are cached for a day. Every page load and every switch between pages therefore fetches the page's\n"
         "files again.\n",
         "(`gateway/src/server.cpp`, `static_handler`), so that an edited page is never shown from a cache; only the fonts, 50.9 KiB\n"
         "in six WOFF2 files, are cached for a day. Every page load and every switch between pages therefore fetches the page's\n"
         "files again. (So it was when this section was written; the caching of Section 43.3, item 1, has been built since.)\n"),
        ("   about one round trip per file instead of the whole page (Figure 116), and a page is never shown stale. A developer's\n"
         "   build, which serves the source tree, keeps `no-store`.\n",
         "   about one round trip per file instead of the whole page (Figure 116), and a page is never shown stale. A developer's\n"
         "   build, which serves the source tree, keeps `no-store`. Built the same day, for every build (interfaces.md, Section\n"
         "   8.11, \"The page files over a slow link\"): each page file is served with `no-cache` and `ETag: \"<size>-<mtime>\"`,\n"
         "   the file's size and modification time, so that an edited file, in a developer's build too, has a new tag and\n"
         "   comes whole, and an unchanged one costs a `304` without a body.\n"),
        ("| Caching of the page files | `no-store`, as now | Every load and page switch fetches the page again |\n"
         "| | `no-cache` with an `ETag` in a package, `no-store` in a developer's build | One round trip per file after the first load; never stale |\n",
         "| Caching of the page files | `no-store`, as it was | Every load and page switch fetches the page again |\n"
         "| | `no-cache` with an `ETag` in a package, `no-store` in a developer's build | One round trip per file after the first load; never stale |\n"
         "| | `no-cache` with an `ETag` of the file's size and time in every build (built, interfaces.md Section 8.11) | As the second case, and an edited file in a developer's build has a new tag |\n"),
        ("Table 84 lists the decisions with their cases and consequences; the user has made one, the debug symbols' (an\n"
         "option, off by default; Section 43.3, item 5).",
         "Table 84 lists the decisions with their cases and consequences. Two have been made: the pages' caching, built for\n"
         "every build (Section 43.3, item 1), and the debug symbols, an option off by default (item 5). The others stand\n"
         "as they are: the scripts not minified, the pages not compressed, the archives as they are and the linking as it\n"
         "is."),
    ],
    "notes/framework/scripts_archive/README.md": [
        ("| `release_symbols_note.py` | Section 43.3, item 5, and Table 84's symbols row, from HEAD's text. Run from the "
         "repository root. | Historical |\n",
         "| `release_symbols_note.py` | Section 43.3, item 5, and Table 84's symbols row, from HEAD's text. Run from the "
         "repository root. | Historical |\n"
         "| `section43_current.py` | Section 43 brought up to date: the pages' caching built since (item 1, Table 84) and the "
         "decisions made. Run from the repository root. | Historical |\n"),
    ],
}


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
    for path, (text, crlf) in new.items():
        Path(path).write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
        print("written", path)


if __name__ == "__main__":
    main()
