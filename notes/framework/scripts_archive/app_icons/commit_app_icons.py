"""Plan Section 177, the programs' icons, committed through a temporary index on top of main, main moved with the old
HEAD as guard:
  - the new files and this work's own files whole from the working tree (each checked for NUL bytes, a stale read);
  - the seven shared files edit_app_icons.py edits, made from HEAD's blobs by that script run on copies in a temporary
    folder (the CMake files hold Section 38.12's uncommitted edits in the working tree, which stay uncommitted);
  - the plan with section177.md appended to HEAD's blob, the scripts' README with this work's rows added to HEAD's blob.
With --update it moves main, then writes each shared working file: the new blob where the file was HEAD's blob,
otherwise the same edits applied to the working file (so that Section 38.12's edits stay in it, uncommitted), and
resets the index entries of the paths; it then compares every committed blob with the file as Python reads it.

    python commit_app_icons.py MESSAGE_FILE [--update]     (from the repository's root)
"""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = "notes/framework/scripts_archive/app_icons"
OWN = [
    "packaging/make_icons.py", "packaging/app_icon.cmake", "packaging/install-desktop-entry.sh",
    "packaging/icons/soundcardlab.ico", "packaging/icons/engine.ico", "packaging/icons/gateway.ico",
    "packaging/icons/recorder.ico", "packaging/icons/soundcardlab.svg", "packaging/icons/badge_letters.svg",
    "frontend/web/favicon.ico", "notes/framework/figures/framework_app_icons.png",
    "notes/framework/scripts_archive/fig_app_icons.py",
] + [f"{HERE}/{n}" for n in ("extract_badge_glyphs.py", "edit_make_icons_glyphs.py", "edit_make_icons_odd_cap.py",
                             "edit_make_icons_centre.py", "icon_centre_measure.py", "edit_app_icons.py",
                             "section177.md", "commit_app_icons.py")]
EXECUTABLE = {"packaging/install-desktop-entry.sh"}
BINARY = (".ico", ".png")
SCRIPTED = ["CMakeLists.txt", "engine/CMakeLists.txt", "gateway/CMakeLists.txt", "launcher/CMakeLists.txt",
            "packaging/README-linux.txt", "packaging/package_check_linux.py", "packaging/package_check_windows.py"]
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
FIG_ANCHOR = "| `fig_dark_theme.py` |"
FIG_ROW = ("| `fig_app_icons.py` | Section 177: the programs' icons as `packaging/make_icons.py` draws them, one row per "
           "program and one column per size, each size pixel for pixel. | Figure 518, `framework_app_icons` |\n")
ROWS = """
## The programs' icons (`app_icons/`, plan Section 177)

| Script | What it does | Output |
|---|---|---|
| `app_icons/extract_badge_glyphs.py` | Run once: the outlines of E, G and R from a Consolas font file (Consolas \
Bold by default) as path data in font units, y down from the cap height; the font file is copied nowhere. | \
`packaging/icons/badge_letters.svg` |
| `app_icons/edit_make_icons_glyphs.py` | `packaging/make_icons.py`: the badge letters from `badge_letters.svg` in \
place of the first drawing's hand-drawn pixel and stroke letters, and quadratic curves in its path parser. | Historical |
| `app_icons/edit_make_icons_odd_cap.py` | `make_icons.py`: an odd cap height up to 64 px, so that the E's three bars \
fall on whole pixel rows. | Historical |
| `app_icons/edit_make_icons_centre.py` | `make_icons.py`: the letter at the badge's geometric centre, with the search \
over the badge's side and the cap height (`badge_geometry`); its second step widens the cap height's span to 0.08 for \
32 px. | Historical |
| `app_icons/icon_centre_measure.py` | For each size, the badge's side and cap height chosen, each letter's ink box, \
its centre's offset from the badge's centre and its left edge's distance from a pixel edge. | Printed |
| `app_icons/edit_app_icons.py` | The shared files: each program's icon resource in the engine's, the gateway's and \
the launcher's CMake files (after Section 38.12's lines where those are there), the Linux package's icon and script in \
the top-level CMake file, the Linux README's paragraph, and both package checks' new cases (1a). Takes a root folder, \
so that it runs on copies of HEAD's blobs. | Historical |
| `app_icons/section177.md` | The text of plan Section 177. | Historical |
| `app_icons/commit_app_icons.py` | These, committed through a temporary index on top of main. | Historical |
"""


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=inp)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def norm(b):
    return b.replace(b"\r\n", b"\n")


def scripted(sources):
    """edit_app_icons.py run on copies of {path: bytes}; returns {path: bytes} (LF)."""
    tmp = Path(tempfile.mkdtemp(prefix="scm-app-icons-"))
    try:
        for f, data in sources.items():
            (tmp / f).parent.mkdir(parents=True, exist_ok=True)
            (tmp / f).write_bytes(norm(data))
        r = subprocess.run([sys.executable, f"{HERE}/edit_app_icons.py", str(tmp)], capture_output=True)
        if r.returncode:
            sys.exit(f"edit_app_icons.py: {r.stderr.decode(errors='replace')}{r.stdout.decode(errors='replace')}")
        return {f: norm((tmp / f).read_bytes()) for f in sources}
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    msg = Path(sys.argv[1]).read_text(encoding="utf-8")
    head = git("rev-parse", "HEAD").decode().strip()
    blobs, before = {}, {}
    for f in OWN:
        data = Path(f).read_bytes()
        if not f.endswith(BINARY):
            data = norm(data)
            if b"\0" in data:
                sys.exit(f"{f}: NUL bytes, a stale read")
        blobs[f] = data
    old = {f: git("show", f"{head}:{f}") for f in SCRIPTED}
    blobs.update(scripted(old))
    before.update(old)

    plan = git("show", f"{head}:{PLAN}").decode("utf-8")
    if "\n## 177. " in plan:
        sys.exit("the plan holds a Section 177 already")
    section = norm(Path(f"{HERE}/section177.md").read_bytes()).decode("utf-8")
    blobs[PLAN] = (plan.rstrip("\n") + "\n\n" + section).encode("utf-8")
    before[PLAN] = plan.encode("utf-8")
    readme = git("show", f"{head}:{README}").decode("utf-8")
    if "`app_icons/" in readme or readme.count(FIG_ANCHOR) != 1:
        sys.exit("README: this work's rows are there already, or the figure row's anchor is not there once")
    at = readme.index(FIG_ANCHOR)
    readme = readme[:at] + FIG_ROW + readme[at:]
    blobs[README] = (readme.rstrip("\n") + "\n" + ROWS).encode("utf-8")
    before[README] = git("show", f"{head}:{README}")

    fd, idx = tempfile.mkstemp(prefix="scm-index-")
    os.close(fd)
    os.remove(idx)
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    git("read-tree", head, env=env)
    shas = {}
    for f, data in blobs.items():
        mode = (git("ls-tree", head, "--", f).decode().split() or ["100644"])[0]
        if f in EXECUTABLE:
            mode = "100755"
        sha = git("hash-object", "-w", "--stdin", f"--path={f}", inp=data).decode().strip()
        shas[f] = sha
        git("update-index", "--add", "--cacheinfo", f"{mode},{sha},{f}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    c = git("commit-tree", tree, "-p", head, "-F", "-", inp=msg.encode()).decode().strip()
    os.remove(idx)
    print("commit", c, "on", head[:8])
    print(git("diff", "--stat", head, c).decode())
    names = set(git("diff", "--name-only", head, c).decode().split())
    if names != set(blobs):
        sys.exit(f"the commit's paths differ from this work's: {sorted(names ^ set(blobs))}")
    if "--update" not in sys.argv:
        return
    git("update-ref", "-m", "commit: the programs' icons (plan Section 177)", "refs/heads/main", c, head)

    # the shared working files: the new blob where the file was HEAD's, else the same edits on the working file
    work = {f: Path(f).read_bytes() for f in before}
    # (edit_app_icons.py needs all seven files: the working copies of all of them, the result taken for those that
    # differ from HEAD's blob; the first run passed only those and stopped here, after the update-ref, see
    # finish_app_icons.py)
    redo = {f: d for f, d in scripted({f: work[f] for f in SCRIPTED}).items() if norm(work[f]) != norm(before[f])}
    for f in before:
        p, w = Path(f), work[f]
        crlf = b"\r\n" in w
        if norm(w) == norm(blobs[f]):
            continue
        if norm(w) == norm(before[f]):
            new = blobs[f]
        elif f in redo:
            new = redo[f]
        elif f == PLAN:
            new = norm(w).rstrip(b"\n") + b"\n\n" + section.encode("utf-8")
            print(f"{f}: the working file held other edits; the section appended after them")
        elif f == README and norm(w).decode("utf-8").count(FIG_ANCHOR) == 1:
            s = norm(w).decode("utf-8")
            at = s.index(FIG_ANCHOR)
            new = ((s[:at] + FIG_ROW + s[at:]).rstrip("\n") + "\n" + ROWS).encode("utf-8")
            print(f"{f}: the working file held other edits; this work's rows added to it")
        else:
            print(f"{f}: the working file differs from HEAD's blob: left as it is, the rows are in the commit only")
            continue
        tmp = p.with_name(p.name + ".tmp-app-icons")
        tmp.write_bytes(new.replace(b"\n", b"\r\n") if crlf else new)
        os.replace(tmp, p)
    lock = Path(".git/index.lock")
    if lock.exists() and lock.stat().st_size == 0:
        print("an empty .git/index.lock was there before the reset: removed")
        lock.unlink()
    r = subprocess.run(["git", "reset", "-q", "--", *blobs.keys()], capture_output=True)
    print("index:", "reset for the paths" if r.returncode == 0 else r.stderr.decode(errors="replace").strip())
    print("main ->", c[:8])

    # every committed blob against the file as Python reads it (Git on Drive can read stale bytes)
    bad = []
    for f, data in blobs.items():
        committed = git("cat-file", "blob", f"{c}:{f}")
        if committed != data:
            bad.append(f"{f}: the committed blob is not the bytes meant")
        if f in OWN:
            disk = Path(f).read_bytes()
            if (disk if f.endswith(BINARY) else norm(disk)) != committed:
                bad.append(f"{f}: the working file differs from the committed blob")
    print("blobs:", "all as meant" if not bad else "\n  " + "\n  ".join(bad))


if __name__ == "__main__":
    main()
