"""Adds the archive README's rows for `paraphrase_section13_quotes.py` and for this script, before the row of
`readme_frame_drops.py`. Refuses if that row does not occur once or the rows exist already. Keeps the README's line
endings. With --stage, also stages the committed README (HEAD's blob) with these rows added, so that rows another
session has not committed yet stay out of the commit; the working file is written either way.

    python readme_paraphrase_rows.py [--stage]"""
import subprocess
import sys
from pathlib import Path

README = Path(__file__).resolve().parent.parent / "README.md"
REPO = README.parents[3]
REL = README.relative_to(REPO).as_posix()
ANCHOR = "| `frame_drops_note/readme_frame_drops.py` |"
ROWS = [
    ("paraphrase_section13_quotes.py", "Replaces the longer quotations of the note's Section 13, of [FD15], [FD17] and "
     "[FD18] and of the sources record `windows_user_driver.md` by paraphrases, in the note and in `section13.md` and "
     "`references_section13.md` alike; each replacement covers whole lines of at most 120 characters.", "Historical"),
    ("readme_paraphrase_rows.py", "These rows.", "Historical"),
]


def with_rows(text):
    """The README's text (LF line endings) with the rows added before the anchor."""
    if "`frame_drops_note/paraphrase_section13_quotes.py`" in text:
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
