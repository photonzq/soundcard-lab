"""Commits the engine's start option --pilot-search-s (framework_plan.md, Section 89.9) with every blob written from an
ordinary read of the file (git's own read of a file on this Drive checkout can give stale bytes): the files as they are
(their only changes against HEAD are this change's), and the scripts archive's index as HEAD's plus this change's rows
(readme_search_option.insert_rows), so that other sessions' edits to it stay out. A temporary index (TEMP_INDEX) is
built from HEAD; the branch moves only if it is still at HEAD. Run from the repository root with the repository's own
identity set."""
import os
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from readme_search_option import insert_rows  # noqa: E402

D = "notes/framework/scripts_archive/fra_align_delay/"
FILES = [
    "engine/src/fra_run.h",
    "engine/src/fra_run.cpp",
    "engine/apps/engine_main.cpp",
    "engine/diagnostics/dsp_checks.cpp",
    "engine/README.md",
    "frontend/checks/options_check.py",
    "frontend/web/fra.html",
    "notes/framework/scripts_archive/frontend_edits/info_tips_texts_fra.py",
    "notes/framework/framework_plan.md",
] + [D + n for n in [
    "edit_pilot_search_option.py", "edit_dsp_check_search_option.py", "edit_options_check_search.py",
    "tips_pilot_search_option.py", "readme_engine_search_option.py", "section89_9.md", "notes_pilot_search_option.py",
    "rewrap_section89_9.py", "commit_search_option.py", "readme_search_option.py"]]
README = "notes/framework/scripts_archive/README.md"
MSG = (b"FRA: the pilot's search beyond the buffering is the engine's start option --pilot-search-s, 0.5 s by default "
       b"(plan Section 89.9)\n")


def git(*args, input=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode()}")
    return r.stdout.decode().strip()


def blob_of(data):
    assert b"\x00" not in data
    b = git("hash-object", "-w", "--stdin", input=data)
    assert subprocess.run(["git", "cat-file", "blob", b], capture_output=True).stdout == data
    return b


old = git("rev-parse", "HEAD")
env = dict(os.environ, GIT_INDEX_FILE=os.environ["TEMP_INDEX"])
git("read-tree", old, env=env)
for path in FILES:
    data = pathlib.Path(path).read_bytes().replace(b"\r\n", b"\n")
    git("update-index", "--add", "--cacheinfo", f"100644,{blob_of(data)},{path}", env=env)
head_readme = subprocess.run(["git", "show", f"{old}:{README}"], capture_output=True).stdout.decode("utf-8")
readme = insert_rows(head_readme.replace("\r\n", "\n")).encode("utf-8")
git("update-index", "--cacheinfo", f"100644,{blob_of(readme)},{README}", env=env)
tree = git("write-tree", env=env)
new = git("commit-tree", tree, "-p", old, input=MSG)
git("update-ref", "refs/heads/main", new, old)
print("commit", new, "on", old)
