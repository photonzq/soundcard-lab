"""Light checks of the Windows package scripts' new steps, without building anything (plan Section 38.11):

1. The download step of packaging\\build_deps_windows.cmd: the script up to its downloads, with its :fetch routine, run
   with USERPROFILE pointed at an empty folder. Each source release must be downloaded with Windows' curl and its
   SHA-256 checked with certutil; a second run must find the files and check them again without downloading; a file
   with one byte added must be refused, with exit code 1.
2. The build folder's check of packaging\\build_package_windows.cmd: its lines from the build folder's path to the
   choice of --fresh, run from a folder whose path holds a space, against a cache that names that folder (no --fresh),
   the same path in other letter case (no --fresh: Windows' paths ignore case), another folder (--fresh, with its
   message) and no cache at all (no --fresh).

Only those lines of the scripts are copied into a scratch folder, in CRLF as the scripts are; nothing is built and no
file of the repository changes. Each check prints its value, the reference and the outcome.

    python check_package_scripts_windows.py [--keep]
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
DEPS_CMD = REPO / "packaging" / "build_deps_windows.cmd"
PACKAGE_CMD = REPO / "packaging" / "build_package_windows.cmd"
ARCHIVES = ["zlib-1.3.1.tar.gz", "hdf5-1.14.6.tar.gz", "fftw-3.3.10.tar.gz", "zlib-ng-2.2.4.tar.gz"]
FAILED = []


def check(name, value, reference):
    ok = value == reference
    print(f"{'ok  ' if ok else 'FAIL'} {name}: value {value!r}, reference {reference!r}")
    if not ok:
        FAILED.append(name)


def lines_of(path):
    return path.read_bytes().decode("utf-8").replace("\r\n", "\n").split("\n")


def write_cmd(path, lines):
    path.write_bytes("\r\n".join(lines).encode("utf-8") + b"\r\n")


def run_cmd(script, profile):
    env = dict(os.environ, USERPROFILE=str(profile))
    r = subprocess.run(["cmd.exe", "/c", str(script)], env=env, capture_output=True, text=True, errors="replace")
    return r.returncode, r.stdout + r.stderr


def downloads(scratch):
    src = lines_of(DEPS_CMD)
    cut = next(i for i, ln in enumerate(src) if ln.startswith("if not exist zlib-1.3.1 tar"))
    sub = next(i for i, ln in enumerate(src) if ln.startswith("rem :fetch"))
    script = scratch / "fetch_only.cmd"
    write_cmd(script, src[:cut] + ["echo downloads checked", "exit /b 0", ""] + src[sub:])
    profile = scratch / "profile"
    profile.mkdir()
    code, out = run_cmd(script, profile)
    print(out.strip())
    check("first run: exit code", code, 0)
    check("first run: archives downloaded", out.count("downloading "), 4)
    check("first run: sums checked", out.count("SHA-256 checked"), 4)
    folder = profile / "soundcard-deps" / "src"
    check("first run: archives in soundcard-deps\\src", sorted(p.name for p in folder.glob("*.tar.gz")),
          sorted(ARCHIVES))
    check("first run: no partial download left", sorted(p.name for p in folder.glob("*.part")), [])
    code, out = run_cmd(script, profile)
    check("second run: exit code", code, 0)
    check("second run: nothing downloaded", out.count("downloading "), 0)
    check("second run: sums checked", out.count("SHA-256 checked"), 4)
    with open(folder / ARCHIVES[0], "ab") as f:
        f.write(b"x")
    code, out = run_cmd(script, profile)
    print(out.strip().splitlines()[-1] if out.strip() else "")
    check("a changed archive: exit code", code, 1)
    check("a changed archive: refused by its sum (1 = yes)", int(f"{ARCHIVES[0]}: SHA-256 " in out and "expected" in out),
          1)


def build_folder(scratch):
    src = lines_of(PACKAGE_CMD)
    a = next(i for i, ln in enumerate(src) if ln.startswith('set "BUILD='))
    b = next(i for i, ln in enumerate(src) if ln.startswith("if defined FRESH echo"))
    here = scratch / "src copy"
    here.mkdir()
    script = scratch / "fresh_only.cmd"
    write_cmd(script, ["@echo off", "setlocal", f'cd /d "{here}" || exit /b 1'] + src[a:b + 1]
              + ["echo FRESH=[%FRESH%]"])
    profile = scratch / "profile2"
    cache = profile / "soundcard-package-build" / "windows" / "CMakeCache.txt"
    cache.parent.mkdir(parents=True)
    fwd = str(here).replace("\\", "/")
    cases = [("a cache naming this folder", fwd, "FRESH=[]", False),
             ("the same path in other letter case", fwd.upper(), "FRESH=[]", False),
             ("a cache naming another folder", "C:/elsewhere/soundcard copy", "FRESH=[--fresh]", True),
             ("no cache", None, "FRESH=[]", False)]
    for what, home, want, message in cases:
        if home is None:
            cache.unlink()
        else:
            cache.write_text("# CMakeCache\nCMAKE_BUILD_TYPE:STRING=Release\n"
                             f"CMAKE_HOME_DIRECTORY:INTERNAL={home}\nCMAKE_LINKER:FILEPATH=x\n", encoding="utf-8")
        code, out = run_cmd(script, profile)
        last = out.strip().splitlines()[-1] if out.strip() else ""
        check(f"{what}: exit code", code, 0)
        check(f"{what}: choice", last, want)
        check(f"{what}: the afresh message shown (1 = yes)", int("configuring it afresh" in out), int(message))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--keep", action="store_true", help="keep the scratch folder")
    args = ap.parse_args()
    scratch = Path(tempfile.mkdtemp(prefix="pkgscript-check-"))
    try:
        print("== the download step of build_deps_windows.cmd")
        downloads(scratch)
        print("== the build folder's check of build_package_windows.cmd")
        build_folder(scratch)
    finally:
        if args.keep:
            print(f"scratch kept: {scratch}")
        else:
            shutil.rmtree(scratch, ignore_errors=True)
    print("all checks passed" if not FAILED else f"{len(FAILED)} checks failed: {FAILED}")
    return 1 if FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
