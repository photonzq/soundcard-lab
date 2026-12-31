"""Chapter 9's gate paragraph completed, as the user asked ("Add them"): the grey that the Magnitude and Phase plots
draw where the gate alone moves the response is that of the measurement picked last, when an impulse method measured
it (gateErrorSpansOf in frontend/web/fra.js takes FraHistory.last() and gives no span for another method), and none is
drawn for the External trigger with one input, which divides no reference and so has no unity path's impulse, or for a
gate that leaves out the peak, where the unity path is placed (fra_impulse_gate in gateway/src/fra_calc.cpp computes
the gate's error only when the result has the unity channel and start <= peak < end; interfaces.md Section 13.12).
The source map's row for the section names gateErrorSpansOf, and the scripts' index gains this script's row.

The committed text of each file is HEAD's text (git show HEAD:<path>) with these hunks alone, never the working file,
which other sessions may be editing and which git can read stale in the Drive checkout. A working file is written only
when it holds HEAD's text (or the result already); when it holds other changes, the hunks are applied to it as it
stands if each anchor occurs there once, else it is left alone and said so. Every new line outside a table is at most
120 characters. Main is moved only if it is still the HEAD read; the shared index's entries for these paths are then
set to the new blobs, and the committed blobs are read back. Git is given the bytes on its standard input.

Usage, from anywhere:
    python edit_ch09_gate_grey.py <repository root> [--check | --write | --commit <message file>]
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

CH9 = "notes/manual/ch09_fra_page.md"
MAP = "notes/manual/source_map.md"
INDEX = "notes/framework/scripts_archive/README.md"
SELF = "notes/framework/scripts_archive/manual_chapters/edit_ch09_gate_grey.py"

EDITS = {
    CH9: [
        ("""([@sec:fr-gate-norm]). Where the gate alone moves the response of a path that only delays the signal by more than
0.1 dB or 1°, the Magnitude and Phase plots shade the frequencies grey.
""",
         """([@sec:fr-gate-norm]). Where the gate alone moves the response of a path that only delays the signal by more than
0.1 dB or 1°, the Magnitude and Phase plots shade the frequencies grey, for the measurement picked last when an impulse
method measured it. No grey is drawn in two cases: for the External trigger with one input, whose recording is itself
the impulse, so that no reference is divided to give that path's response; and for a gate that leaves out the peak, as
one around an echo alone does, since the program places that path at the peak.
"""),
    ],
    MAP: [
        ("""| `sec:fra-page-impulse`, the impulse, the gate and the room | P46, P47, P102, P106; the review's finding 1 | I13.3, I13.4, I13.6, I13.12 | `fra.js` (`drawImpulse`, `requestGate`),""",
         """| `sec:fra-page-impulse`, the impulse, the gate and the room | P46, P47, P102, P106; the review's finding 1 | I13.3, I13.4, I13.6, I13.12 | `fra.js` (`drawImpulse`, `requestGate`, `gateErrorSpansOf`),"""),
    ],
}
ANCHOR = "| `manual_chapters/commit_wrap_archive.py` |"
ROW = r"""| `manual_chapters/edit_ch09_gate_grey.py` | Chapter 9's gate paragraph completed, as the user asked: the grey on the Magnitude and Phase plots is that of the measurement picked last when an impulse method measured it, and none is drawn for the External trigger with one input or for a gate that leaves out the peak (`gateErrorSpansOf` in `fra.js`, `fra_impulse_gate` in `gateway/src/fra_calc.cpp`); the source map's row names `gateErrorSpansOf`; with `--commit`, the commit through a temporary index with this script, main moved only if still at the HEAD read. Arguments: the repository's root, `--check`, `--write` or `--commit` and the message file. | Historical |"""


def git(root, *args, data=None, env=None):
    done = subprocess.run(["git", "--no-optional-locks", "-C", str(root), *args], input=data, capture_output=True,
                          env=env)
    if done.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {done.stderr.decode('utf-8', 'replace')}")
    return done.stdout


def with_hunks(text, path):
    """The text with this script's hunks for the path, or None when an anchor is not there exactly once."""
    if path == INDEX:
        lines = text.split("\n")
        hits = [i for i, line in enumerate(lines) if line.startswith(ANCHOR)]
        if len(hits) != 1 or any(line.startswith(ROW[:60]) for line in lines):
            return None
        lines.insert(hits[0] + 1, ROW)
        return "\n".join(lines)
    for old, new in EDITS[path]:
        if text.count(old) != 1:
            return None
        long = [line for line in new.split("\n") if not line.startswith("|") and len(line) > 120]
        if long:
            raise SystemExit(f"{path}: new lines over 120 characters: {long}")
        text = text.replace(old, new)
    return text


def expected(root):
    """HEAD's text of each file with the hunks, by path, and HEAD's own text."""
    out, old = {}, {}
    for path in (CH9, MAP, INDEX):
        old[path] = git(root, "show", "HEAD:" + path).decode("utf-8")
        new = with_hunks(old[path], path)
        if new is None:
            raise SystemExit(f"{path}: HEAD's text has no single anchor, or holds the hunk already")
        out[path] = new
    return out, old


def write_working(root, path, new, old):
    """Writes the hunks into the working file as it stands, with its line endings; returns what was done."""
    target = root / path
    raw = target.read_bytes()
    crlf = b"\r\n" in raw
    text = raw.decode("utf-8").replace("\r\n", "\n")
    if text == new:
        return "holds the result already"
    if text == old:
        result = new
    else:
        result = with_hunks(text, path)
        if result is None:
            return "LEFT ALONE: it holds other changes and an anchor is not there once"
    target.write_bytes((result.replace("\n", "\r\n") if crlf else result).encode("utf-8"))
    return "written" if text == old else "written, keeping the other changes it held"


def commit(root, message_file):
    message = Path(message_file).read_bytes()
    if (root / ".git" / "index.lock").exists():
        raise SystemExit("the index is locked by another git command; nothing committed")
    if git(root, "symbolic-ref", "HEAD").decode().strip() != "refs/heads/main":
        raise SystemExit("HEAD is not main; nothing committed")
    head = git(root, "rev-parse", "HEAD").decode().strip()
    new_texts, old_texts = expected(root)
    contents = {path: text.encode("utf-8") for path, text in new_texts.items()}
    contents[SELF] = (root / SELF).read_bytes().replace(b"\r\n", b"\n")
    blobs = {path: git(root, "hash-object", "-w", "--stdin", data=data).decode().strip()
             for path, data in contents.items()}
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / "index"))
        git(root, "read-tree", head, env=env)
        for path, blob in blobs.items():
            git(root, "update-index", "--add", "--cacheinfo", f"100644,{blob},{path}", env=env)
        tree = git(root, "write-tree", env=env).decode().strip()
    new = git(root, "commit-tree", tree, "-p", head, "-F", "-", data=message).decode().strip()
    git(root, "update-ref", "refs/heads/main", new, head)
    for path, blob in blobs.items():
        git(root, "update-index", "--add", "--cacheinfo", f"100644,{blob},{path}")
    for path, data in contents.items():
        same = git(root, "show", f"{new}:{path}") == data
        print(f"{path}: {'committed as written' if same else 'DIFFERS in the commit'}")
    for path in (CH9, MAP, INDEX):
        print(f"{path} (working file): {write_working(root, path, new_texts[path], old_texts[path])}")
    print(f"main {head[:8]} -> {new[:8]}")


def main():
    root = Path(sys.argv[1]).resolve()
    if "--commit" in sys.argv[2:]:
        commit(root, sys.argv[sys.argv.index("--commit") + 1])
        return
    new_texts, old_texts = expected(root)
    for path, text in new_texts.items():
        if "--write" in sys.argv[2:]:
            print(f"{path}: {write_working(root, path, text, old_texts[path])}")
        else:
            added = text.count("\n") - old_texts[path].count("\n")
            print(f"{path}: HEAD's text with the hunks, {added} lines added")


if __name__ == "__main__":
    main()
