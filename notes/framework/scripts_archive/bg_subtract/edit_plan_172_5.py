"""Plan Section 172.5 (the user's choices and the median's correction, cases C1 to C3) appended to the plan, which must
end with Section 172, and two rows after this folder's last row of the archive index. Both files must equal HEAD's
(LF line ends, no NUL byte) first.

usage: python -I edit_plan_172_5.py REPO_ROOT
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
ANCHOR = "| `bg_subtract/commit_section172.py` |"
ROWS = [
    "| `bg_subtract/section172_5.md` | Section 172.5's text: the user's choices M1, T1 with T3, W1, B2, and the median's "
    "correction as cases C1 to C3. | Historical |",
    "| `bg_subtract/edit_plan_172_5.py` | Appends Section 172.5 and these rows; committed with "
    "`../dsp_comments/commit_paths.py`. Argument: the repository's root. | Historical |",
]


def text_of(root, path):
    raw = (root / path).read_bytes()
    if b"\0" in raw:
        raise SystemExit(f"{path}: a NUL byte (Drive's stale copy); read again later")
    work = raw.decode("utf-8").replace("\r\n", "\n")
    head = subprocess.run(["git", "--no-optional-locks", "-C", str(root), "show", f"HEAD:{path}"],
                          capture_output=True, check=True).stdout.decode("utf-8").replace("\r\n", "\n")
    if work != head:
        raise SystemExit(f"{path} differs from HEAD's: another session's edit; nothing written")
    return head


def main():
    root = Path(sys.argv[1])
    plan, readme = text_of(root, PLAN), text_of(root, README)
    last = plan.rfind("\n## ")
    if not plan[last:].startswith("\n## 172. ") or "\n### 172.5 " in plan:
        raise SystemExit("the plan does not end with Section 172, or already has 172.5")
    plan = plan.rstrip("\n") + "\n\n" + (HERE / "section172_5.md").read_text(encoding="utf-8").rstrip("\n") + "\n"
    lines = readme.split("\n")
    at = [i for i, ln in enumerate(lines) if ln.startswith(ANCHOR)]
    if len(at) != 1:
        raise SystemExit(f"{len(at)} rows start with {ANCHOR}")
    lines[at[0] + 1:at[0] + 1] = ROWS
    (root / PLAN).write_bytes(plan.encode("utf-8"))
    (root / README).write_bytes("\n".join(lines).encode("utf-8"))
    print("Section 172.5 and two rows written")


main()
