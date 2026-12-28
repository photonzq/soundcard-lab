"""Plan Section 43.3, item 2: why the pages' gzip is the gateway's own and not CivetWeb's (the user asked). CivetWeb
1.16 (gateway/third_party/civetweb/civetweb.c, handle_static_file_request) has gzip only in its own file serving: a
"<file>.gz" made beforehand and sent for "<file>", and with USE_ZLIB a compression on the fly of each answer; neither
can serve the gateway, which serves the pages through its own handler and builds CivetWeb without file access (NO_FILES,
NO_FILESYSTEMS; Section 168). Each edit is made on HEAD's text and must match once; a file whose working copy differs
from HEAD is not touched; the list item is filled again to 120 characters (the fill of am_fold/edit_notes_am_fold.py).
Also the archive index's row. Run from the repository root.
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "am_fold"))
from edit_notes_am_fold import reflow  # noqa: E402

ADD = (" CivetWeb's own gzip could not serve here: CivetWeb 1.16 compresses only in its own file serving"
       " (`handle_static_file_request` in `gateway/third_party/civetweb/civetweb.c`), by sending a `<file>.gz` made"
       " beforehand for `<file>`, or, built with `USE_ZLIB`, by compressing each answer again as it goes out, with"
       " classic zlib's interface and a `mod_zlib.inl` that the gateway's copy of CivetWeb does not carry; it reads"
       " `Accept-Encoding` by looking for the letters `gzip`, so that `gzip;q=0` counts as taking it. The gateway serves"
       " the pages through its own handler, which already set the entity tags, and builds CivetWeb without access to"
       " files (`NO_FILES`, `NO_FILESYSTEMS`; Section 168), so none of that path is in the programs; the compression"
       " itself is zlib-ng's, which the gateway linked already.")

README_OLD = ("| `page_gzip/page_gzip_notes.py` | interfaces.md Section 8.11, plan Section 43 (opening, item 2, Table 84, 43.4) "
              "and these rows. Run from the repository root. | Historical |\n")
README_NEW = README_OLD + ("| `page_gzip/civetweb_gzip_note.py` | Section 43.3, item 2: why the gzip is the gateway's own and "
                           "not CivetWeb's. Run from the repository root. | Historical |\n")


def main():
    out = {}
    path = "notes/framework/framework_plan.md"
    head = subprocess.run(["git", "--no-optional-locks", "show", f"HEAD:{path}"], capture_output=True,
                          check=True).stdout.decode("utf-8").replace("\r\n", "\n")
    work = Path(path).read_bytes()
    if b"\x00" in work or work.decode("utf-8").replace("\r\n", "\n") != head:
        sys.exit(f"{path}: the working file differs from HEAD; nothing written")
    # the end of item 2, whichever way the fill broke its last line
    anchor = "a missing file, and `Accept-Encoding`"
    if head.count(anchor) != 1:
        sys.exit("plan: the end of item 2 not found once; nothing written")
    at = head.index(anchor)
    end = head.index("read with its weights.", at) + len("read with its weights.")
    text = head[:end] + ADD + head[end:]
    text = reflow(text, ["the compression itself is zlib-ng's, which the gateway linked already."])
    out[path] = (text, b"\r\n" in work)
    rpath = "notes/framework/scripts_archive/README.md"
    rhead = subprocess.run(["git", "--no-optional-locks", "show", f"HEAD:{rpath}"], capture_output=True,
                           check=True).stdout.decode("utf-8").replace("\r\n", "\n")
    rwork = Path(rpath).read_bytes()
    if rwork.decode("utf-8").replace("\r\n", "\n") != rhead or rhead.count(README_OLD) != 1:
        sys.exit(f"{rpath}: differs from HEAD or the row is not there once; nothing written")
    out[rpath] = (rhead.replace(README_OLD, README_NEW), b"\r\n" in rwork)
    for p, (t, crlf) in out.items():
        Path(p).write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
        print("written", p)


if __name__ == "__main__":
    main()
