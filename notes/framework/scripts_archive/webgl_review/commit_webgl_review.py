"""Commits the speedups of notes/framework/webgl_drawing_review.md, one commit for each of the review's items 1, 2 and 3
(edit_webgl_review_speedups.py), then the notes: the review note's statuses and measurements (edit_review_note.py,
with the three commits), Figures 1 and 2, the scripts of scripts_archive/webgl_review/ and the archive's index
(readme_webgl_review.py).

Each shared file's blob is built from the text of the commit before by this work's own script: for the code,
edit_webgl_review_speedups.py --file with the fix's key, so that app.js and page_logic_check.js pass through items 1
and 2 in turn. The built text is accepted when it, with the later fixes' edits of the same file applied, equals the
working file; otherwise every block a script changed or added must stand word for word in the working file, and every
block it deleted must be absent from it. Every other path's blob comes from the working file through git's own conversion
(hash-object --path), checked against an ordinary read of the file and for NUL bytes. Main moves only from the HEAD
read before each commit; the shared index then takes the new blobs for these paths alone. The identity is the
repository's own (git config). The same method as scope_interp/commit_stale_checks_155.py.

    python commit_webgl_review.py code <repository root> <private index path> [first]
    python commit_webgl_review.py notes <repository root> <private index path> H1 H2 H3
"""
import difflib
import os
import subprocess
import sys
import time

MODE, ROOT, PRIVATE = sys.argv[1], sys.argv[2], sys.argv[3]
HASHES = sys.argv[4:7] if MODE == "notes" else []
FIRST = int(sys.argv[4]) if MODE == "code" and len(sys.argv) > 4 else 1  # the fix to start from, 1 to 3

A = "notes/framework/scripts_archive/webgl_review/"
EDIT = A + "edit_webgl_review_speedups.py"

CODE = [
    ({"frontend/web/app.js": "app1", "frontend/checks/page_logic_check.js": "page1"}, [EDIT],
     "Spectrogram: linear Auto's top from each row's largest level, kept with its slot as the row arrives, so that a "
     "draw compares at most 4096 maxima instead of every kept level; a new high leaves the key alone, so that the next "
     "batch is still written and the draw changes the scale alone (webgl_drawing_review.md, optimisation 1). "
     "page_logic_check.js: the maxima, the top, a new high and a peak leaving the ring"),
    ({"frontend/web/app.js": "app2", "frontend/checks/page_logic_check.js": "page2"}, [],
     "Spectrogram: the levels keyed by the frequency columns alone, so that a change of the time axis keeps every "
     "row's reduction, in WebGL and in 2D; WebGL's rebuild reduces each kept row straight into the texture's store, "
     "with no array of the whole ring beside it (webgl_drawing_review.md, optimisation 2). page_logic_check.js: the "
     "key under a change of the time axis alone"),
    ({"frontend/web/waterfall.js": "waterfall3", "frontend/checks/waterfall_page_check.js": "wf3"}, [],
     "3D waterfall: the one-second timer asks for a frame only when the frame changes, the repaint after the slices "
     "stop and the stale mark's coming, so that an idle window draws nothing (webgl_drawing_review.md, optimisation "
     "3). waterfall_page_check.js: the timer's frames"),
]

NOTE = "notes/framework/webgl_drawing_review.md"
README = "notes/framework/scripts_archive/README.md"
NOTES_PATHS = [NOTE, README, "notes/framework/figures/webgl_review_times.png",
               "notes/framework/figures/webgl_review_stream.png"] + \
    [A + n for n in ("webgl_review_bench.py", "resize_probe.py", "correctness_probe.py", "fig_webgl_review_bench.py",
                     "edit_review_note.py", "commit_webgl_review.py", "readme_webgl_review.py")]
NOTES_MSG = ("webgl_drawing_review.md: every finding's verdict and status, as the user asked; the four correctness cases "
             "confirmed and open (cases 1 and 2 run in a headless Edge), optimisations 1 to 3 adopted and measured "
             "before and after in a headless Edge (Figures 1 and 2), the rest deferred with their reasons; the scripts "
             "in scripts_archive/webgl_review/ and their rows in the index")


def git(*args, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=ROOT, env=env, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def built(path, old, script_args, later=()):
    """The text of path in commit old with this work's script run on it, in a copy beside the private index. Accepted
    when the copy, with the later fixes' keys applied (edit_webgl_review_speedups.py --file), equals the working file;
    otherwise only if every block the script changed or added stands in the working file word for word and every
    block it deleted is absent from it."""
    head = git("show", f"{old}:{path}")
    copy = os.path.join(os.path.dirname(os.path.abspath(PRIVATE)), "base_" + os.path.basename(path))
    open(copy, "wb").write(head)
    script, *rest = script_args
    args = [a if a != "COPY" else copy for a in rest]
    subprocess.run([sys.executable, os.path.join(ROOT, A, script), *args], check=True)
    mine = open(copy, encoding="utf-8").read().replace("\r\n", "\n").split("\n")
    base = head.decode("utf-8").replace("\r\n", "\n").split("\n")
    work = open(os.path.join(ROOT, path), encoding="utf-8", newline="").read().replace("\r\n", "\n")
    if "\n".join(mine) == work:
        print(f"{path}: {old[:8]}'s text with this work's edit equals the working file")
        return copy
    if later:
        chain = copy + ".later"
        open(chain, "wb").write(open(copy, "rb").read())
        for k in later:
            subprocess.run([sys.executable, os.path.join(ROOT, EDIT), "--file", chain, k], check=True)
        if open(chain, encoding="utf-8").read().replace("\r\n", "\n") == work:
            print(f"{path}: {old[:8]}'s text with this fix and the later ones ({', '.join(later)}) equals the working "
                  f"file")
            return copy
    changed = 0
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, base, mine, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        if op == "delete":
            gone = "\n".join(base[i1:i2])
            if gone.strip() and gone in work:
                sys.exit(f"{path}: lines {i1 + 1} to {i2} of {old[:8]}'s text, deleted, still stand in the working file")
            continue
        block = "\n".join(mine[j1:j2])
        if block.strip() and block not in work:
            sys.exit(f"{path}: a changed block (line {j1 + 1}) is not in the working file as it stands")
        changed += j2 - j1
    print(f"{path}: {changed} lines changed or inserted in {old[:8]}'s text, each block also in the working file")
    return copy


def blob_of(path, src, env):
    raw = open(src, "rb").read()
    blob = git("hash-object", "-w", "--path", path, src, env=env).decode().strip()
    stored = git("cat-file", "-p", blob, env=env)
    if stored not in (raw, raw.replace(b"\r\n", b"\n")):
        sys.exit(f"{path}: the blob differs from the file as read ({len(stored)} against {len(raw)} bytes)")
    if not path.endswith(".png") and b"\0" in stored:
        sys.exit(f"{path}: NUL bytes in the blob")
    return blob


def commit(sources, msg, env):
    """sources: path -> the file whose bytes become the path's blob. Returns the new commit."""
    old = git("rev-parse", "HEAD").decode().strip()
    git("read-tree", old, env=env)
    blobs = {}
    for p, src in sources.items():
        blobs[p] = blob_of(p, src(old) if callable(src) else src, env)
        git("update-index", "--add", "--cacheinfo", f"100644,{blobs[p]},{p}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    new = git("commit-tree", tree, "-p", old, "-m", msg, env=env).decode().strip()
    git("update-ref", "refs/heads/main", new, old)
    # the shared index for these paths alone; another git process's lock (a status left hanging on the Drive) is waited
    # for a while, and if it stays, the commands that finish the step are printed
    for p, b in blobs.items():
        for attempt in range(10):
            r = subprocess.run(["git", "--no-optional-locks", "update-index", "--add", "--cacheinfo", f"100644,{b},{p}"],
                               cwd=ROOT, capture_output=True)
            if r.returncode == 0:
                break
            time.sleep(3)
        else:
            left = " ".join(f"100644,{bb},{pp}" for pp, bb in blobs.items())
            sys.exit(f"main moved to {new[:8]}, but the shared index could not be written: "
                     f"{r.stderr.decode(errors='replace').strip()}; finish with git update-index --add --cacheinfo for "
                     f"each of: {left}")
    print(f"main {old[:8]} -> {new[:8]}: {len(sources)} paths")
    return new


def main():
    env = dict(os.environ, GIT_INDEX_FILE=PRIVATE)
    if MODE == "code":
        made = []
        for n, (files, extra, msg) in enumerate(CODE):
            if n + 1 < FIRST:
                continue
            later = {p: [f[p] for f, _, _ in CODE[n + 1:] if p in f] for p in files}
            sources = {p: (lambda old, p=p, k=k: built(p, old, ["edit_webgl_review_speedups.py", "--file", "COPY", k],
                                                       later[p]))
                       for p, k in files.items()}
            sources.update({p: os.path.join(ROOT, p) for p in extra})
            made.append(commit(sources, msg, env))
        print("commits:", " ".join(c[:8] for c in made))
    elif MODE == "notes":
        h1, h2, h3 = HASHES
        sources = {p: os.path.join(ROOT, p) for p in NOTES_PATHS}
        sources[NOTE] = lambda old: built(NOTE, old, ["edit_review_note.py", "COPY", h1, h2, h3])
        sources[README] = lambda old: built(README, old, ["readme_webgl_review.py", "COPY"])
        commit(sources, NOTES_MSG, env)
    else:
        sys.exit("mode: code or notes")


if __name__ == "__main__":
    main()
