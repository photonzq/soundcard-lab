"""Commits plan Section 119 (a tone or a source on with no output) through a temporary index (TEMP_INDEX), each changed
file rebuilt from HEAD's version by this folder's edit scripts in a scratch copy, so that what other sessions have
changed in the same working files stays out; each rebuilt file is compared with the working file and the difference
printed. The new scripts and Figure 371's PNG are taken from the working tree. Modes kept; the branch moved only if it
is still at HEAD. Run from the repository root with the repository's own identity set.

Usage: python commit_no_output.py [--dry-run]"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

D = "notes/framework/scripts_archive/no_output_rows/"
EDITED = ["engine/apps/engine_main.cpp", "gateway/src/generator.h", "gateway/src/generator.cpp", "gateway/src/delta.cpp",
          "gateway/src/sweeper.cpp", "gateway/src/preset.cpp", "gateway/checks/gen_check.cpp",
          "gateway/checks/preset_check.cpp", "frontend/web/generator.js", "frontend/web/app.js",
          "frontend/web/calibration.js", "frontend/checks/generator_page_check.js",
          "frontend/checks/calibration_page_check.js", "frontend/checks/end_to_end_check.py",
          "frontend/checks/lockin_end_to_end_check.py", "frontend/checks/feedback_end_to_end_check.py",
          "frontend/checks/histogram_live_check.py", "frontend/checks/meters_live_check.py",
          "frontend/checks/retune_live_check.py", "frontend/checks/tone_bin_lock_check.py",
          "frontend/checks/generator_render_check.py", "frontend/checks/lockin_page_render_check.py",
          "frontend/checks/engine_results_check.py", "frontend/checks/passthrough_live_check.py",
          "frontend/scm_client/layout.py", "notes/framework/interfaces.md", "notes/framework/preset_file_format.md",
          "notes/framework/framework_plan.md", "notes/framework/scripts_archive/README.md"]
SCRIPTS = ["edit_no_output_engine.py", "edit_no_output_gateway.py", "edit_no_output_pages.py", "edit_no_output_checks.py",
           "edit_no_output_gwchecks.py", "notes_no_output_contract.py", "notes_no_output_question.py",
           "notes_no_output_choice.py", "notes_no_output_built.py"]
NEW = [D + s for s in SCRIPTS] + [D + "no_output_shot.py", D + "commit_no_output.py",
                                  "notes/framework/figures/framework_no_output_row.png"]
MSG = (b"Generator rows on no output: a tone's or a source's output mask of 0 now means no output (it meant every "
       b"output), so that a row can stay on as another row's modulating signal; every output is the full mask "
       b"(0xFFFFFFFF, EVERY_OUTPUT in scm_client). Engine codes 20 and 40, the gateway's masks (gen_every_output), the "
       b"offset burst and a sweep's saved tone, presets ([] and \"all\" for a row); the Generator page lets a tone or a "
       b"source untick its last output and stay on, names it \"(no output)\" and draws its wire to its modulation box; "
       b"the main and Calibration pages read mask 0 as none. Checks: gen_check part 9, preset_check, the page checks, "
       b"the Python senders of every output. Plan Section 119 (Table 301, Figure 371); interfaces.md 5, 8.1, 8 and "
       b"42.1; preset_file_format.md\n")


def git(*args, input=None, env=None, text=True):
    res = subprocess.run(["git", "--no-optional-locks", *args], input=input, capture_output=True, env=env)
    if res.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {res.stderr.decode()}")
    return res.stdout.decode().strip() if text else res.stdout


old = git("rev-parse", "HEAD")
scratch = pathlib.Path(tempfile.mkdtemp(prefix="no-output-"))
try:
    for path in EDITED:
        dst = scratch / path
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(git("show", f"{old}:{path}", text=False))
    for s in SCRIPTS:
        r = subprocess.run([sys.executable, D + s, str(scratch)], capture_output=True, text=True)
        if r.returncode != 0:
            raise SystemExit(f"{s} on HEAD's files failed: {r.stdout}{r.stderr}")
    blobs = {}
    for path in EDITED:
        data = (scratch / path).read_bytes().replace(b"\r\n", b"\n")
        work = pathlib.Path(path).read_bytes().replace(b"\r\n", b"\n")
        if data == work:
            print(f"same as the working file: {path}")
        else:
            a, b = data.split(b"\n"), work.split(b"\n")
            print(f"DIFFERS from the working file (others' edits stay out): {path}, {len(a)} against {len(b)} lines")
        blobs[path] = data
    for path in NEW:
        data = pathlib.Path(path).read_bytes()
        blobs[path] = data if path.endswith(".png") else data.replace(b"\r\n", b"\n")
finally:
    shutil.rmtree(scratch, ignore_errors=True)
if "--dry-run" in sys.argv:
    raise SystemExit("dry run: nothing committed")

env = dict(os.environ, GIT_INDEX_FILE=os.environ["TEMP_INDEX"])
git("read-tree", old, env=env)
for path, data in blobs.items():
    if not path.endswith(".png"):
        assert b"\x00" not in data and b"\r" not in data, path
    b = git("hash-object", "-w", "--stdin", input=data)
    assert subprocess.run(["git", "cat-file", "blob", b], capture_output=True).stdout == data
    listed = git("ls-tree", old, "--", path)
    mode = listed.split()[0] if listed else "100644"
    git("update-index", "--add", "--cacheinfo", f"{mode},{b},{path}", env=env)
tree = git("write-tree", env=env)
new = git("commit-tree", tree, "-p", old, input=MSG)
git("update-ref", "refs/heads/main", new, old)
print("commit", new, "on", old)
