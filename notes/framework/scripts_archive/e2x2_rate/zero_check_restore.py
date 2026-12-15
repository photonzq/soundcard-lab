"""Brings the check for runs of exact zeros on the inputs back (framework_plan.md, Section 77): writes the code part of
the reverse of commit be98866f, which took the check out, as a patch whose added lines point at plan Section 77 instead
of Section 71, since today's Section 71 holds the FIR filters. The added lines name no other section. The patch is then
applied with `git apply` to the working files and with `git apply --cached` to the index, so that a commit holds
exactly these changes.

    python zero_check_restore.py REPO_ROOT OUT.patch

Only lines that the patch adds are changed; context lines stay as they are, so that the patch still applies. The script
prints every line it changed."""
import re
import subprocess
import sys
from pathlib import Path

root, out = Path(sys.argv[1]), Path(sys.argv[2])
REVERT = "be98866f"  # "Take out the check for runs of exact zeros on the inputs", 13 December
PATHS = ["engine", "gateway", "frontend"]


def main():
    diff = subprocess.run(["git", "--no-optional-locks", "diff", REVERT, f"{REVERT}~1", "--", *PATHS], cwd=root,
                          capture_output=True, text=True, encoding="utf-8", check=True).stdout
    lines, made = [], 0
    for ln in diff.splitlines(keepends=True):
        if ln.startswith("+") and not ln.startswith("+++"):
            new = re.sub(r"\bSection 71\b", "Section 77", ln)
            if new != ln:
                made += 1
                print(f"+ {new.strip()[:150]}")
            ln = new
        lines.append(ln)
    out.write_text("".join(lines), encoding="utf-8", newline="")
    print(f"{made} added lines repointed from plan Section 71 to Section 77; patch written to {out}")


if __name__ == "__main__":
    main()
