"""Plan Section 43.5 (what minifying the pages' scripts would need, and what it would add to the build, with the cases),
committed through a private index: section43_5.md inserted in framework_plan.md after Section 43.4, before Section 44,
and this work's rows in scripts_archive/README.md; the files from HEAD's text and the working files, every committed
blob checked, the shared index given the new blobs for these paths alone, and the working plan and README written
with the committed text where they held HEAD's. No numbered item is added. The identity is the repository's own.

  prepare     writes the tree on HEAD and prints it with the diff's files
  finish      commits it on the HEAD it was built from and moves main only from that HEAD

Run from the repository root.
"""
import os
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
SA = "notes/framework/scripts_archive/"
SCRIPTS = [SA + "web_release_share.py", SA + "release_minify/section43_5.md",
           SA + "release_minify/commit_section43_5.py"]
STATE = pathlib.Path(".git") / "section43_5_head"
ROWS = """
## What minifying the pages' scripts would need (`release_minify/`, plan Section 43.5)

| Script | Purpose | Output |
|---|---|---|
| `web_release_share.py` | A package's zip split by part: the programs, the pages' scripts, the rest of the pages and the rest, each unpacked and compressed, with its share of the entries. Argument: the package's `.zip`. | Its printed lines, in Section 43.5 |
| `release_minify/section43_5.md` | The text of plan Section 43.5 as inserted. | Historical |
| `release_minify/commit_section43_5.py` | Section 43.5 and these rows committed through a private index from HEAD's text. Arguments: `prepare`, `finish`. Run from the repository's root. | Historical |
"""
MSG = ("Plan Section 43.5: what minifying the pages' scripts would need and what it would add to the build, as the "
       "user asked again. Measured anew on a259d160: 52 scripts, 2409.4 KiB, 736.8 KiB by gzip, 11.8 % of the Windows "
       "package's zip; comments and indentation out take 37.7 % off them compressed, 277.8 KiB or 4.4 % of the "
       "archive, 75 ms at the main page's first load over 10 Mbit/s, about 2 ms of its compiling, nothing on the "
       "gateway's own computer. Any minifier needs a step that writes minified copies into the package and the "
       "Android app only, the checks run on them, source maps kept, and the top-level names kept, which the pages' "
       "scripts share. The release build needs CMake and a C++ compiler only: esbuild adds one downloaded program per "
       "platform, terser Node.js and five npm packages, a Python stripper Python 3; a stripper in C++ built with the "
       "program adds nothing, for the safe 4.4 %. Cases for the user; nothing in the code changed\n")


def git(*args, data=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], input=data, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args[:3])} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout


def lf(b):
    if b"\0" in b:
        raise SystemExit("a NUL byte: the file was read stale")
    return b.replace(b"\r\n", b"\n")


def edit_plan(text):
    if "\n### 43.5 " in text:
        raise SystemExit("the plan already has a Section 43.5")
    sub = (HERE / "section43_5.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n") + "\n"
    i = text.find("\n### 43.4 ")
    j = text.find("\n## 44. ")
    if i < 0 or j < i:
        raise SystemExit("Sections 43.4 and 44 are not where they were")
    return text[:j].rstrip("\n") + "\n\n" + sub + "\n" + text[j + 1:]


def edit_readme(text):
    if "(`release_minify/`, plan Section 43.5)" in text:
        raise SystemExit("the README already has these rows")
    return text.rstrip("\n") + "\n" + ROWS


EDITS = {PLAN: edit_plan, README: edit_readme}


def wanted(head):
    head_text = lambda p: git("cat-file", "-p", f"{head}:{p}").decode("utf-8")
    want = {path: edit(head_text(path)).encode("utf-8") for path, edit in EDITS.items()}
    for path in SCRIPTS:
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
    STATE.write_text(head + "\n" + tree + "\n")
    print("tree", tree, "on", head[:8])
    print(git("diff-tree", "-r", "--stat=150", head, tree).decode())


def finish():
    head, tree = STATE.read_text().split()
    now = git("rev-parse", "HEAD").decode().strip()
    if now != head:
        raise SystemExit(f"main moved from {head[:8]} to {now[:8]}: prepare again")
    want = wanted(head)
    new = git("commit-tree", tree, "-p", head, "-F", "-", data=MSG.encode()).decode().strip()
    for path, data in want.items():
        if git("cat-file", "-p", f"{new}:{path}") != data:
            raise SystemExit(f"committed blob of {path} differs from its text")
    git("update-ref", "refs/heads/main", new, head)
    for path, data in want.items():
        git("update-index", "--add", "--cacheinfo", f"100644,{blob(data)},{path}")
    for path in EDITS:  # the working file takes the committed text where it held HEAD's
        p = pathlib.Path(path)
        raw = p.read_bytes()
        if lf(raw) == git("cat-file", "-p", f"{head}:{path}"):
            p.write_bytes(want[path].replace(b"\n", b"\r\n") if b"\r\n" in raw else want[path])
        else:
            print(f"{path} differs from HEAD's text in the working tree: left as it is")
    STATE.unlink()
    print("commit", new[:8])


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "prepare":
        prepare()
    elif len(sys.argv) == 2 and sys.argv[1] == "finish":
        finish()
    else:
        raise SystemExit(__doc__)
