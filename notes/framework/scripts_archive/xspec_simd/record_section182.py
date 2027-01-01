"""Plan Section 182, the cross-spectrum's accumulation in vector instructions (the text of section182.md beside this
script), appended at the end of the plan; this folder's section appended to the scripts' index; the folder of its
figures' PDFs added to .gitignore beside the other such folders; and in engine/src/vector_kernels.h the comment on
vk_xspec_accumulate given the source of MSVC's default (Microsoft Learn's page on /fp). With --commit and a message
file, all four are committed on main through a temporary index together with this folder's scripts and the six PNGs
the section embeds.

The committed text of each file is HEAD's text (git show HEAD:<path>) with these hunks alone, never the working file,
which other sessions may be editing and which git can read stale in the Drive checkout. A working file is written only
when it holds HEAD's text (or the result already); when it holds other changes, the hunks are applied to it as it
stands if each anchor occurs there once, else it is left alone and said so. Every new line outside a table or a heading
is at most 120 characters. Main is moved only if it is still the HEAD read; the shared index's entries for these paths
are then set to the new blobs, and the committed blobs are read back. Git is given the bytes on its standard input.

Usage, from anywhere:
    python record_section182.py <repository root> [--check | --write | --commit <message file>]
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

PLAN = "notes/framework/framework_plan.md"
INDEX = "notes/framework/scripts_archive/README.md"
IGNORE = ".gitignore"
HEADER = "engine/src/vector_kernels.h"
FOLDER = "notes/framework/scripts_archive/xspec_simd"
SCRIPTS = [f"{FOLDER}/{name}" for name in (
    "inspect_codegen_msvc.cmd", "inspect_codegen_listing.py", "accumulate_bench.cpp", "accumulate_bench_msvc.cmd",
    "send_overlay.py", "linux_checks_run.sh", "build_checks_windows.cmd", "build_checks_windows.ps1", "commit_files.py",
    "inspect_kernels_msvc.cmd", "count_kernel_instructions.py", "inline_runs.sh", "fig_xspec_simd_time.py",
    "fig_xspec_simd_designs.py", "section182.md", "record_section182.py")]
FIGURES = [f"notes/framework/figures/{name}.png" for name in (
    "framework_xspec_simd_time", "framework_xspec_simd_plain", "framework_xspec_simd_kernels",
    "framework_xspec_simd_contract", "framework_xspec_simd_threads", "framework_xspec_simd_fft")]
IGNORE_ANCHOR = "notes/framework/research_records/decay_gl/local/\n"
IGNORE_LINE = "notes/framework/research_records/xspec_simd/local/\n"
HEADER_OLD = ("// the plain loop's bits exactly (the reason is vk_fir_block's above; engine/CMakeLists.txt "
              "compiles this file without\n// contraction on GCC and Clang, and MSVC does not contract by default).\n")
HEADER_NEW = ("// the plain loop's bits exactly (the reason is vk_fir_block's above; engine/CMakeLists.txt "
              "compiles this file without\n// contraction on GCC and Clang, and MSVC makes none under its default "
              "/fp:precise from "
              "Visual Studio 2022 on:\n// Microsoft Learn, \"/fp (Specify floating-point behavior)\", section "
              "\"/fp:precise\",\n"
              "// https://learn.microsoft.com/en-us/cpp/build/reference/fp-specify-floating-point-behavior).\n")
ROWS = r"""
## The cross-spectrum's accumulation in vector instructions (`xspec_simd/`, plan Section 182)

| Script | What it does | Output |
|---|---|---|
| `xspec_simd/inspect_codegen_msvc.cmd` | MSVC's code of `engine/src/xspectrum.cpp` as it stands: compiled alone with `/O2` and with `/O2 /arch:AVX2`, each with an assembly listing (`/FAs`), and once with `/Qvec-report:2`, into a scratch folder. Run on the file as it was before commit 6d6066c8. Arguments: the repository's root and the scratch folder. | Table 415, MSVC's loop |
| `xspec_simd/inspect_codegen_listing.py` | The accumulation loop's instructions in those listings, counted as scalar multiplies, packed multiplies and fused multiply-adds, and the vectorizer's messages for the file. Argument: the scratch folder. | Table 415, MSVC's loop |
| `xspec_simd/accumulate_bench.cpp` | A standalone copy of the loop with SSE2 and AVX forms written for the comparison, checked bit for bit in 24 cases, then timed at five transform lengths. | 182.2, the first comparison |
| `xspec_simd/accumulate_bench_msvc.cmd` | Builds `accumulate_bench.cpp` with MSVC at `/O2` in a scratch folder and runs it. Arguments: the repository's root and the scratch folder. | 182.2, the first comparison |
| `xspec_simd/send_overlay.py` | Sends files of the working tree, CR LF made LF, to a folder on the Linux test computer as a tar through ssh. Arguments: the repository's root, the host, the remote folder and the paths; the host is never written into the repository. | Tool |
| `xspec_simd/linux_checks_run.sh` | On the Linux test computer: an export of the engine at a commit (`prepare`), the GCC build with its checks and `simd_checks --time` (`linux`), and the Android build of `simd_checks` with the NEON kind's instructions counted (`android`). Arguments: the mode, the work folder and, for `prepare`, the commit. | Table 416's Linux values, Table 415's NEON kind, 182.6 |
| `xspec_simd/build_checks_windows.cmd` | Builds `simd_checks`, `dsp_checks` and `command_checks` with the preset msvc-release into the build folder given and runs them, `simd_checks` also with `--time`. Arguments: the repository's root and the build folder. | Table 416's laptop values, 182.6 |
| `xspec_simd/build_checks_windows.ps1` | Runs `build_checks_windows.cmd` at below-normal priority, its output into a log beside the build folder, and prints the log's lines that matter. Arguments: `-Repo` and `-Build`. | 182.6 |
| `xspec_simd/commit_files.py` | Commits working files that no other session edits through a temporary index, printing each file's count of changed lines and refusing an unchanged one; it made commit 6d6066c8. Arguments: the repository's root, the message file and the paths. | Historical |
| `xspec_simd/inspect_kernels_msvc.cmd` | Disassembles `vector_kernels.cpp`'s object file of a Windows build (`dumpbin /disasm`) into a scratch folder and counts the kernels' instructions with `count_kernel_instructions.py`. Arguments: the build folder and the scratch folder. | Table 415, MSVC's kernels |
| `xspec_simd/count_kernel_instructions.py` | The floating-point and shuffle instructions of `xspec_scalar`, `xspec_sse2`, `xspec_avx` and `xspec_bin` in a `dumpbin` disassembly, by mnemonic, with the count of fused multiply-adds. Argument: the disassembly. | Table 415, MSVC's kernels |
| `xspec_simd/inline_runs.sh` | The commands run by hand on the Linux test computer, each behind a mode: GCC's and the NDK clang's code of the loop before 6d6066c8, the GCC build's kernels, and the two builds' flags; each mode's output is in the script's header. Arguments: the mode and the host. | Table 415 |
| `xspec_simd/fig_xspec_simd_time.py` | The time of one bin's accumulation against the transform length, from the values of Table 416 copied into it with their sources. | Figure 535, `framework_xspec_simd_time` (PDF in `research_records/xspec_simd/local/`, git-ignored) |
| `xspec_simd/fig_xspec_simd_designs.py` | One flow diagram per way of Section 182, with `flow_style.py` and its layout check: the loop as it was, explicit vector kernels, one compile option, the bins split between two threads, the transforms on two threads. Arguments: figure names, all without. | Figures 536 to 540, `framework_xspec_simd_*` (PDFs in `research_records/xspec_simd/local/`, git-ignored) |
| `xspec_simd/section182.md` | The text of plan Section 182, as `record_section182.py` puts it into the plan. | Historical |
| `xspec_simd/record_section182.py` | Section 182 appended to the plan, this section of the index, the PDF folder in `.gitignore`, and the source of MSVC's default in `vector_kernels.h`'s comment, committed on main through a temporary index with this folder's scripts and the six PNGs. Arguments: the repository's root, `--check`, `--write` or `--commit` and the message file. | Historical |
"""


def git(root, *args, data=None, env=None):
    done = subprocess.run(["git", "--no-optional-locks", "-C", str(root), *args], input=data, capture_output=True,
                          env=env)
    if done.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {done.stderr.decode('utf-8', 'replace')}")
    return done.stdout


def long_lines(text):
    return [line for line in text.split("\n") if not line.startswith(("|", "#")) and len(line) > 120]


def section(root):
    text = (root / FOLDER / "section182.md").read_bytes().decode("utf-8").replace("\r\n", "\n").strip("\n")
    if not text.startswith("## 182. "):
        raise SystemExit("section182.md does not start with its heading")
    if long_lines(text):
        raise SystemExit(f"section182.md: lines over 120 characters: {long_lines(text)}")
    return text


def with_hunks(text, path, root):
    """The text with this script's hunk for the path, or None when its anchor is not there exactly once."""
    if path == PLAN:
        if "\n## 182. " in text:
            return None
        return text.rstrip("\n") + "\n\n" + section(root) + "\n"
    if path == IGNORE:
        if text.count(IGNORE_ANCHOR) != 1 or IGNORE_LINE in text:
            return None
        return text.replace(IGNORE_ANCHOR, IGNORE_ANCHOR + IGNORE_LINE)
    if path == HEADER:
        if text.count(HEADER_OLD) != 1:
            return None
        if long_lines(HEADER_NEW):
            raise SystemExit(f"vector_kernels.h: lines over 120 characters: {long_lines(HEADER_NEW)}")
        return text.replace(HEADER_OLD, HEADER_NEW)
    if "(`xspec_simd/`, plan Section 182)" in text:
        return None
    if long_lines(ROWS):
        raise SystemExit(f"index rows: lines over 120 characters: {long_lines(ROWS)}")
    return text.rstrip("\n") + "\n" + ROWS


def expected(root):
    """HEAD's text of the plan, the index, .gitignore and the header with the hunks, by path, and HEAD's own text."""
    out, old = {}, {}
    for path in (PLAN, INDEX, IGNORE, HEADER):
        old[path] = git(root, "show", "HEAD:" + path).decode("utf-8")
        new = with_hunks(old[path], path, root)
        if new is None:
            raise SystemExit(f"{path}: HEAD's text has no single anchor, or holds the hunk already")
        out[path] = new
    return out, old


def write_working(root, path, new, old):
    """Writes the hunk into the working file as it stands, with its line endings; returns what was done."""
    target = root / path
    raw = target.read_bytes()
    crlf = b"\r\n" in raw
    text = raw.decode("utf-8").replace("\r\n", "\n")
    if text == new:
        return "holds the result already"
    if text == old:
        result = new
    else:
        result = with_hunks(text, path, root)
        if result is None:
            return "LEFT ALONE: it holds other changes and the anchor is not there once"
    target.write_bytes((result.replace("\n", "\r\n") if crlf else result).encode("utf-8"))
    return "written" if text == old else "written, keeping the other changes it held"


def commit(root, message_file):
    message = Path(message_file).read_bytes()
    if (root / ".git" / "index.lock").exists():
        raise SystemExit("the index is locked by another git command; nothing committed")
    if git(root, "symbolic-ref", "HEAD").decode().strip() != "refs/heads/main":
        raise SystemExit("HEAD is not main; nothing committed")
    head = git(root, "rev-parse", "HEAD").decode().strip()
    new_texts, old_texts = expected(root)
    contents = {path: text.encode("utf-8") for path, text in new_texts.items()}
    for path in SCRIPTS:
        contents[path] = (root / path).read_bytes().replace(b"\r\n", b"\n")
    for path in FIGURES:
        contents[path] = (root / path).read_bytes()  # a PNG as its bytes
    blobs = {path: git(root, "hash-object", "-w", "--stdin", data=data).decode().strip()
             for path, data in contents.items()}
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(Path(tmp) / "index"))
        git(root, "read-tree", head, env=env)
        for path, blob in blobs.items():
            git(root, "update-index", "--add", "--cacheinfo", f"100644,{blob},{path}", env=env)
        tree = git(root, "write-tree", env=env).decode().strip()
    new = git(root, "commit-tree", tree, "-p", head, "-F", "-", data=message).decode().strip()
    git(root, "update-ref", "refs/heads/main", new, head)
    for path, blob in blobs.items():
        git(root, "update-index", "--add", "--cacheinfo", f"100644,{blob},{path}")
    for path, data in contents.items():
        same = git(root, "show", f"{new}:{path}") == data
        print(f"{path}: {'committed as written' if same else 'DIFFERS in the commit'}")
    for path in (PLAN, INDEX, IGNORE, HEADER):
        print(f"{path} (working file): {write_working(root, path, new_texts[path], old_texts[path])}")
    print(f"main {head[:8]} -> {new[:8]}")


def main():
    root = Path(sys.argv[1]).resolve()
    if "--commit" in sys.argv[2:]:
        commit(root, sys.argv[sys.argv.index("--commit") + 1])
        return
    new_texts, old_texts = expected(root)
    for path, text in new_texts.items():
        if "--write" in sys.argv[2:]:
            print(f"{path}: {write_working(root, path, text, old_texts[path])}")
        else:
            added = text.count("\n") - old_texts[path].count("\n")
            print(f"{path}: HEAD's text with the hunk, {added} lines added")


if __name__ == "__main__":
    main()
