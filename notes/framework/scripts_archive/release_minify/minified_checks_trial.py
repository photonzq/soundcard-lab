"""A one-off trial of esbuild's settings for the package's scripts (notes/framework/framework_plan.md, Section 43.6):
the scripts that packaging/minify_web.cmake minified, run against the page checks, which test the scripts as they
are. The checks stay on the repository's scripts and run before a package is minified; this trial only showed that
the settings keep the scripts' behaviour, and is not part of the build.

  1. each of frontend/web's scripts has its minified copy in the folder given, smaller than itself, and the copy parses
     (node --check);
  2. every page check (frontend/checks/*_check.js) runs twice, on the repository as it is and on a copy of it whose
     frontend/web holds the minified scripts in place of its own (the checks load ../web beside themselves; the copy
     holds frontend/checks, frontend/web and engine/src, which lockin_units_check.js reads). A check that reads its
     script's source text (a section between two comment headings, a function found by its name, two scripts' text
     compared) cannot run on minified code and fails there; the others must pass on both.

Each line prints the value and its reference. Needs Node.js.

    python minified_checks_trial.py <folder of the minified scripts>
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time

ROOT = pathlib.Path(__file__).resolve().parents[4]  # the repository, from notes/framework/scripts_archive/...
WEB = ROOT / "frontend" / "web"
CHECKS = ROOT / "frontend" / "checks"
failed = []


def check(name, ok, detail=""):
    print(f"  {'ok  ' if ok else 'FAIL'} {name}" + (f": {detail}" if detail else ""))
    if not ok:
        failed.append(name)


def run_check(script, cwd):
    t = time.monotonic()
    r = subprocess.run(["node", str(script)], cwd=str(cwd), capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=600)
    last = (r.stdout.strip().splitlines() or [""])[-1]
    return r.returncode, last, time.monotonic() - t


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    minified = pathlib.Path(sys.argv[1])
    if shutil.which("node") is None:
        raise SystemExit("minified_checks_trial.py: Node.js (node) was not found on PATH; it runs the page checks")
    scripts = sorted(WEB.glob("*.js"))
    print(f"the scripts: {len(scripts)} in {WEB}, their minified copies in {minified}")
    before = after = 0
    for s in scripts:
        m = minified / s.name
        if not m.exists():
            check(f"{s.name} has a minified copy", False, "missing")
            continue
        a, b = s.stat().st_size, m.stat().st_size
        before += a
        after += b
        parsed = subprocess.run(["node", "--check", str(m)], capture_output=True, text=True)
        ok = b < a and parsed.returncode == 0
        if not ok:
            check(f"{s.name}: minified copy smaller and parsing", ok,
                  f"{b} bytes against {a}; node --check {parsed.returncode}: {parsed.stderr.strip()[:200]}")
    check(f"every script has a smaller minified copy that parses ({len(scripts)} scripts)",
          not failed, f"{before / 1024:.1f} KiB as they are, {after / 1024:.1f} KiB minified "
                      f"({100 * (1 - after / max(before, 1)):.0f} % less)")
    with tempfile.TemporaryDirectory(prefix="scm-minified-") as tmp:
        tree = pathlib.Path(tmp)
        shutil.copytree(CHECKS, tree / "frontend" / "checks", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(WEB, tree / "frontend" / "web")
        for s in scripts:
            if (minified / s.name).exists():
                shutil.copyfile(minified / s.name, tree / "frontend" / "web" / s.name)
        shutil.copytree(ROOT / "engine" / "src", tree / "engine" / "src")
        page_checks = sorted(CHECKS.glob("*_check.js"))
        print(f"the page checks: {len(page_checks)}, each on the scripts as they are and on the minified ones")
        for c in page_checks:
            code0, last0, t0 = run_check(c, ROOT)
            code1, last1, t1 = run_check(tree / "frontend" / "checks" / c.name, tree)
            if code0 != 0:
                print(f"  ---- {c.name}: fails on the scripts as they are too (exit {code0}: {last0[:120]}); "
                      f"minified: exit {code1}")
                continue
            check(f"{c.name} passes on the minified scripts as on the scripts as they are", code1 == 0,
                  f"exit {code1}, reference 0; {t0:.1f} s and {t1:.1f} s" + ("" if code1 == 0 else f"; {last1[:200]}"))
    print(f"{len(failed)} checks failed: {'; '.join(failed)}" if failed else "all checks passed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
