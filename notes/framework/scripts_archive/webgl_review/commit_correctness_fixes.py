"""Commits the fixes of the four correctness cases of notes/framework/webgl_drawing_review.md, one commit for each case
with its checks (edit_correctness_fixes.py), then the notes: the review note's statuses (edit_review_note_correctness.py,
with the four commits), the scripts of scripts_archive/webgl_review/ and the archive's index
(readme_correctness_fixes.py).

Each shared file's blob is built from the text of the commit before by this work's own script: for the code,
edit_correctness_fixes.py --file with the case's key, so that sgramgl.js, sgram_gl_render_check.py and
wf_gl_render_check.py pass through the cases in turn. The built text is accepted when it, with the later cases' edits
of the same file applied, equals the working file; otherwise every block a script changed or added must stand word for
word in the working file, and every block it deleted must be absent from it. Every other path's blob comes from the
working file through git's own conversion (hash-object --path), checked against an ordinary read of the file and for
NUL bytes. Main moves only from the HEAD read before each commit; the shared index then takes the new blobs for these
paths alone. The identity is the repository's own (git config). The same method as commit_webgl_review.py.

    python commit_correctness_fixes.py code <repository root> <private index path> [first]
    python commit_correctness_fixes.py notes <repository root> <private index path> H1 H2 H3 H4
"""
import difflib
import os
import subprocess
import sys
import time

MODE, ROOT, PRIVATE = sys.argv[1], sys.argv[2], sys.argv[3]
HASHES = sys.argv[4:8] if MODE == "notes" else []
FIRST = int(sys.argv[4]) if MODE == "code" and len(sys.argv) > 4 else 1  # the case to start from, 1 to 4

A = "notes/framework/scripts_archive/webgl_review/"
EDIT = A + "edit_correctness_fixes.py"
SG = "frontend/web/sgramgl.js"
SGC, WFC = "frontend/checks/sgram_gl_render_check.py", "frontend/checks/wf_gl_render_check.py"

CODE = [
    ({SG: "sgramgl1", SGC: "sgcheck1"}, [EDIT],
     "Spectrogram drawn by WebGL: the colour index clamped while a float and then converted to int, since GLSL ES 3.00 "
     "defines no conversion of a float beyond int's range, which a linear Top of 1e-9 FS under 0 dBFS reaches "
     "(an index of 1.8e11) (webgl_drawing_review.md, correctness case 1). sgram_gl_render_check: every kept row a tone "
     "of 0 dBFS under the smallest linear Top, the picture the colour map's last colour and none of its first, on the "
     "graphics processor and with the software renderer; both saturate the conversion, so the check passes on the "
     "code before the fix as well"),
    ({SG: "sgramgl2", SGC: "sgcheck2", WFC: "wfcheck2"}, [],
     "WebGL plot areas: the loss of a disposed area's context, which dispose() asks for and the browser brings later "
     "in a task of its own, is not passed to the page, so that a switch between Automatic and WebGL keeps WebGL, on the "
     "main page (sgGlLost) and in the 3D waterfall window (glFail) (webgl_drawing_review.md, correctness case 2). "
     "sgram_gl_render_check: Automatic to WebGL and back; wf_gl_render_check: WebGL to Automatic; WebGL draws 300 ms "
     "after each switch, where both checks found 2D on the code before the fix"),
    ({"frontend/web/app.js": "app3", SGC: "sgcheck3"}, [],
     "Spectrogram: the draw starts again when sgPrepare has gone over to 2D for a picture larger than WebGL's "
     "textures, since the frame begun before it went to the retired recorder and showed no picture "
     "(webgl_drawing_review.md, correctness case 3). sgram_gl_render_check: fits() false in the middle of a draw begun "
     "with WebGL, the picture read back from the new context before any frame: 3 colours on the code before the fix "
     "(the backdrop and the grid), the steady rows' picture with it"),
    ({"frontend/web/waterfall.js": "waterfall4", WFC: "wfcheck4"}, [],
     "3D waterfall: a batch that glAdd skips because the ring holds other columns clears the ring's key, so that the "
     "next draw fills the ring even where the settings came back to the ring's own before it (webgl_drawing_review.md, "
     "correctness case 4). wf_gl_render_check: rows taken with the frequency axis switched and switched back before "
     "the draw, the ring's newest row then the newest slice's levels and break flag; on the code before the fix the "
     "key stood and the ring lacked the slice. With the four fixes the 32 page checks in Node and the sgram_gl (24), "
     "wf_gl (40) and waterfall (22) render checks pass"),
]

NOTE = "notes/framework/webgl_drawing_review.md"
README = "notes/framework/scripts_archive/README.md"
NOTES_PATHS = [NOTE, README] + [A + n for n in ("case3_probe.py", "edit_review_note_correctness.py",
                                                "commit_correctness_fixes.py", "readme_correctness_fixes.py")]
NOTES_MSG = ("webgl_drawing_review.md: the four correctness cases fixed, as the user asked, each status with its fix, "
             "its check and what the check showed on the code before the fix; case 3 confirmed in a headless Edge "
             "(case3_probe.py), and the 3D window's own form of it, one frame without slices, noted for the user's "
             "decision; the scripts in scripts_archive/webgl_review/ and their rows in the index")


def git(*args, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=ROOT, env=env, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def built(path, old, script_args, later=()):
    """The text of path in commit old with this work's script run on it, in a copy beside the private index. Accepted
    when the copy, with the later cases' keys applied (edit_correctness_fixes.py --file), equals the working file;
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
            print(f"{path}: {old[:8]}'s text with this case and the later ones ({', '.join(later)}) equals the "
                  f"working file")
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
            sources = {p: (lambda old, p=p, k=k: built(p, old, ["edit_correctness_fixes.py", "--file", "COPY", k],
                                                       later[p]))
                       for p, k in files.items()}
            sources.update({p: os.path.join(ROOT, p) for p in extra})
            made.append(commit(sources, msg, env))
        print("commits:", " ".join(c[:8] for c in made))
    elif MODE == "notes":
        h1, h2, h3, h4 = HASHES
        sources = {p: os.path.join(ROOT, p) for p in NOTES_PATHS}
        sources[NOTE] = lambda old: built(NOTE, old, ["edit_review_note_correctness.py", "COPY", h1, h2, h3, h4])
        sources[README] = lambda old: built(README, old, ["readme_correctness_fixes.py", "COPY", h1, h2])
        commit(sources, NOTES_MSG, env)
    else:
        sys.exit("mode: code or notes")


if __name__ == "__main__":
    main()
