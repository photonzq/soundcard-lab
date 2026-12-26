"""Commits plan Section 158 (a fast FFT for doubles on ARM boards: the permissive libraries with NEON kernels, and what
pulling one in takes) through a temporary index (TEMP_INDEX): the plan rebuilt from HEAD's version by
notes_section158.py in a scratch copy and compared with the working file; .gitignore and the archive index from HEAD's
versions with this change's lines (also written into the working files); and the new files as they are: the section's
text and scripts, the two research records and Figure 470's PNG (its PDF stays in the ignored local/ folder). What
other sessions have changed in the same working files stays out. Modes kept; the branch moves only if it is still at
HEAD. Run from the repository root with the repository's own identity set.

Usage: python commit_section158.py [--dry-run]"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

A = "notes/framework/scripts_archive/"
D = A + "fft_neon/"
R = "notes/framework/research_records/fft_neon/"
README = A + "README.md"
PLAN = "notes/framework/framework_plan.md"
IGNORE = ".gitignore"
NEW = [D + "section158.md", D + "notes_section158.py", D + "fig_fft_neon.py", D + "armdocs.py",
       D + "commit_section158.py", R + "open_source_libraries.md", R + "vendor_and_fftw.md"]
BINARY = ["notes/framework/figures/framework_fft_neon_backend.png"]
IGNORE_LINE = "notes/framework/research_records/fft_neon/local/\n"
ROWS = (
    "| `fft_neon/section158.md` | The text of plan Section 158: what `fft.h`'s double-precision transform asks of a "
    "library, the permissive libraries with NEON kernels for doubles (Table 377), their published AArch64 speeds, three "
    "findings about the builds (the CMake-built FFTW is scalar on AArch64), what pulling PFFFT, SLEEF's DFT, ducc0, FFTW "
    "with NEON or Arm's libraries in would take (Table 378, Figure 470) and the choices for the user. | Historical |\n"
    "| `fft_neon/notes_section158.py` | Appends `section158.md` to the plan after Section 157, wrapped at 120 columns "
    "(paragraphs, captions and list items; tables, headings and images as they are). Idempotent. Argument: the "
    "repository root. | Historical |\n"
    "| `fft_neon/fig_fft_neon.py` | Figure 470 (`framework_fft_neon_backend`): the double-precision FFT of an AArch64 "
    "build with PFFFT, a proposal, drawn with `flow_style.py` and its layout check; PNG to `figures/`, PDF to the "
    "ignored `research_records/fft_neon/local/`. | Historical |\n"
    "| `fft_neon/armdocs.py` | Reads pages of Arm's documentation service through its JSON interface (its web pages "
    "render in JavaScript) and prints their text, as the survey read Arm Performance Libraries' reference guide. "
    "Arguments: the document id, the version, the page slugs. | Reusable |\n"
    "| `fft_neon/commit_section158.py` | The commit: the plan rebuilt from HEAD by `notes_section158.py`, `.gitignore` "
    "and the index from HEAD with this change's lines, the new files, through a temporary index. | Historical |\n")
MSG = (b"Plan Section 158: a fast FFT for doubles on ARM boards, as the user asked; notes only, nothing built. "
       b"PFFFT's marton78 fork (BSD-style), SLEEF's DFT (BSL-1.0) and ducc0's FFT (BSD-3 option) have NEON kernels for "
       b"doubles; PFFFT's published AArch64 figures run 2.0 to 2.5 times pocketfft and 1.2 to 1.5 times FFTW with NEON "
       b"(Table 377). Findings: the dependency script's CMake-built FFTW has no NEON on AArch64 (FFTW's configure has "
       b"it for doubles), distribution FFTW builds are scalar for doubles, pocketfft runs one transform scalar. What "
       b"pulling each in takes (Table 378, Figure 470): fft.h unchanged unless the inverse gains a work argument or "
       b"aligned arrays are required; the choices for the user. Research records in research_records/fft_neon\n")


def git(*args, input=None, env=None, text=True):
    res = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if res.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {res.stderr.decode()}")
    return res.stdout.decode().strip() if text else res.stdout


def with_rows(text):
    if "`fft_neon/commit_section158.py`" in text:
        return text
    if not text.endswith("\n"):
        raise SystemExit("the archive index does not end with a line end")
    return text + ROWS


def with_ignore(text):
    if IGNORE_LINE in text:
        return text
    lines = text.split("\n")
    last = max((i for i, l in enumerate(lines) if l.startswith("notes/framework/research_records/")
                and l.rstrip().endswith("/local/")), default=None)
    if last is None:
        raise SystemExit(".gitignore has no research_records local folder to follow")
    lines.insert(last + 1, IGNORE_LINE.rstrip("\n"))
    return "\n".join(lines)


def rewrite(path, fn):
    raw = pathlib.Path(path).read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    new = fn(raw.replace("\r\n", "\n"))
    pathlib.Path(path).write_bytes((new.replace("\n", "\r\n") if crlf else new).encode("utf-8"))
    return new.encode("utf-8")


work = {README: rewrite(README, with_rows), IGNORE: rewrite(IGNORE, with_ignore)}

old = git("rev-parse", "HEAD")
blobs = {}
scratch = pathlib.Path(tempfile.mkdtemp(prefix="sec158-"))
try:
    dst = scratch / PLAN
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(git("show", f"{old}:{PLAN}", text=False))
    r = subprocess.run([sys.executable, D + "notes_section158.py", str(scratch)], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"notes_section158.py on HEAD's plan failed: {r.stdout}{r.stderr}")
    data = dst.read_bytes().replace(b"\r\n", b"\n")
    w = pathlib.Path(PLAN).read_bytes().replace(b"\r\n", b"\n")
    print(("same as the working file: " if data == w else "DIFFERS from the working file: ") + PLAN)
    blobs[PLAN] = data
finally:
    shutil.rmtree(scratch, ignore_errors=True)
blobs[README] = with_rows(git("show", f"{old}:{README}", text=False).decode("utf-8")).encode("utf-8")
blobs[IGNORE] = with_ignore(git("show", f"{old}:{IGNORE}", text=False).decode("utf-8")).encode("utf-8")
for path in (README, IGNORE):
    head_has = blobs[path]
    print(f"{path}: HEAD plus this change's lines ({len(head_has)} bytes); the working file has "
          f"{'the same' if head_has == work[path] else 'other sessions edits besides'}")
for path in NEW:
    blobs[path] = pathlib.Path(path).read_bytes().replace(b"\r\n", b"\n")
for path in BINARY:
    blobs[path] = pathlib.Path(path).read_bytes()
if "--dry-run" in sys.argv:
    print("dry run: nothing committed")
    raise SystemExit(0)

env = dict(os.environ, GIT_INDEX_FILE=os.environ["TEMP_INDEX"])
git("read-tree", old, env=env)
for path, data in blobs.items():
    if path not in BINARY:
        assert b"\x00" not in data and b"\r" not in data, path
    b = git("hash-object", "-w", "--stdin", input=data)
    assert subprocess.run(["git", "cat-file", "blob", b], capture_output=True).stdout == data
    listed = git("ls-tree", old, "--", path)
    mode = listed.split()[0] if listed else "100644"
    git("update-index", "--add", "--cacheinfo", f"{mode},{b},{path}", env=env)
tree = git("write-tree", env=env)
new = git("commit-tree", tree, "-p", old, input=MSG)
git("update-ref", "refs/heads/main", new, old)
print("commit", new, "on", old)
