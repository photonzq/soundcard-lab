"""performance_review.md's section "The program's memory stays flat over hours: a run under heaptrack" replaced by
performance_memory_section.md beside this script: the most memory held (the gateway's peak heap and what made it up,
both programs' largest resident memory) added, and the sampler's figures given in MiB, as /proc's kB are KiB. The note
is built from HEAD's text with the section swapped alone (from its heading to the next "## " heading); the section's
text and this script are taken from their working files. Applied to the working note, or committed through a private
index, every committed blob checked, and the shared index given the new blobs for these paths alone.

  apply       swaps the section in the working note
  prepare     writes the tree on HEAD and prints it with the diff's files
  finish T    commits tree T on the HEAD it was built from and moves main only from that HEAD

Run from the repository root.
"""
import os
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
NOTE = "notes/framework/performance_review.md"
AL = "notes/framework/scripts_archive/memory_check/"
FILES = [AL + "performance_memory_section.md", AL + "commit_memory_peak.py"]
HEADING = "## The program's memory stays flat over hours: a run under heaptrack"
MSG = ("performance_review.md, the memory run under heaptrack: the most memory held added. The gateway's heap peaked at "
       "41.83 MB (39.9 MiB) with the input at six channels and 192 kHz and the output monitor open: the monitor's "
       "scope history 12.67 MB, two stream readers' one-second buffers 4.61 MB each (192 000 x 6 x 4 B), the spectra's "
       "windows 7.29 MB, the lock-in stream's history 5.76 MB. Resident at most: the engine 343.3 MiB (317.3 MiB of "
       "rings, 19.3 MiB heap), the gateway 219.3 MiB (148.1 MiB of the engine's rings mapped again); about 0.40 GiB "
       "for both of 15.5 GiB; with the built-in input at 48 kHz the engine held 94 MiB. The sampler's figures now in "
       "MiB, since /proc's kB are KiB (the gateway's resident heap 62 to 63 MiB, not 63 to 65; the 21.9-hour copy's "
       "68 MiB), and an overlong line rewrapped\n")
STATE = pathlib.Path(".git") / "memory_peak_head"


def edit_note(text):
    a = text.find("\n" + HEADING + "\n")
    if a < 0:
        raise SystemExit("the note has no such section")
    b = text.find("\n## ", a + 1)
    if b < 0:
        raise SystemExit("the section has no next section")
    section = (HERE / "performance_memory_section.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n")
    return text[:a + 1] + section + "\n\n" + text[b + 1:]


README = "notes/framework/scripts_archive/README.md"
ROWS_AFTER = "| `memory_check/commit_memory_review.py` |"
ROW = ("| `memory_check/commit_memory_peak.py` | The section swapped for its second text: the most memory held added, the "
       "sampler's figures in MiB; through a private index from HEAD's text. Arguments: `apply`, `prepare`, `finish T`. "
       "Run from the repository's root. | Historical |\n")


def edit_readme(text):
    if "`memory_check/commit_memory_peak.py`" in text:
        return text
    at = text.find(ROWS_AFTER)
    if at < 0:
        raise SystemExit("the README has no row of commit_memory_review.py")
    end = text.index("\n", at) + 1
    return text[:end] + ROW + text[end:]


EDITS = {NOTE: edit_note, README: edit_readme}


def git(*args, data=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], input=data, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args[:3])} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout


def lf(b):
    if b"\0" in b:
        raise SystemExit("a NUL byte: the file was read stale")
    return b.replace(b"\r\n", b"\n")


def apply():
    for path, edit in EDITS.items():
        p = pathlib.Path(path)
        raw = p.read_bytes()
        crlf = b"\r\n" in raw
        text = edit(lf(raw).decode("utf-8"))
        p.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
        print("edited", path)


def wanted(head):
    head_text = lambda p: git("cat-file", "-p", f"{head}:{p}").decode("utf-8")
    want = {path: edit(head_text(path)).encode("utf-8") for path, edit in EDITS.items()}
    for path in FILES:
        want[path] = lf(pathlib.Path(path).read_bytes())
    return want


def blob(data):
    return git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()


def prepare():
    head = git("rev-parse", "HEAD").decode().strip()
    want = wanted(head)
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(pathlib.Path(tmp) / "index"))
        git("read-tree", head, env=env)
        for path, data in want.items():
            git("update-index", "--add", "--cacheinfo", f"100644,{blob(data)},{path}", env=env)
        tree = git("write-tree", env=env).decode().strip()
    STATE.write_text(head + "\n")
    print("tree", tree, "on", head[:8])
    print(git("diff-tree", "-r", "--stat=120", head, tree).decode())


def finish(tree):
    head = STATE.read_text().strip()
    now = git("rev-parse", "HEAD").decode().strip()
    if now != head:
        raise SystemExit(f"main moved from {head[:8]} to {now[:8]}: prepare again")
    new = git("commit-tree", tree, "-p", head, "-F", "-", data=MSG.encode()).decode().strip()
    git("update-ref", "refs/heads/main", new, head)
    STATE.unlink()
    for path, data in wanted(head).items():
        if git("cat-file", "-p", f"{new}:{path}") != data:
            raise SystemExit(f"committed blob of {path} differs from its text")
        git("update-index", "--add", "--cacheinfo", f"100644,{blob(data)},{path}")
    print("commit", new[:8])


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "apply":
        apply()
    elif len(sys.argv) == 2 and sys.argv[1] == "prepare":
        prepare()
    elif len(sys.argv) == 3 and sys.argv[1] == "finish":
        finish(sys.argv[2])
    else:
        raise SystemExit(__doc__)
