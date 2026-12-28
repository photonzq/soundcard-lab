"""Plan Section 43.3, item 2: whether taking NO_FILES out again would make the pages' gzip simpler, as the user asked.
It would not: CivetWeb's file path never served the pages, even before Section 168; its gzip needs NO_FILESYSTEMS out
too, and on the fly also USE_ZLIB, the missing mod_zlib.inl and classic zlib's interface, which the gateway's zlib-ng
(ZLIB_COMPAT=OFF in packaging/build_deps_*) does not offer; under NO_CACHING that path sends no-store, and it sends no
Vary. The edit is made on HEAD's text and must match once; a file whose working copy differs from HEAD is not touched;
the list item is filled again to 120 characters (the fill of am_fold/edit_notes_am_fold.py). Also the archive index's
row. Run from the repository root.
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "am_fold"))
from edit_notes_am_fold import reflow  # noqa: E402

AFTER = "the compression itself is zlib-ng's, which the gateway linked already."
ADD = (" Taking `NO_FILES` out again would not make it simpler. That path never served the pages, even before"
       " Section 168 (Section 168.2), so the pages' routes would have to hand their files to `mg_send_mime_file2`;"
       " that and the static-file handler sit behind `NO_FILESYSTEMS`, so both switches would go, and with them the"
       " password authentication and the calls of MD5 that Section 168 left out at the user's request. Its gzip would"
       " then be the `<file>.gz` files, which the package build would have to make and which CivetWeb sends without"
       " looking whether they are older than their files, or the compression on the fly, which needs `USE_ZLIB`, the"
       " missing `mod_zlib.inl` and classic zlib's names: the gateway's zlib-ng is built with `ZLIB_COMPAT=OFF`"
       " (`packaging/build_deps_*`), its own `zng_` names, so that it lies beside HDF5's classic zlib, and in"
       " compatibility mode it would take the same names as that zlib; only the packages, which link HDF5's zlib"
       " statically, would have one to offer. And under `NO_CACHING`, which the gateway builds with, that path sends"
       " `no-store` (`send_static_cache_header`), which would undo the entity tags' 304s, and it sends no `Vary`.")

README_OLD = ("| `page_gzip/civetweb_gzip_note.py` | Section 43.3, item 2: why the gzip is the gateway's own and "
              "not CivetWeb's. Run from the repository root. | Historical |\n")
README_NEW = README_OLD + ("| `page_gzip/revert_no_files_note.py` | Section 43.3, item 2: why taking `NO_FILES` out "
                           "again would not make the gzip simpler. Run from the repository root. | Historical |\n")


def main():
    out = {}
    path = "notes/framework/framework_plan.md"
    head = subprocess.run(["git", "--no-optional-locks", "show", f"HEAD:{path}"], capture_output=True,
                          check=True).stdout.decode("utf-8").replace("\r\n", "\n")
    work = Path(path).read_bytes()
    if b"\x00" in work or work.decode("utf-8").replace("\r\n", "\n") != head:
        sys.exit(f"{path}: the working file differs from HEAD; nothing written")
    # the sentence may be broken across lines by the fill: find it with its line breaks as spaces
    flat = head.replace("\n   ", " ")
    if flat.count(AFTER) != 1:
        sys.exit("plan: the end of item 2 not found once; nothing written")
    start = head.index("the compression itself is zlib-ng's")
    end = head.index("linked already.", start) + len("linked already.")
    text = head[:end] + ADD + head[end:]
    text = reflow(text, ["that path sends `no-store` (`send_static_cache_header`), which would undo the entity tags'"
                         " 304s, and it sends no `Vary`."[-60:]])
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
