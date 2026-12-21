"""One-off: per path, compare HEAD's blob with Python's read of the working file (LF-normalised).

Prints each hunk's header and its first changed lines, so the diff can be compared with
my own edits before committing; also the HEAD mode and whether HEAD's blob holds CRs.
"""
import difflib
import subprocess
import sys

REPO = sys.argv[1]
PATHS = sys.argv[2:]


def git(*args, data=None):
    return subprocess.run(["git", "-C", REPO, *args], input=data, capture_output=True, check=False)


for path in PATHS:
    ls = git("ls-tree", "HEAD", "--", path).stdout.decode().strip()
    mode = ls.split()[0] if ls else "(new)"
    head = git("cat-file", "blob", f"HEAD:{path}").stdout if ls else b""
    with open(f"{REPO}/{path}", "rb") as fh:
        work = fh.read()
    head_cr = b"\r" in head
    work_crlf = b"\r\n" in work
    nul = work.endswith(b"\x00")
    a = head.replace(b"\r\n", b"\n").decode("utf-8").splitlines()
    b = work.replace(b"\r\n", b"\n").decode("utf-8").splitlines()
    added = removed = 0
    hunks = []
    for group in difflib.SequenceMatcher(None, a, b, autojunk=False).get_grouped_opcodes(0):
        h = []
        for tag, i1, i2, j1, j2 in group:
            if tag in ("replace", "delete"):
                removed += i2 - i1
                h += [f"   - {x[:110]}" for x in a[i1:i2][:2]]
            if tag in ("replace", "insert"):
                added += j2 - j1
                h += [f"   + {x[:110]}" for x in b[j1:j2][:2]]
        i1, j1 = group[0][1], group[0][3]
        hunks.append((i1 + 1, j1 + 1, h))
    print(f"== {path}: mode {mode}, HEAD blob has CR: {head_cr}, file CRLF: {work_crlf}, "
          f"ends in NUL: {nul}; +{added} -{removed} in {len(hunks)} hunk(s)")
    for old_line, new_line, h in hunks:
        print(f"  @@ HEAD line {old_line}, file line {new_line}")
        for x in h:
            print(x)
