"""Plan Section 171 (the pages in Safari) appended to framework_plan.md: the plan as HEAD holds it, then a blank line
and section171.md. Refuses when the working plan differs from HEAD's (another session's edit in progress) or when HEAD's
plan already has a Section 171.

usage: python -I edit_plan_171.py REPO_ROOT
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = "notes/framework/framework_plan.md"


def main():
    root = Path(sys.argv[1])
    head = subprocess.run(["git", "--no-optional-locks", "-C", str(root), "show", f"HEAD:{PLAN}"],
                          capture_output=True, check=True).stdout.decode("utf-8")
    work = (root / PLAN).read_bytes().decode("utf-8").replace("\r\n", "\n")
    if "\x00" in work:
        raise SystemExit("the working plan holds NUL bytes: Drive's stale copy, read again later")
    if work != head:
        raise SystemExit("the working plan differs from HEAD's: another session is editing it")
    if "\n## 171." in head:
        raise SystemExit("HEAD's plan already has a Section 171")
    text = (HERE / "section171.md").read_text(encoding="utf-8")
    out = head.rstrip("\n") + "\n\n" + text.rstrip("\n") + "\n"
    (root / PLAN).write_bytes(out.encode("utf-8"))
    print("appended", text.count("\n"), "lines; plan now", out.count("\n"), "lines")


main()
