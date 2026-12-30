"""Plan Section 178.8, the gateway's streams written with stdio and the sizes before and after, committed to main
through a private index: section178_8.md appended after 178.7 (refused while a 178.8 exists or when 178.7 is not the
plan's last subsection), this work's rows appended to scripts_archive/README.md, and the scripts and Figure 521 from
their working files; every committed blob checked, the shared index given the new blobs for these paths alone, and
the working plan and README written with the committed text where they held HEAD's. The code itself stays on the
branch stdio-streams until the user decides. The identity is the repository's own.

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
AL = "notes/framework/scripts_archive/stdio_streams/"
SCRIPTS = [AL + n for n in ("edit_stdio.py", "stdio_sizes_nuc.sh", "fig_stdio_sizes.py", "section178_8.md",
                            "commit_section178_8.py")]
FIGURES = ["notes/framework/figures/framework_stdio_sizes.png"]
STATE = pathlib.Path(".git") / "section178_8_head"
ROWS = """
## The gateway's streams written with stdio (`stdio_streams/`, plan Section 178.8)

| Script | Purpose | Output |
|---|---|---|
| `stdio_streams/edit_stdio.py` | The six gateway sources' file and string streams written with stdio through `gateway/src/file_io.h` (branch `stdio-streams`). Argument: the repository root. | Historical |
| `stdio_streams/stdio_sizes_nuc.sh` | On the Linux test computer, the Linux package and the Android libraries of two exported commits, before and after, then the programs' sizes, the Android libraries stripped and compressed, and their locales' and streams' share. Arguments: the work folder, the Android HOME, and each commit's build number and hash. | `<work>/logs/sizes.txt`; Table 409 |
| `stdio_streams/fig_stdio_sizes.py` | Figure 521, how much smaller each program and archive became, as bars in kB, from the sizes written in it. | `figures/framework_stdio_sizes.png` |
| `stdio_streams/section178_8.md` | The text of plan Section 178.8 as appended. | Historical |
| `stdio_streams/commit_section178_8.py` | Section 178.8, these rows, the scripts and Figure 521 committed through a private index from HEAD's text. Arguments: `prepare`, `finish`. Run from the repository's root. | Historical |
"""
MSG = """Plan 178.8: the gateway's streams written with stdio, 455 kB less on Linux, 73 kB on Windows, none on Android

The user asked to try writing the six gateway sources' <fstream> and <sstream> uses with stdio on a branch and to
measure the size, small differences of behaviour allowed so long as every feature works. Branch stdio-streams
(a17a1aaa, not merged): gateway/src/file_io.h (fopen_path, FilePtr, read_whole_file, write_whole_file) for the 14
stream objects; the Windows development build passes every check (calibration, impedance, Thiele-Small CSV, files'
zip, recorder's ZIP64 download and HDF5 export among them), no warning. Sizes (Table 409, Figure 521): Linux
gateway 9.715 to 9.260 MB and .tar.gz 7.456 to 7.293 MB; Windows gateway.exe 7.209 to 7.136 MB and zip 6.424 to
6.389 MB; Android libgateway.so 2312 bytes less, librecorder.so the same. On Android libc++'s own std::filesystem
operations refer to basic_ifstream (lld --why-extract: std::filesystem::absolute in files_data.cpp takes
operations.cpp.o, then ios.instantiations, ios and locale), so the streams and locales stay; 178.7's attribution of
the recorder's locales to the six sources was wrong on Android and is corrected. Nothing merged.
"""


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
    if "\n### 178.8 " in text:
        raise SystemExit("the plan already has a 178.8")
    k = text.rfind("\n### ")
    if not text[k:].startswith("\n### 178.7 ") or text.find("\n## ", k) >= 0:
        raise SystemExit("178.7 is not the plan's last subsection: look where 178.8 belongs")
    sub = (HERE / "section178_8.md").read_text(encoding="utf-8").replace("\r\n", "\n").strip("\n") + "\n"
    return text.rstrip("\n") + "\n\n" + sub


def edit_readme(text):
    if "(`stdio_streams/`, plan Section 178.8)" in text:
        raise SystemExit("the README already has these rows")
    return text.rstrip("\n") + "\n" + ROWS


EDITS = {PLAN: edit_plan, README: edit_readme}


def wanted(head):
    head_text = lambda p: lf(git("cat-file", "-p", f"{head}:{p}")).decode("utf-8")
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
        if lf(raw) == lf(git("cat-file", "-p", f"{head}:{path}")):
            p.write_bytes(want[path].replace(b"\n", b"\r\n") if b"\r\n" in raw else want[path])
        else:
            print(f"{path} differs from HEAD's text in the working tree: left as it is")
    STATE.unlink()
    print("commit", new[:8])


if __name__ == "__main__":
    commands = {"prepare": prepare, "finish": finish}
    if len(sys.argv) == 2 and sys.argv[1] in commands:
        commands[sys.argv[1]]()
    else:
        raise SystemExit(__doc__)
