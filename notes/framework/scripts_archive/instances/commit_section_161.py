"""Commits plan Section 161 (two copies started close together share instance 1: the causes and the ways out, design):
the plan (HEAD's text with plan_section_161.py), the archive's index (HEAD's text with readme_section_161.py),
Figures 473 to 478 and the scripts, in one commit through a private index, as scope_interp/commit_case_e_155.py does:
a built text must equal the working file or have every changed block in it; the other blobs come from the working
files (hash-object --path), checked against an ordinary read, text blobs for NUL bytes. Before main moves,
figure_alt_text/plan_numbers_check.py runs on the new commit and must report no number missing, twice or out of order
and no alt text unlike its caption. Main moves only from the HEAD read before; the shared index then takes the new
blobs for these paths alone, retried while another git process holds its lock.

    python commit_section_161.py <repository root> <private index path>
"""
import difflib
import os
import re
import subprocess
import sys
import time

ROOT, PRIVATE = sys.argv[1], sys.argv[2]
A = "notes/framework/scripts_archive/instances/"
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
BUILT = {PLAN: "plan_section_161.py", README: "readme_section_161.py"}
FIGS = ["notes/framework/figures/framework_instance_race_" + n + ".png"
        for n in ("today", "a_lock", "b_turns", "c_check", "d1_signal", "d2_check")]
PATHS = [PLAN, README] + FIGS + [A + n for n in ("fig_instance_race.py", "section_161.md", "plan_section_161.py",
                                                 "commit_section_161.py", "readme_section_161.py")]
MSG = ("Plan Section 161: two copies started close together share instance 1, since the launcher picks its instance "
       "before its engine is named and an engine writes over a live entry; an engine stopped before plat_init prints "
       "no 'stopped'. The causes read in the code after the Linux package check failed its cases 7 and 8 once at "
       "22949651, and five ways out with a flow each (Figures 473 to 478, Table 382, references LX9-LX10 and W23-W25) "
       "for the user to choose; nothing built")


def git(*args, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=ROOT, env=env, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def built(path, old):
    head = git("show", f"{old}:{path}")
    copy = os.path.join(os.path.dirname(os.path.abspath(PRIVATE)), "base_" + os.path.basename(path))
    open(copy, "wb").write(head)
    subprocess.run([sys.executable, os.path.join(ROOT, A, BUILT[path]), copy], check=True)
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
            sys.exit(f"{path}: the script deleted lines {i1 + 1} to {i2} without a replacement")
        block = "\n".join(mine[j1:j2])
        if block.strip() and block not in work:
            sys.exit(f"{path}: a changed block (line {j1 + 1}) is not in the working file as it stands")
    print(f"{path}: every block of this work's edit stands in the working file")
    return copy


def numbers_ok(commit):
    check = os.path.join(ROOT, "notes/framework/scripts_archive/figure_alt_text/plan_numbers_check.py")
    out = subprocess.run([sys.executable, check, ROOT, commit, "160"], capture_output=True, text=True).stdout
    print(out.strip().split("\n", 1)[-1] if out else "(no output)")
    bad = [ln for ln in out.split("\n") if re.match(r"(Eq\.|Table|Figure):", ln)
           and not re.search(r"defined more than once none; missing among \d+ to \d+: none; out of reading order "
                             r"among them: none", ln)]
    alt = [ln for ln in out.split("\n") if "alt text unlike the caption below" in ln and not ln.rstrip().endswith("none")]
    return not bad and not alt and "Figure: highest 478" in out and "Table: highest 382" in out


def main():
    env = dict(os.environ, GIT_INDEX_FILE=PRIVATE)
    old = git("rev-parse", "HEAD").decode().strip()
    git("read-tree", old, env=env)
    blobs = {}
    for p in PATHS:
        src = built(p, old) if p in BUILT else os.path.join(ROOT, p)
        raw = open(src, "rb").read()
        blob = git("hash-object", "-w", "--path", p, src, env=env).decode().strip()
        stored = git("cat-file", "-p", blob, env=env)
        if stored not in (raw, raw.replace(b"\r\n", b"\n")):
            sys.exit(f"{p}: the blob differs from the file as read")
        if not p.endswith(".png") and b"\0" in stored:
            sys.exit(f"{p}: NUL bytes in the blob")
        blobs[p] = blob
        git("update-index", "--add", "--cacheinfo", f"100644,{blob},{p}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    new = git("commit-tree", tree, "-p", old, "-m", MSG, env=env).decode().strip()
    if not numbers_ok(new):
        sys.exit(f"plan_numbers_check found a problem in {new[:8]}: main left at {old[:8]}")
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
    print(f"main {old[:8]} -> {new[:8]}: {len(PATHS)} paths")


if __name__ == "__main__":
    main()
