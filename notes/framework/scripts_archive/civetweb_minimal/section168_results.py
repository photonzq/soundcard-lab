"""Plan Section 168.6 rewritten with what the builds and scans of 0ce5a954 showed (Windows, Linux, the Linux package, the
paused Android build), in the plan and in section168.md (beside this script) alike. Keeps the plan's line ends; refuses
unless the old 168.6 occurs once in each. Argument: the plan's path.
"""
import os
import sys

OLD_START = "### 168.6 What was checked, the fault it found, and what remains\n"
OLD_END = "If MD5 is still found in a program, the licences README's sentence on MD5 comes back.\n"

NEW = """### 168.6 What the builds and the scans of the programs show

The first Windows build of the change, before the user put off the builds, ran the check programs in alphabetical order
up to `main_check` before it was stopped. Two of `files_check`'s new checks failed, "Range with If-Range of another tag"
and "Range with If-Range of a date": they received the file from its third byte under a Content-Length of 16. The
sender set the range aside when If-Range turned it down, but still sought to the range's first byte. It now seeks to
the start unless it sends a range, and 0ce5a954 holds that fix.

On the user's word the change was then built again at 0ce5a954, on Windows and on the Linux test computer:

- Windows (msvc-release, `scripts_archive/civetweb_minimal/build_gateway_checks.ps1`): no compiler warning, and 42 of
  the 45 gateway check programs pass, `files_check` with all 526 of its checks. The other three, `engine_link_check`,
  `rec_trigger_check` and `recorder_check`, stopped at their first step, which creates a stand-in engine and needs the
  engine's shared-memory name to be free; Windows answered error 183 (the name exists) because the program's package
  was running on this computer. The same three pass on Linux.
- Linux (`build.sh --run-checks` in an export of 0ce5a954, `scripts_archive/civetweb_minimal/linux_android_run.sh`):
  no compiler warning, and all 45 gateway check programs and all 33 page checks pass. Of the engine's 11 diagnostics,
  `dsp_checks` fails one check of 1097: the filter figures' settling time to 99 % came out 0.502255876 s against the
  reference 0.502256035 s, an error of $1.6\\times10^{-7}$ s against a tolerance of $10^{-9}$ s. The engine is no part
  of this change, so this is a separate finding.
- The Linux package (`packaging/build_package_linux.sh`) built with no warning, and `packaging/package_check_linux.py`
  passes all its checks. Nothing was installed.
- Android (`build_android.sh --checks`) stopped first because the static HDF5 for Android lies under the Android work's
  own home folder, not under the real one. The rerun, with a home folder that links to those libraries
  (`scripts_archive/civetweb_minimal/android_rerun.sh`), was paused on the user's word at the gateway's 37th of 89 build
  steps, and has not finished.

The scans (`scripts_archive/civetweb_minimal/binary_scan.py`, and on Linux the symbol names that `nm` lists) show that
CivetWeb's MD5 has left the programs:

- The Windows gateway shrank from 9 333 760 to 9 292 288 bytes, by 41 472 bytes (0.44 %). Each of MD5's constants
  $T_1$, $T_2$ and $T_3$ occurs once in it instead of twice, and `.htpasswd` and CivetWeb's message on ranges of
  gzipped files no longer occur. SHA-1's round constants (20 times each) and `Sec-WebSocket-Accept` remain. The
  recorder, which never contained CivetWeb's server, holds no MD5 before or after.
- The copy left is FFTW's. FFTW 3.3.10 has an MD5 of its own (`kernel/md5.c`, GPL-2.0-or-later, by Matteo Frigo and
  MIT), with which its planner hashes problems (`kernel/planner.c`, `kernel/problem.c`). `fftw3.lib` holds $T_1$ once,
  and so do `engine.exe` and `fft_wisdom.exe`, which link FFTW and not CivetWeb. FFTW's licence text in the package
  covers it, so the licences README needs no line on MD5.
- On Linux the gateway, both as built and as packaged, holds FFTW's `fftw_md5*` functions and CivetWeb's `SHA1_*`
  functions, but none of `mg_md5`, `md5_append`, `md5_process` and `mg_modify_passwords_file`, which CivetWeb's object
  file still defines: `--gc-sections` removed them. Its recorder holds no MD5.

Three things remain: the Android build, paused, which resumes where it stopped when its process group is continued
(SIGCONT) or can be started afresh; the three Windows checks that need no engine to be running; and the runnable
Windows package, which was running and so was not refreshed.
"""


def rewrite(path):
    raw = open(path, encoding="utf-8", newline="").read()
    crlf = "\r\n" in raw
    text = raw.replace("\r\n", "\n")
    if text.count(OLD_START) != 1 or text.count(OLD_END) != 1:
        sys.exit(f"refused: {path}: the old 168.6 found {text.count(OLD_START)} / {text.count(OLD_END)} times")
    a = text.index(OLD_START)
    b = text.index(OLD_END) + len(OLD_END)
    if b < a:
        sys.exit(f"refused: {path}: the old 168.6's end lies before its start")
    text = text[:a] + NEW + text[b:]
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text.replace("\n", "\r\n") if crlf else text)
    print("rewrote 168.6 in", path)


rewrite(sys.argv[1])
rewrite(os.path.join(os.path.dirname(os.path.abspath(__file__)), "section168.md"))
