"""Plan Section 178, what each program of the release carries and the ways to ship it smaller, committed through a
private index: section178.md appended after Section 177 (refused while a Section 178 exists or a section follows 177),
this work's rows appended to scripts_archive/README.md, the git-ignore line of research_records/package_size/local/,
the scripts and Figure 519 from their working files; every committed blob checked, the shared index given the new blobs
for these paths alone, and the working plan, README and .gitignore written with the committed text where they held
HEAD's. The identity is the repository's own.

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
IGNORE = ".gitignore"
IGNORE_LINE = "notes/framework/research_records/package_size/local/"
AL = "notes/framework/scripts_archive/package_size/"
SCRIPTS = [AL + n for n in ("relink_with_map.ps1", "size_by_library.py", "fig_program_sizes.py", "section178.md",
                            "commit_section178.py")]
FIGURES = ["notes/framework/figures/framework_program_sizes.png"]
STATE = pathlib.Path(".git") / "section178_head"
ROWS = """
## What each program of the release carries (`package_size/`, plan Section 178)

| Script | Purpose | Output |
|---|---|---|
| `package_size/relink_with_map.ps1` | Relinks the Windows package build's `engine.exe`, `fft_wisdom.exe` and `gateway.exe` with the linker's map (`/MAP`) into a folder of its own, from the build's own link commands (`ninja -t commands`); the build's programs are left as they are. Argument: `-Out` the folder. | The three programs and their `.map` files |
| `package_size/size_by_library.py` | What each library brings into each program, from the maps: every symbol's extent to the next, summed by library and grouped (FFTW, HDF5, zlib-ng, zlib, the runtime, the program's own code); `.bss` and absolute symbols left out. Argument: the folder. | Its printed lines, in Table 406 |
| `package_size/fig_program_sizes.py` | Figure 519, the three programs as stacked bars by library group, from the maps. Argument: the folder. | `figures/framework_program_sizes.png` |
| `package_size/section178.md` | The text of plan Section 178 as appended. | Historical |
| `package_size/commit_section178.py` | Section 178, these rows and the git-ignore line, committed through a private index from HEAD's text. Arguments: `prepare`, `finish`. Run from the repository's root. | Historical |
"""
MSG = ("Plan Section 178: what each program of the release carries, as the user asked whether fft_wisdom overlaps "
       "the engine and the gateway and whether FFTW and the other large libraries should be shared libraries. From"
       " the Windows package's linker maps (relink_with_map.ps1, size_by_library.py): FFTW is 2.15 MB in each of "
       "the engine, fft_wisdom and the gateway, 42 % of those three programs; fft_wisdom is 88 % FFTW and 25 kB of"
       " its own code; HDF5 (2.48 MB) is in the gateway alone, so a shared HDF5 would grow the package (Table 406,"
       " Figure 519). The cases (Table 407): A, FFTW as one shared library (about 4.1 MB less, the zip about 1.65 "
       "MB less; the wisdom would have to cross as text, since fft.cpp hands FFTW a FILE* of its own runtime); B, "
       "fft_wisdom as a mode of the engine (2.45 MB less, 0.99 MB of the zip); C, the gateway without FFTW (not "
       "proposed); D, a solid archive (the Windows package 4.59 MB as a .tar.xz against the zip's 8.17 MB, Linux "
       "6.33 MB against 9.47 MB). Nothing in the code changed\n")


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
    if "\n## 178. " in text:
        raise SystemExit("the plan already has a Section 178")
    k = text.find("\n## 177. ")
    if k < 0 or text.find("\n## ", k + 1) >= 0:
        raise SystemExit("Section 177 is not the plan's last section: look where 178 belongs")
    sub = (HERE / "section178.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n") + "\n"
    return text.rstrip("\n") + "\n\n" + sub


def edit_readme(text):
    if "(`package_size/`, plan Section 178)" in text:
        raise SystemExit("the README already has these rows")
    return text.rstrip("\n") + "\n" + ROWS


def edit_ignore(text):
    if IGNORE_LINE in text.splitlines():
        raise SystemExit(".gitignore already has the line")
    return text.rstrip("\n") + "\n" + IGNORE_LINE + "\n"


EDITS = {PLAN: edit_plan, README: edit_readme, IGNORE: edit_ignore}


def wanted(head):
    head_text = lambda p: git("cat-file", "-p", f"{head}:{p}").decode("utf-8")
    want = {path: edit(head_text(path)).encode("utf-8") for path, edit in EDITS.items()}
    for path in SCRIPTS:
        want[path] = lf(pathlib.Path(path).read_bytes())
    for path in FIGURES:
        want[path] = pathlib.Path(path).read_bytes()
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
