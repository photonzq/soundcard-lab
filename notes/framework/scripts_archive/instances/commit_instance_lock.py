"""Commits plan Section 161's cases A and D1 as built, then the notes, in two commits through a private index, as
instances/commit_section_161.py does. Each shared file's blob is built from HEAD's text by this work's own script
(edit_instance_lock.py --file for the code, plan_section_161_5.py for the plan, readme_instance_lock.py for the
index); a built text must equal the working file or have every changed block in it. Every other path's blob comes from
the working file through git's own conversion (hash-object --path), checked against an ordinary read and for NUL
bytes. The notes' commit moves main only after figure_alt_text/plan_numbers_check.py has passed on it. Main moves only
from the HEAD read before each commit; the shared index then takes the new blobs for these paths alone, retried while
another git process holds its lock.

    python commit_instance_lock.py code <repository root> <private index path>
    python commit_instance_lock.py notes <repository root> <private index path>
"""
import difflib
import os
import re
import subprocess
import sys
import time

MODE, ROOT, PRIVATE = sys.argv[1], sys.argv[2], sys.argv[3]
A = "notes/framework/scripts_archive/instances/"

CODE_FILES = {
    "engine/src/platform.h": "platform_h", "engine/src/platform_posix.cpp": "platform_posix",
    "engine/src/platform_win.cpp": "platform_win", "engine/src/engine_dir.h": "engine_dir_h",
    "engine/src/engine_dir.cpp": "engine_dir_cpp", "engine/apps/engine_main.cpp": "engine_main",
    "launcher/launcher.cpp": "launcher", "engine/diagnostics/platform_checks.cpp": "platform_checks",
    "packaging/package_check_linux.py": "check_linux", "packaging/package_check_windows.py": "check_windows",
    "notes/framework/interfaces.md": "interfaces",
}
CODE_SCRIPTS = [A + n for n in ("edit_instance_lock.py", "linux_lock_run.sh", "build_target_private.cmd")]
CODE_MSG = ("Several copies: each engine holds its instance's lock from its first step and refuses an instance in use "
            "with exit code 3, and catches Ctrl+C before the FFT wisdom; the launcher passes over an instance whose lock "
            "is held, waits for its engine's lock before it starts the gateway and picks again on exit code 3 (plan "
            "Section 161, cases A and D1, the user's choice). platform_checks: the lock; the package checks: a second "
            "engine on an instance in use (Linux case 13, Windows case 11); interfaces.md Section 3")

PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
NOTES_BUILT = {PLAN: ["plan_section_161_5.py", "COPY"], README: ["readme_instance_lock.py", "COPY"]}
NOTES_FILES = [A + n for n in ("section_161_5.md", "plan_section_161_5.py", "commit_instance_lock.py",
                               "readme_instance_lock.py")]
NOTES_MSG = ("Plan Sections 161.4 and 161.5: the user's choices A and D1, as built; on Windows no compiler warning, "
             "platform_checks and all 129 package checks pass, on the Linux test computer build.sh --run-checks and all "
             "150 package checks pass. No numbered item added")


def git(*args, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=ROOT, env=env, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def built(path, old, script_args):
    head = git("show", f"{old}:{path}")
    copy = os.path.join(os.path.dirname(os.path.abspath(PRIVATE)), "base_" + os.path.basename(path))
    open(copy, "wb").write(head)
    script, *rest = script_args
    subprocess.run([sys.executable, os.path.join(ROOT, A, script), *[copy if a == "COPY" else a for a in rest]],
                   check=True, capture_output=True)
    mine = open(copy, encoding="utf-8").read().replace("\r\n", "\n").split("\n")
    base = head.decode("utf-8").replace("\r\n", "\n").split("\n")
    work = open(os.path.join(ROOT, path), encoding="utf-8", newline="").read().replace("\r\n", "\n")
    if "\n".join(mine) == work:
        print(f"{path}: {old[:8]}'s text with this work's edit equals the working file")
        return copy
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, base, mine, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        if op == "delete":
            gone = "\n".join(base[i1:i2])
            if gone.strip() and gone in work:
                sys.exit(f"{path}: lines {i1 + 1} to {i2}, deleted, still stand in the working file")
            continue
        block = "\n".join(mine[j1:j2])
        if block.strip() and block not in work:
            sys.exit(f"{path}: a changed block (line {j1 + 1}) is not in the working file as it stands")
    print(f"{path}: every block of this work's edit stands in the working file")
    return copy


def numbers_ok(commit):
    check = os.path.join(ROOT, "notes/framework/scripts_archive/figure_alt_text/plan_numbers_check.py")
    out = subprocess.run([sys.executable, check, ROOT, commit, "161"], capture_output=True, text=True).stdout
    print("\n".join(ln for ln in out.split("\n") if re.match(r"(Eq\.|Table|Figure|Images)", ln)))
    bad = [ln for ln in out.split("\n") if re.match(r"(Eq\.|Table|Figure):", ln)
           and not re.search(r"defined more than once none; missing among \d+ to \d+: none; out of reading order "
                             r"among them: none", ln)]
    alt = [ln for ln in out.split("\n") if "alt text unlike the caption below" in ln and not ln.rstrip().endswith("none")]
    return not bad and not alt


def commit(sources, msg, env, gate=None):
    old = git("rev-parse", "HEAD").decode().strip()
    git("read-tree", old, env=env)
    blobs = {}
    for p, src in sources.items():
        path = src(old) if callable(src) else src
        raw = open(path, "rb").read()
        blob = git("hash-object", "-w", "--path", p, path, env=env).decode().strip()
        stored = git("cat-file", "-p", blob, env=env)
        if stored not in (raw, raw.replace(b"\r\n", b"\n")):
            sys.exit(f"{p}: the blob differs from the file as read")
        if b"\0" in stored:
            sys.exit(f"{p}: NUL bytes in the blob")
        blobs[p] = blob
        git("update-index", "--add", "--cacheinfo", f"100644,{blob},{p}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    new = git("commit-tree", tree, "-p", old, "-m", msg, env=env).decode().strip()
    if gate is not None and not gate(new):
        sys.exit(f"the check found a problem in {new[:8]}: main left at {old[:8]}")
    git("update-ref", "refs/heads/main", new, old)
    for p, b in blobs.items():
        for attempt in range(10):
            r = subprocess.run(["git", "--no-optional-locks", "update-index", "--add", "--cacheinfo", f"100644,{b},{p}"],
                               cwd=ROOT, capture_output=True)
            if r.returncode == 0:
                break
            time.sleep(3)
        else:
            sys.exit(f"main moved to {new[:8]}, but the shared index could not take {p} ({b}): "
                     f"{r.stderr.decode(errors='replace').strip()}")
    print(f"main {old[:8]} -> {new[:8]}: {len(sources)} paths")


def main():
    env = dict(os.environ, GIT_INDEX_FILE=PRIVATE)
    if MODE == "code":
        sources = {p: (lambda old, p=p, k=k: built(p, old, ["edit_instance_lock.py", "--file", "COPY", k]))
                   for p, k in CODE_FILES.items()}
        sources.update({p: os.path.join(ROOT, p) for p in CODE_SCRIPTS})
        commit(sources, CODE_MSG, env)
    elif MODE == "notes":
        sources = {p: (lambda old, p=p, s=s: built(p, old, s)) for p, s in NOTES_BUILT.items()}
        sources.update({p: os.path.join(ROOT, p) for p in NOTES_FILES})
        commit(sources, NOTES_MSG, env, gate=numbers_ok)
    else:
        sys.exit("mode: code or notes")


if __name__ == "__main__":
    main()
