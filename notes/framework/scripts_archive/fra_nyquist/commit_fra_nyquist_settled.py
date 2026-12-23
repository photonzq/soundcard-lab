"""Plan Section 144.5: every case of the FRA page's Nyquist pop-up settled by the user (the readout at the page's
cursor, nothing saved at first, every curve coloured by frequency behind a switch, a list of colour maps with viridis first),
and the pop-up as designed; this script's row in the archive README; and the commit through a temporary index (main's
tree with these paths alone replaced). The plan and the README are main's versions with these edits, applied to the
working files right before the commit; then main moves with its old value as a guard, the real index of these paths is
reset to it, and every committed blob is compared with what was meant.

Run from the repository's root:  python notes/framework/scripts_archive/fra_nyquist/commit_fra_nyquist_settled.py
                                  (--preview OUT.md writes the subsection alone)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pz_fit"))
from notes_pzfit_auto import bullets, wrap  # noqa: E402

SELF = "notes/framework/scripts_archive/fra_nyquist/commit_fra_nyquist_settled.py"

HEAD = "### 144.5 Every case settled: the pop-up as it will be built"

S_A = (
    "The user settled the cases left: the readout at the page's cursor (case 5a), nothing saved at first (6a), and a "
    "list of the six colour maps in the pop-up, viridis first (8c). On which curves take the colours (case 7), the "
    "user chose every curve, behind the switch: \"every, with a switch to enable freq color coding or no, disable to "
    "distinguish, enable to see\". With the switch off the measurements keep their colours of the history, which tell "
    "them apart; with it on every curve shows its frequencies in the colours of the map, which shows where each "
    "frequency lies."
)

S_B = "The pop-up as it will be built, in the front end alone:"

ITEMS = [
    "A button Nyquist… in the phase plot's heading beside the Loop plot list opens a non-modal dialog with its title "
    "bar, Close and Escape.",
    "It draws every measurement shown in the history as the magnitude plot does, its gain as the 1k Norm switch shows "
    "it and relative to the reference when one is marked, H2 dashed beside H1 and the one picked last on top, and the "
    "curve fit's response of the measurement picked last, dashed.",
    "Its Range list offers the view fitted to the curves first, then the view that holds the unit circle, ±2, ±5 and "
    "±20, on equal scales with the zoom; the unit circle and the critical point follow the Loop margins list.",
    "A dot marks each decade of frequency along each curve, labelled on the curve of the measurement picked last.",
    "A switch, Colour by frequency, with a list of the six colour maps, viridis first: on, every curve is drawn in the "
    "colours of its frequencies on a logarithmic scale, with the scale beside the plot; off, each curve in its colour "
    "of the history.",
    "The readout follows the page's cursor, and a click near a curve moves the page's cursor there.",
    "Nothing is saved from it. It is a new `fra_nyquist.js` with its button in `fra.html` and a few lines of "
    "`fra.css`, checked by the page's Node check with stand-in measurements and by a render check in a headless "
    "browser.",
]


def subsection():
    return "\n\n".join([HEAD, wrap(S_A), wrap(S_B), bullets(ITEMS)])


def edit_plan(text):
    assert "\n### 144.5" not in text, "Subsection 144.5 is already in the plan"
    start = text.index("\n### 144.4 The user's choices, and the curves coloured by frequency\n")
    nxt = text.find("\n## 145.", start)
    block = "\n" + subsection() + "\n"
    if nxt < 0:
        return text.rstrip("\n") + "\n" + block
    return text[:nxt].rstrip("\n") + "\n" + block + text[nxt:]


ROW = (
    "| `fra_nyquist/commit_fra_nyquist_settled.py` | Plan Section 144.5: every case settled and the pop-up as it will "
    "be built, this row, and the commit through a temporary index. `--preview OUT.md` writes the subsection alone. | "
    "Historical |"
)


def edit_readme(text):
    assert "fra_nyquist/commit_fra_nyquist_settled.py" not in text
    anchor = "| `fra_nyquist/commit_fra_nyquist_choices.py` |"
    i = text.index(anchor)
    j = text.index("\n", i)
    return text[:j + 1] + ROW + "\n" + text[j + 1:]


SHARED = {
    "notes/framework/framework_plan.md": edit_plan,
    "notes/framework/scripts_archive/README.md": edit_readme,
}
MESSAGE = (
    "Plan Section 144.5: every case of the FRA page's Nyquist pop-up settled by the user, and the pop-up as it will be "
    "built: the readout at the page's cursor, nothing saved at first, every curve coloured by frequency behind a "
    "switch (off: the history's colours tell the measurements apart; on: each curve shows its frequencies), a list of the six "
    "colour maps with viridis first. Nothing built yet"
)


def git(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def content(path):
    return open(path, "rb").read().replace(b"\r\n", b"\n")


def main():
    head = git("rev-parse", "HEAD").decode().strip()
    assert git("symbolic-ref", "HEAD").decode().strip() == "refs/heads/main"
    for path, edit in SHARED.items():  # the working files first, other sessions' lines kept
        raw = open(path, "rb").read()
        assert b"\0" not in raw, f"{path}: the working file reads with NUL bytes"
        text = raw.decode("utf-8")
        crlf = "\r\n" in text
        new = edit(text.replace("\r\n", "\n"))
        open(path, "wb").write((new.replace("\n", "\r\n") if crlf else new).encode("utf-8"))
    meant = {SELF: content(SELF)}
    for path, edit in SHARED.items():
        meant[path] = edit(git("show", f"{head}:{path}").decode("utf-8")).encode("utf-8")
    fd, index = tempfile.mkstemp(prefix="fra-nyquist-settled-index-")
    os.close(fd)
    os.remove(index)
    env = dict(os.environ, GIT_INDEX_FILE=index)
    try:
        git("read-tree", head, env=env)
        for path, data in meant.items():
            sha = git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()
            listed = git("ls-tree", head, "--", path).decode().split()
            mode = listed[0] if listed else "100644"
            git("update-index", "--add", "--cacheinfo", f"{mode},{sha},{path}", env=env)
        tree = git("write-tree", env=env).decode().strip()
    finally:
        if os.path.exists(index):
            os.remove(index)
    commit = git("commit-tree", tree, "-p", head, "-m", MESSAGE).decode().strip()
    git("update-ref", "refs/heads/main", commit, head)
    git("reset", "-q", "--", *meant)
    bad = [p for p in meant if git("cat-file", "blob", f"{commit}:{p}") != meant[p]]
    changed = git("diff", "--name-only", head, commit).decode().split()
    print(f"main {head[:8]} -> {commit[:8]}; {len(meant)} paths, {len(changed)} changed; committed unlike meant: "
          f"{bad or 'none'}; outside the list: {sorted(set(changed) - set(meant)) or 'none'}")
    for path in SHARED:
        print(f"{path}: the working file equals the committed version: {content(path) == meant[path]}")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--preview":
        Path(sys.argv[2]).write_text(subsection() + "\n", encoding="utf-8", newline="\n")
        print("preview written")
    else:
        main()
