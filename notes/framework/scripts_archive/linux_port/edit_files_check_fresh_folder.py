"""frontend/checks/files_live_check.py: on a machine where the data folder did not exist before the run (the first run
on the Linux machine), the gateway makes the folder and its snapshots folder, Delete rightly leaves them, and the check
counted them as left by the run. They are still removed when empty, but only the run's recording and snapshot files
count (framework plan, Section 37.5). Argument: the repository root."""
import pathlib
import sys

p = pathlib.Path(sys.argv[1]) / "frontend" / "checks" / "files_live_check.py"
s = p.read_text(encoding="utf-8")
old = ("            removed = cleanup(run_state, before, existed)\n"
       "            check(\"cleanup: files and folders of this run left after Delete, removed by the check (count)\",\n"
       "                  len(removed), 0, 0)\n")
new = ("            removed = cleanup(run_state, before, existed)\n"
       "            # The data folder and its snapshots folder, made by the gateway when they did not exist, stay after\n"
       "            # Delete by design; they are removed when empty but are not files the run left.\n"
       "            left = [r for r in removed if r not in (\".\", \"snapshots\")]\n"
       "            check(\"cleanup: files and folders of this run left after Delete, removed by the check (count)\",\n"
       "                  len(left), 0, 0)\n")
assert s.count(old) == 1
p.write_text(s.replace(old, new), encoding="utf-8", newline="\n")
print("ok")
