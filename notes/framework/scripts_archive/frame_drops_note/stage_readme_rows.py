"""Stages in git only this folder's new rows of the archive README, when another session has uncommitted rows of its
own in the same file: the committed README (HEAD) with the rows of readme_revision_rows.py inserted before the row of
readme_frame_drops.py becomes the staged blob, and the working file, which holds both sessions' rows, is left as it
is. Run from anywhere; it runs git in the repository that holds this script.

    python stage_readme_rows.py"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
REL = "notes/framework/scripts_archive/README.md"
sys.path.insert(0, str(HERE))
import readme_revision_rows as rr  # noqa: E402


def git(*args, data=None):
    return subprocess.run(["git", *args], cwd=ROOT, input=data, capture_output=True, check=True).stdout


def main():
    text = git("show", f"HEAD:{REL}").decode("utf-8").replace("\r\n", "\n")
    if "`frame_drops_note/revise_earlier_sections.py`" in text:
        sys.exit("HEAD already holds the rows: nothing staged")
    if text.count(rr.ANCHOR) != 1:
        sys.exit(f"the anchor occurs {text.count(rr.ANCHOR)} times in HEAD: nothing staged")
    new = "".join(f"| `frame_drops_note/{p}` | {what} | {status} |\n" for p, what, status in rr.ROWS)
    text = text.replace(rr.ANCHOR, new + rr.ANCHOR)
    mode = git("ls-files", "-s", REL).decode().split()[0]
    sha = git("hash-object", "-w", "--stdin", "--path", REL, data=text.encode("utf-8")).decode().strip()
    git("update-index", "--cacheinfo", f"{mode},{sha},{REL}")
    print("staged", REL, "as", sha, f"(HEAD with {len(rr.ROWS)} rows)")


if __name__ == "__main__":
    main()
