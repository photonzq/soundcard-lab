"""framework_plan.md, Section 37.5: after the user raised the E2x2's gains, the three checks the loop's level had failed
after the third run pass when run again (loopback_page_check.py, retune_live_check.py, lockin_end_to_end_check.py);
the sentence that said two remain is replaced. With --commit, commits the plan as HEAD's with only this edit, the
archive README as HEAD's with only this script's row, and this script, through a temporary index on top of main (each
blob from bytes Python read; update-ref with the old HEAD as guard). Run from the repository's root:

    python <this file>            (writes the working plan and README)
    python <this file> --commit   (then commits)"""
import os
import re
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

REPO = Path.cwd()
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
ME = "notes/framework/scripts_archive/linux_port/gain_rerun_07cef767.py"


def rewrap(par, width=120):
    t = " ".join(par.split())
    t = re.sub(r"\$[^$]+\$", lambda m: m.group(0).replace(" ", "\x00"), t)
    t = re.sub(r"`[^`]+`", lambda m: m.group(0).replace(" ", "\x01"), t)
    lines = textwrap.wrap(t, width, break_long_words=False, break_on_hyphens=False)
    return "\n".join(l.replace("\x00", " ").replace("\x01", " ") for l in lines)


OLD = """The suite was not run again as a whole after these. Of the run's failures, `retune_live_check.py` and
`lockin_end_to_end_check.py` remain, which need more of the tone at the inputs in shared mode than the loop now returns
($2.0 \\times 10^{-5}$ FS rms).
"""
NEW = rewrap("""The suite was not run again as a whole after these. `retune_live_check.py` and `lockin_end_to_end_check.py` needed
more of the tone at the inputs in shared mode than the loop then returned ($2.0 \\times 10^{-5}$ FS rms). After the user
raised the interface's gains, the three checks the loop's level had failed pass when run again on the loop, the engine
and the gateway rebuilt at aa4f9e98 without a compiler warning: `loopback_page_check.py` reads a loop gain of
$-22.32$ dB on input 1 and $-18.17$ dB on input 2 at 1 kHz, and $-22.32$ dB in its FRA, 0.0007 dB from the tone's;
through PipeWire the tone reaches the inputs at $1.10 \\times 10^{-4}$ FS rms ($-79.2$ dBFS), just above the
$10^{-4}$ FS rms `retune_live_check.py` asks; and in `lockin_end_to_end_check.py` PLL 1 locks, its phase error 0.029 rad
rms. No failure of the third run remains, though the suite has not been run again as a whole.""") + "\n"
ROW_AFTER = "| `linux_port/commit_check_fixes_07cef767.py` |"
ROW = ("| `linux_port/gain_rerun_07cef767.py` | `../framework_plan.md`, Section 37.5: the loopback, retune and lock-in "
       "checks run again after the user raised the E2x2's gains, all passing, with the loop's gains and the level "
       "through PipeWire; with `--commit` it commits the plan and the README as HEAD's with only its edits. Run from "
       "the repository's root. | Historical |")


def plan_text(text):
    if text.count(OLD) != 1:
        sys.exit(f"plan: the sentence found {text.count(OLD)} times")
    return text.replace(OLD, NEW)


def readme_text(text):
    lines = text.split("\n")
    at = [k for k, ln in enumerate(lines) if ln.startswith(ROW_AFTER)]
    if len(at) != 1 or ROW in lines:
        sys.exit("README: the anchor row not found once, or the row is in already")
    lines.insert(at[0] + 1, ROW)
    return "\n".join(lines)


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], cwd=REPO, env=env, input=inp, capture_output=True)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def write():
    for path, fn in ((PLAN, plan_text), (README, readme_text)):
        p = REPO / path
        p.write_text(fn(p.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
        print("written", path)


def commit():
    if git("symbolic-ref", "HEAD").decode().strip() != "refs/heads/main":
        sys.exit("not on main")
    head = git("rev-parse", "HEAD").decode().strip()
    blobs = {}
    for path, fn in ((PLAN, plan_text), (README, readme_text)):
        mine = fn(git("show", f"{head}:{path}").decode("utf-8"))
        work = (REPO / path).read_bytes().decode("utf-8").replace("\r\n", "\n")
        if (NEW if path == PLAN else ROW) not in work:
            sys.exit(f"{path}: the working file lacks the edit")
        blobs[path] = mine.encode("utf-8")
    blobs[ME] = (REPO / ME).read_bytes()
    msg = ("Plan Section 37.5: the loopback, retune and lock-in checks pass on the Linux computer's loop after the user "
           "raised the E2x2's gains\n\nLoop gain at 1 kHz -22.32 dB on input 1 and -18.17 dB on input 2 (exclusive, "
           "192 kHz), the FRA within 0.0007 dB of the tone; through PipeWire the tone at 1.10e-4 FS rms, just above "
           "retune_live_check.py's 1e-4; PLL 1 locks in lockin_end_to_end_check.py. Engine and gateway rebuilt at "
           "aa4f9e98 without a warning. No failure of the third run remains; the suite not run again as a whole.\n")
    fd, idx = tempfile.mkstemp(prefix="scm-index-")
    os.close(fd)
    os.remove(idx)
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    git("read-tree", head, env=env)
    for f, data in blobs.items():
        if b"\0" in data:
            sys.exit(f"{f}: NUL bytes, a stale read")
        sha = git("hash-object", "-w", "--stdin", f"--path={f}", inp=data).decode().strip()
        git("update-index", "--add", "--cacheinfo", f"100644,{sha},{f}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    c = git("commit-tree", tree, "-p", head, "-F", "-", inp=msg.encode()).decode().strip()
    git("update-ref", "-m", "commit: gain rerun", "refs/heads/main", c, head)
    os.remove(idx)
    print(head[:8], "->", c[:8])
    print(git("diff", "--stat", head, c).decode())


if __name__ == "__main__":
    commit() if "--commit" in sys.argv[1:] else write()
