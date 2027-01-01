"""Static checks of the repository's GitHub workflows (.github/workflows/*.yml; framework_plan.md, Section 184.7), which
only GitHub's runners can run. Each check prints ok or FAIL with what it found; the script exits with 1 if any failed.

For every workflow: the file parses as YAML; it starts only by hand (workflow_dispatch alone); its token may only read
the repository's contents unless a job asks for more; every job names its runner and a time limit, and every step a
name; each action is at the major version checked on 1 January 2027 (research_records/github_ci/runner_facts.md and
the actions' latest releases); no shell script holds a ${{ }} expression, so that an input or a secret reaches a
script only through the environment, never pasted into its text; a secret is read only in a step's env; every step of
a Windows job that runs a script names its shell. For the packages' workflow: the release job alone may write the
repository's contents, and it waits for every package job.

Usage:  python lint_workflows.py <repository root>
"""
import re
import sys
from pathlib import Path

import yaml

ACTIONS = {"actions/checkout": "v7", "actions/cache": "v6", "actions/upload-artifact": "v7",
           "actions/download-artifact": "v8", "actions/setup-node": "v7"}
failed = []


def check(name, ok, detail=""):
    print(f"  {'ok  ' if ok else 'FAIL'} {name}" + (f": {detail}" if detail else ""))
    if not ok:
        failed.append(name)


def strings(node):
    """Every string in a parsed YAML tree."""
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for k, v in node.items():
            yield from strings(k)
            yield from strings(v)
    elif isinstance(node, list):
        for v in node:
            yield from strings(v)


def lint(path):
    print(path.name)
    text = path.read_text(encoding="utf-8")
    doc = yaml.safe_load(text)
    check("parses as YAML", isinstance(doc, dict))
    triggers = doc.get("on", doc.get(True))  # YAML 1.1 reads the key on as true
    check("starts by hand only (workflow_dispatch)", isinstance(triggers, dict) and list(triggers) ==
          ["workflow_dispatch"], str(list(triggers) if isinstance(triggers, dict) else triggers))
    check("the token reads the contents only, by default", doc.get("permissions") == {"contents": "read"},
          str(doc.get("permissions")))
    opens = sum(s.count("${{") for s in strings(doc))
    closes = sum(s.count("}}") for s in strings(doc))
    check("every ${{ has its }}", opens == closes, f"{opens} opened, {closes} closed")
    jobs = doc.get("jobs", {})
    for jname, job in jobs.items():
        check(f"job {jname}: a runner and a time limit", "runs-on" in job and "timeout-minutes" in job)
        runner = str(job.get("runs-on", ""))
        windows = "windows" in runner
        for i, step in enumerate(job.get("steps", [])):
            where = f"job {jname}, step {i + 1} ({step.get('name', 'unnamed')})"
            if "name" not in step:
                check(f"{where}: has a name", False)
            uses = step.get("uses")
            if uses:
                action, _, version = uses.partition("@")
                check(f"{where}: {uses} at the checked version", ACTIONS.get(action) == version,
                      f"expected {action}@{ACTIONS.get(action)}")
            run = step.get("run")
            if run is not None:
                check(f"{where}: no ${{{{ }}}} in the script", "${{" not in run)
                if windows:
                    check(f"{where}: its shell named on Windows", step.get("shell") in ("cmd", "pwsh"),
                          str(step.get("shell")))
            for k, v in (step.get("with") or {}).items():
                if "secrets." in str(v):
                    check(f"{where}: no secret in with:{k}", False)
            for k, v in (step.get("env") or {}).items():
                if "secrets." in str(v):
                    check(f"{where}: the secret in env {k}", bool(re.fullmatch(r"\$\{\{ secrets\.[A-Z0-9_]+ \}\}",
                                                                                 str(v))), str(v))
        writes = (job.get("permissions") or {}).get("contents") == "write"
        if path.name == "packages.yml":
            check(f"job {jname}: writes the contents only if it is the release", writes == (jname == "release"))
    if path.name == "packages.yml" and "release" in jobs:
        needs = set(jobs["release"].get("needs", []))
        check("the release waits for every package job", needs == set(jobs) - {"release"}, str(sorted(needs)))


def main():
    root = Path(sys.argv[1])
    files = sorted((root / ".github" / "workflows").glob("*.yml"))
    check("the workflows are there", len(files) > 0, ", ".join(f.name for f in files))
    for f in files:
        lint(f)
    print(f"{len(failed)} failed" if failed else "all checks passed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
