"""The two commits of the LLVM build on Linux, through a private index:
  warnings  the code clang 18's -Wall -Wextra warned of, fixed (engine diagnostics, a gateway check, the gateway's
            correlation part, the gateway checks' warning flag);
  build     the build with LLVM: the presets, build.sh's, build_deps_linux.sh's and build_package_linux.sh's
            --compiler, packaging/build_llvm_linux.sh, start.sh's help, BUILDING.md's section, this work's scripts and
            their rows in scripts_archive/README.md.
Each file is taken from the working tree (line ends made LF), whose changes were checked to be this work's alone against
main 6a2543a2: the script refuses if main changed any of them since. The README is built from HEAD's text with the rows
added. Every committed blob is checked, and the shared index given the new blobs for these paths alone.

  prepare warnings|build     writes the tree on HEAD and prints it with the diff's files
  finish warnings|build T    commits tree T on the HEAD it was built from and moves main only from that HEAD

Run from the repository root.
"""
import os
import pathlib
import subprocess
import sys
import tempfile

BASE = "6a2543a2"
AL = "notes/framework/scripts_archive/llvm_build/"
README = "notes/framework/scripts_archive/README.md"
SETS = {
    "warnings": [
        "engine/diagnostics/asio_core_checks.cpp", "engine/diagnostics/correlation_checks.cpp",
        "engine/diagnostics/fft_checks.cpp", "engine/diagnostics/platform_checks.cpp",
        "engine/diagnostics/spectrum_extras_checks.cpp", "gateway/checks/arb_stream_check.cpp",
        "gateway/src/correlation.cpp", "gateway/CMakeLists.txt",
    ],
    "build": [
        "build.sh", "start.sh", "CMakeLists.txt", "CMakePresets.json", "engine/CMakePresets.json",
        "gateway/CMakePresets.json", "packaging/build_deps_linux.sh", "packaging/build_package_linux.sh",
        "packaging/build_llvm_linux.sh", "BUILDING.md",
        AL + "linux_clang_trial.sh", AL + "linux_e2e_run.sh", AL + "msvc_lambda_test.cpp", AL + "commit_llvm_build.py",
    ],
}
ROWS = """
## The build with LLVM on Linux (`llvm_build/`; BUILDING.md, "A build with LLVM")

| Script | Purpose | Output |
|---|---|---|
| `llvm_build/linux_clang_trial.sh` | The first build with clang: `build.sh --fresh --run-checks` with `CC=clang CXX=clang++` from an exported tree, `HOME` pointed at a scratch folder; the warning and error lines kept, each once with its count. Argument: the work folder, the export in `src/`. | `<work>/logs/build.log`, `build.status`, `warnings.txt` |
| `llvm_build/msvc_lambda_test.cpp` | That MSVC (`/std:c++20 /permissive- /W4 /utf-8`) takes a constant used, not captured, in a lambda, as three engine diagnostics now do, and that the UTF-8 sample of `platform_checks.cpp` in one literal gives the same bytes as the two it was. | Printed |
| `llvm_build/linux_e2e_run.sh` | The first end-to-end run: `packaging/build_llvm_linux.sh` with the real home folder, then the GCC path the change must leave as it was (`build.sh --run-checks` in a scratch home folder, `build_package_linux.sh`, `package_check_linux.py`). Arguments: the work folder and the logs' folder. Run from main 6a2543a2 with this work laid over it: the LLVM chain passed in 11 minutes; the GCC path was stopped before its build at the user's word. | The logs and a `status` file |
| `llvm_build/commit_llvm_build.py` | The two commits (`warnings`, `build`) through a private index. Arguments: `prepare SET`, `finish SET T`. Run from the repository's root. | Historical |
"""
MSGS = {
    "warnings": (
        "The code clang 18 warned of (its -Wall -Wextra), fixed, with nothing changed for gcc or MSVC: three engine "
        "diagnostics no longer capture a constant their lambdas use without an odr-use (MSVC /permissive- /W4 takes "
        "it, checked); platform_checks writes its UTF-8 sample in one literal (\\x65 for the e after the sharp s, the "
        "same bytes) instead of two joined in an array; asio_core_checks drops a sum it never used; arb_stream_check "
        "checks the sum it kept, that the reads of odd sizes cover every frame; the gateway's correlation part drops a "
        "table of setting names nothing used (default_settings lists them); and the gateway checks' "
        "-Wno-missing-field-initializers moves to their source files, whose options come after gateway_lib's -Wextra, "
        "which clang otherwise lets turn the warning on again. Checks: the engine's diagnostics, every gateway check "
        "program and the page checks pass with clang on the Linux test computer, with no warning; MSVC takes the "
        "lambdas and the literal (a test file); gcc's build of these is left to the next GCC builds, at the user's "
        "word\n"),
    "build": (
        "A build with LLVM on Linux (BUILDING.md, \"A build with LLVM\"), GCC staying the default: presets "
        "linux-clang-release for the engine and the gateway and package-linux-clang for the package (clang, clang++, "
        "-fuse-ld=lld; build folders beside GCC's; the archive's name ending in -clang through SCM_PACKAGE_SUFFIX); "
        "--compiler gcc|clang in build.sh, packaging/build_deps_linux.sh (the libraries built with clang into "
        "~/soundcard-deps/install-clang) and packaging/build_package_linux.sh (with --fresh); and "
        "packaging/build_llvm_linux.sh, the whole chain end to end with clang: the libraries when missing, the programs "
        "and every check without a sound card, the package and its check, reusing what was built before, a log per "
        "step and a summary. start.sh's help names the preset. Run end to end on the Linux test computer from main "
        "6a2543a2 (clang and lld 18.1.3, 11 minutes with the libraries): no compiler warning, every check and the "
        "package's 144 checks passed. The GCC path was stopped before its build at the user's word, the next GCC "
        "builds testing it\n"),
}
STATE = pathlib.Path(".git") / "llvm_build_head"


def git(*args, data=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], input=data, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args[:3])} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout


def lf(b):
    if b"\0" in b:
        raise SystemExit("a NUL byte: the file was read stale")
    return b.replace(b"\r\n", b"\n")


def edit_readme(text):
    if "`llvm_build/linux_clang_trial.sh`" in text:
        raise SystemExit("the README already has these rows")
    return text.rstrip("\n") + "\n" + ROWS


def wanted(head, which):
    files = SETS[which]
    changed = git("diff", "--name-only", BASE, head, "--", *files).decode().split()
    if changed:
        raise SystemExit(f"main changed these since {BASE}: {changed}; take their changes in first")
    want = {path: lf(pathlib.Path(path).read_bytes()) for path in files}
    if which == "build":
        want[README] = edit_readme(git("cat-file", "-p", f"{head}:{README}").decode("utf-8")).encode("utf-8")
    return want


def blob(data):
    return git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()


def prepare(which):
    head = git("rev-parse", "HEAD").decode().strip()
    want = wanted(head, which)
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(pathlib.Path(tmp) / "index"))
        git("read-tree", head, env=env)
        for path, data in want.items():
            mode = "100755" if path.endswith(".sh") and git("ls-tree", head, "--", path).decode().startswith("100755") \
                else "100644"
            if path == "packaging/build_llvm_linux.sh":
                mode = "100755"
            git("update-index", "--add", "--cacheinfo", f"{mode},{blob(data)},{path}", env=env)
        tree = git("write-tree", env=env).decode().strip()
    STATE.write_text(head + "\n")
    print("tree", tree, "on", head[:8])
    print(git("diff-tree", "-r", "--stat=120", head, tree).decode())


def finish(which, tree):
    head = STATE.read_text().strip()
    now = git("rev-parse", "HEAD").decode().strip()
    if now != head:
        raise SystemExit(f"main moved from {head[:8]} to {now[:8]}: prepare again")
    new = git("commit-tree", tree, "-p", head, "-F", "-", data=MSGS[which].encode()).decode().strip()
    git("update-ref", "refs/heads/main", new, head)
    STATE.unlink()
    for path, data in wanted(head, which).items():
        if git("cat-file", "-p", f"{new}:{path}") != data:
            raise SystemExit(f"committed blob of {path} differs from its text")
        mode = git("ls-tree", new, "--", path).decode().split()[0]
        git("update-index", "--add", "--cacheinfo", f"{mode},{blob(data)},{path}")
    print("commit", new[:8])


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "prepare" and sys.argv[2] in SETS:
        prepare(sys.argv[2])
    elif len(sys.argv) == 4 and sys.argv[1] == "finish" and sys.argv[2] in SETS:
        finish(sys.argv[2], sys.argv[3])
    else:
        raise SystemExit(__doc__)
