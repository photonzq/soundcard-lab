"""The reading-order test of plan_numbers_check.py on made-up defects in a copy of the plan at a commit. The copy is
stored as a tree in a throwaway repository in the system's temporary folder, which plan_numbers_check.py reads as it
reads a commit, and the repository is removed afterwards; the plan's own repository is only read.

Two cases are run through plan_numbers_check.py itself:
- the plan as it is, where every kind should report no number out of reading order;
- the plan with three defects: a caption for the next free figure number added just above the image of the highest
  figure, a caption for the next free table number added before the lowest table of the last fifteen, and the tags of
  the two highest equations swapped. The numbers expected out of order are then the new figure, the new table and the
  higher of the two equations; the new numbers also move each kind's last fifteen up by one.

Run:  python plan_numbers_check_cases.py <repository root> <commit>
"""
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = "notes/framework/framework_plan.md"
CAPTION = re.compile(r"^\s*[*_]{1,2}(Table|Figure) (\d+)\.")
TAG = re.compile(r"\\tag\{(\d+)\}")
REPORT = re.compile(r"^(Eq\.|Table|Figure): .*out of reading order among them: (.*)$")


def git(*args, cwd=None, env=None, data=None):
    r = subprocess.run(["git", *args], cwd=cwd, env=env, input=data, capture_output=True)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout.decode().strip()


def tree_of(scratch, text):
    """A tree in the throwaway repository holding this text as the plan."""
    blob = git("hash-object", "-w", "--stdin", cwd=scratch, data=text.encode("utf-8"))
    index = os.path.join(scratch, "case-index")
    if os.path.exists(index):
        os.remove(index)
    env = dict(os.environ, GIT_INDEX_FILE=index)
    git("update-index", "--add", "--cacheinfo", f"100644,{blob},{PLAN}", cwd=scratch, env=env)
    return git("write-tree", cwd=scratch, env=env)


def reported(scratch, tree):
    """Each kind's 'out of reading order' as plan_numbers_check.py prints it, and the lines that detail it."""
    run = subprocess.run([sys.executable, str(HERE / "plan_numbers_check.py"), scratch, tree, "100000"],
                         capture_output=True, encoding="utf-8")
    result, detail = {}, []
    for line in run.stdout.splitlines():
        m = REPORT.match(line)
        if m:
            result[m.group(1)] = m.group(2)
        elif " stands " in line:
            detail.append(line)
    return result, detail, run.stderr.strip()


def with_defects(text):
    """The plan with the three defects, and the numbers each kind should then report."""
    lines = text.split("\n")
    figures = {int(m.group(2)): i for i, line in enumerate(lines)
               for m in [CAPTION.match(line)] if m and m.group(1) == "Figure"}
    tables = {int(m.group(2)): i for i, line in enumerate(lines)
              for m in [CAPTION.match(line)] if m and m.group(1) == "Table"}
    tags = sorted({int(n) for n in TAG.findall(text)})
    top_f, top_t, top_e = max(figures), max(tables), tags[-1]

    eq_hi, eq_lo = f"\\tag{{{top_e}}}", f"\\tag{{{top_e - 1}}}"
    swapped = [line.replace(eq_hi, "\0").replace(eq_lo, eq_hi).replace("\0", eq_lo) for line in lines]

    at = tables[top_t - 14]
    swapped[at:at] = [f"*Table {top_t + 1}. A made-up caption for the order check.*", ""]

    at = next(i for i, line in enumerate(swapped) if CAPTION.match(line)
              and CAPTION.match(line).group(1) == "Figure" and int(CAPTION.match(line).group(2)) == top_f)
    if at > 0 and swapped[at - 1].startswith("!["):
        at -= 1
    swapped[at:at] = [f"*Figure {top_f + 1}. A made-up caption for the order check.*", ""]

    return "\n".join(swapped), {"Eq.": f"[{top_e}]", "Table": f"[{top_t + 1}]", "Figure": f"[{top_f + 1}]"}


def remove(scratch):
    def writable(func, path, _):
        os.chmod(path, stat.S_IWRITE)
        func(path)
    shutil.rmtree(scratch, onerror=writable)


def main():
    repo, commit = sys.argv[1], sys.argv[2]
    text = subprocess.run(["git", "-C", repo, "show", f"{commit}:{PLAN}"], capture_output=True,
                          check=True).stdout.decode("utf-8")
    broken, expected = with_defects(text)
    scratch = tempfile.mkdtemp(prefix="plan-order-cases-")
    try:
        git("init", "-q", scratch)
        cases = [("the plan as it is", text, {"Eq.": "none", "Table": "none", "Figure": "none"}),
                 ("three made-up defects", broken, expected)]
        for name, content, want in cases:
            got, detail, err = reported(scratch, tree_of(scratch, content))
            print(f"Case: {name}")
            for kind in ("Eq.", "Table", "Figure"):
                value = got.get(kind, "(no line)")
                print(f"  {kind:7} reported {value:8} expected {want[kind]:8} "
                      f"{'agrees' if value == want[kind] else 'DIFFERS'}")
            for line in detail:
                print(f"   {line}")
            if err:
                print(f"  stderr: {err}")
    finally:
        remove(scratch)


if __name__ == "__main__":
    main()
