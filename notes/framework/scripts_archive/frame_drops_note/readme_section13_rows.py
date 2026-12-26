"""Adds the archive README's rows for Section 13 of the frame-drops note (a driver of one's own under Windows), before
the row of `readme_frame_drops.py`. Refuses if that row does not occur once or the rows exist already. Keeps the
README's line endings. With --stage, also stages the committed README (HEAD's blob) with these rows added, so that
rows another session has not committed yet stay out of the commit; the working file is written either way.

    python readme_section13_rows.py [--stage]"""
import subprocess
import sys
from pathlib import Path

README = Path(__file__).resolve().parent.parent / "README.md"
REPO = README.parents[3]
REL = README.relative_to(REPO).as_posix()
ANCHOR = "| `frame_drops_note/readme_frame_drops.py` |"
ROWS = [
    ("section13.md", "The text of the note's Section 13, as inserted: a driver of one's own for the E2x2 under Windows. "
     "WinUSB cannot size the playback's packets, libusbK and UsbDk can; ASIO4ALL and FlexASIO sit above Topping's "
     "driver; Windows' class driver lacks implicit feedback; Microsoft's coming low-latency class driver starts and "
     "queues the streams as Linux's flag does; the cases, a slip test with a larger buffer first.", "Note"),
    ("references_section13.md", "The note's reference entries [FD13] to [FD19], as inserted.", "Note"),
    ("insert_section13.py", "Inserts Section 13 before the note's references, appends [FD13] to [FD19], and names "
     "Section 13 in Section 1's opening paragraph and findings.", "Historical"),
    ("fig_windows_driver_routes.py", "Figures 17 to 24 of the note: a flow diagram with its verdict for each route "
     "(the engine on WinUSB, libusbK or UsbDk; an ASIO driver of our own; ASIO4ALL or FlexASIO; Windows' class driver; "
     "Microsoft's low-latency class driver; Topping's driver with a larger buffer), drawn with `flow_style.py`, whose "
     "layout check must pass; the PDFs go to `../research_records/e2x2_link/slip_test/local/figures/`. Option "
     "`--preview DIR` writes quarter-size copies for viewing.", "Current"),
    ("readme_section13_rows.py", "These rows.", "Historical"),
]


def with_rows(text):
    """The README's text (LF line endings) with the rows added before the anchor."""
    if "`frame_drops_note/section13.md`" in text:
        sys.exit("the rows exist already: nothing written")
    if text.count(ANCHOR) != 1:
        sys.exit(f"the anchor occurs {text.count(ANCHOR)} times: nothing written")
    new = "".join(f"| `frame_drops_note/{p}` | {what} | {status} |\n" for p, what, status in ROWS)
    return text.replace(ANCHOR, new + ANCHOR)


def git(*args, data=None):
    return subprocess.run(["git", "--no-optional-locks", *args], cwd=REPO, input=data, capture_output=True,
                          check=True).stdout


def main():
    raw = README.read_bytes()
    nl = "\r\n" if b"\r\n" in raw else "\n"
    text = raw.decode("utf-8").replace("\r\n", "\n")
    README.write_bytes(with_rows(text).replace("\n", nl).encode("utf-8"))
    print(f"{len(ROWS)} rows written to the working README")
    if "--stage" in sys.argv[1:]:
        head = git("show", f"HEAD:{REL}").decode("utf-8")
        staged = with_rows(head).encode("utf-8")
        sha = git("hash-object", "-w", "--no-filters", "--stdin", data=staged).decode().strip()
        subprocess.run(["git", "update-index", "--cacheinfo", f"100644,{sha},{REL}"], cwd=REPO, check=True)
        print(f"staged HEAD's README with the rows as {sha[:12]}")


if __name__ == "__main__":
    main()
