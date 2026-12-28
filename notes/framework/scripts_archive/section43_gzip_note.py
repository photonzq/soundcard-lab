"""Plan Section 43.3, item 2 (the page files compressed over the network), brought up to date: the packages link
zlib-ng since (GATEWAY_ZLIBNG, for the persistence pictures, Section 73), which writes the gzip format as well, and
with the pages' caching built (item 1) a page's files cross the network whole only at its first load and after a
change; gzip is still not built. Each edit is made on HEAD's text and must match once; a file whose working copy
differs from HEAD is not touched. Also the archive index's row. Run from the repository root.
"""
import subprocess
import sys
from pathlib import Path

EDITS = {
    "notes/framework/framework_plan.md": [
        ("   of 403.8 KiB (Figure 116), 70 % less, which matters on Wi-Fi and slower links and not on the same computer.\n",
         "   of 403.8 KiB (Figure 116), 70 % less, which matters on Wi-Fi and slower links and not on the same computer.\n"
         "   Since then the packages also link zlib-ng (`GATEWAY_ZLIBNG`, for the persistence pictures, Section 73), which\n"
         "   writes the gzip format as well; and with the pages' caching (item 1) a page's files cross the network whole only\n"
         "   at its first load and after a change, so gzip would now save bytes only then. It is not built: the gateway sends\n"
         "   no `Content-Encoding`.\n"),
    ],
    "notes/framework/scripts_archive/README.md": [
        ("| `section43_current.py` | Section 43 brought up to date: the pages' caching built since (item 1, Table 84) and the "
         "decisions made. Run from the repository root. | Historical |\n",
         "| `section43_current.py` | Section 43 brought up to date: the pages' caching built since (item 1, Table 84) and the "
         "decisions made. Run from the repository root. | Historical |\n"
         "| `section43_gzip_note.py` | Section 43.3, item 2: zlib-ng in the packages since, and gzip saving only a page's "
         "first load and loads after a change now that the pages are cached; not built. Run from the repository root. | "
         "Historical |\n"),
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
