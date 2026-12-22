"""The 3D waterfall's Floor list names its default Auto instead of None (the user's request): that option sets no floor
of its own, so Bottom is the floor and a level below it stands at the baseline anyway (wf3d.js, the level's scale
clamped from Bottom up). Only the label changes: its value stays `none`, so that a choice a browser kept (data-persist)
and the interface stay as they were. The Look panel's information gains what Auto does, and interfaces.md's list of the
window's controls says how the default is shown. Edits from HEAD's text, committed through a private index; every
committed blob checked, and the shared index given the new blobs for these paths alone. The identity is the
repository's own (git config).

  apply       edits the working files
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
PAGE = "frontend/web/waterfall.html"
IFACE = "notes/framework/interfaces.md"
README = "notes/framework/scripts_archive/README.md"
SCRIPT = "notes/framework/scripts_archive/waterfall_floor/floor_auto_label.py"
EDITS = {
    PAGE: [
        ('                    <option value="none" selected>None</option>\n',
         '                    <option value="none" selected>Auto</option>\n'),
        ("Floor draws the levels below it at the baseline, so that the noise floor does not clutter the slices, as the "
         "SR785's threshold does; the scale itself stays.",
         "Floor draws the levels below it at the baseline, so that the noise floor does not clutter the slices, as the "
         "SR785's threshold does; the scale itself stays. Auto, the default, sets no floor of its own: Bottom is then "
         "the floor, a level below it standing at the baseline anyway."),
    ],
    IFACE: [
        ("opens, and the window's own after that); Floor (`wf-floor`: `none`, the default, or \u2212160 to "
         "\u221260 dBFS in steps of 20 dB); in the\n",
         "opens, and the window's own after that); Floor (`wf-floor`: `none`, the default, shown as Auto: no floor "
         "of\nits own, so that a level below Bottom stands at the baseline; or \u2212160 to \u221260 dBFS in steps of "
         "20 dB); in the\n"),
    ],
}
ROWS = """
## The 3D waterfall's Floor default named Auto (`waterfall_floor/`)

| Script | Purpose | Output |
|---|---|---|
| `waterfall_floor/floor_auto_label.py` | The Floor list's default option labelled Auto instead of None (its value stays `none`), what Auto does in the Look panel's information, and interfaces.md's list of the window's controls; applied to the working files or committed through a private index from HEAD's text. Arguments: `apply`, `prepare`, `finish T`. Run from the repository's root. | Historical |
"""
MSG = ("3D waterfall: the Floor list's default is labelled Auto instead of None, since it sets no floor of its own and "
       "Bottom then acts as the floor (its value stays none, so kept choices and the interface hold); the Look panel's "
       "information says what Auto does, and interfaces.md how the default is shown. Checks: waterfall_page_check\n")
STATE = pathlib.Path(".git") / "floor_auto_head"


def swap(text, old, new):
    if text.count(old) != 1:
        raise SystemExit(f"not found once: {old[:80]!r}")
    return text.replace(old, new)


def edit(path, text):
    for old, new in EDITS[path]:
        text = swap(text, old, new)
    return text


def edit_readme(text):
    if "(`waterfall_floor/`)" in text:
        raise SystemExit("the README already has these rows")
    return text.rstrip("\n") + "\n" + ROWS


def git(*args, data=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], input=data, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args[:3])} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout


def lf(b):
    if b"\0" in b:
        raise SystemExit("a NUL byte: the file was read stale")
    return b.replace(b"\r\n", b"\n")


def wanted(head):
    head_text = lambda p: git("cat-file", "-p", f"{head}:{p}").decode("utf-8")
    want = {p: edit(p, head_text(p)).encode("utf-8") for p in EDITS}
    want[README] = edit_readme(head_text(README)).encode("utf-8")
    want[SCRIPT] = lf(pathlib.Path(SCRIPT).read_bytes())
    return want


def apply():
    for path in list(EDITS) + [README]:
        p = pathlib.Path(path)
        raw = p.read_bytes()
        crlf = b"\r\n" in raw
        text = lf(raw).decode("utf-8")
        text = edit_readme(text) if path == README else edit(path, text)
        p.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
        print("edited", path)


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
    for path, data in wanted(head).items():
        if git("cat-file", "-p", f"{new}:{path}") != data:
            raise SystemExit(f"committed blob of {path} differs from its text")
        git("update-index", "--add", "--cacheinfo", f"100644,{blob(data)},{path}")
    STATE.unlink()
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
