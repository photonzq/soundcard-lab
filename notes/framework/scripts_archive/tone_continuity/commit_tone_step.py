"""Commits plan Section 154's case B2 as built on main in two commits, code and notes, through a private index, so
that the shared index and the other sessions' changes in the working tree stay as they are. Every changed file is
built from HEAD's text by this work's own edit scripts, run on a copy of HEAD's files beside the private index, and
each block the scripts changed must stand word for word in the working file as well. The new scripts come from their
files, through git's own conversion (hash-object --path), checked against an ordinary read (line ends converted) and
for NUL bytes. Main moves only from the HEAD read at the start; the shared index then takes the new blobs for these
paths alone. The identity is the repository's own (git config).

Usage: python commit_tone_step.py <repository root> <private index path>
"""
import difflib
import os
import shutil
import subprocess
import sys

ROOT, PRIVATE = sys.argv[1], sys.argv[2]
A = "notes/framework/scripts_archive/tone_continuity/"

# edit script -> the files it changes (scripts taking the repository root)
CODE_EDITS = {
    "edit_engine_tone_step.py": ["engine/src/gen_commands.h", "engine/src/generator.h", "engine/src/generator.cpp",
                                 "engine/src/gen_commands.cpp", "engine/apps/engine_main.cpp"],
    "edit_gateway_tone_step.py": ["gateway/src/generator.cpp"],
    "edit_pages_tone_step.py": ["frontend/web/generator.js", "frontend/web/app.js"],
    "edit_checks_tone_step.py": ["engine/diagnostics/command_checks.cpp", "gateway/checks/gen_check.cpp",
                                 "frontend/checks/page_logic_check.js", "frontend/checks/generator_page_check.js"],
}
NOTE_EDITS = {"edit_docs_tone_step.py": ["notes/framework/interfaces.md"]}
# scripts taking one file's path
FILE_EDITS = {"plan_154_5.py": "notes/framework/framework_plan.md",
              "readme_tone_step.py": "notes/framework/scripts_archive/README.md"}
NEW_FILES = [A + n for n in (
    "tonecont_build.cmd", "edit_engine_tone_step.py", "edit_gateway_tone_step.py", "edit_pages_tone_step.py",
    "edit_checks_tone_step.py", "edit_docs_tone_step.py", "section_154_5.md", "plan_154_5.py", "commit_tone_step.py",
    "readme_tone_step.py")]

MSG_CODE = ("Tone knob steps keep the phase running (plan Section 154, case B2, as the user chose): TONE_SET takes "
            "iargs[1] bit 0 as a knob's step, which tone_set retunes with gen_retune_now at the block's first frame "
            "instead of cross-fading into the tone's phase from frame 0, taking no phase from it and keeping the phase "
            "last set for later comparisons; code 77 kind 4 gives a tone's phase counted from frame 0 (Eq. 542); the "
            "gateway sends the mark for a tone message with \"continuous\": true while the tone plays and reads the new "
            "phase back into phase_deg; both tone frequency knobs send their steps marked, the Generator page's "
            "without the phase. command_checks 401 (16 new), gen_check 1852 (13 new), all page checks")
MSG_NOTES = ("Plan Section 154.5: case B2 as built, with the checks; interfaces.md Sections 6, 8.6 and 8.8 and the "
             "rows of codes 20 and 77 (the three statements that called every frequency change phase-continuous "
             "corrected); archive rows for the build and edit scripts")


def git(*args, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=ROOT, env=env, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def build_from_head(old, base):
    """HEAD's text of every changed file in a copy under base, with this work's edit scripts run on it."""
    changed = [p for ps in list(CODE_EDITS.values()) + list(NOTE_EDITS.values()) for p in ps] + list(FILE_EDITS.values())
    for p in changed:
        dst = os.path.join(base, p)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        open(dst, "wb").write(git("show", f"{old}:{p}"))
    for script in list(CODE_EDITS) + list(NOTE_EDITS):
        subprocess.run([sys.executable, os.path.join(ROOT, A, script), base], check=True, capture_output=True)
    for script, p in FILE_EDITS.items():
        subprocess.run([sys.executable, os.path.join(ROOT, A, script), os.path.join(base, p)], check=True,
                       capture_output=True)
    return changed


def check_in_working(path, old, built):
    """Every block the scripts changed in HEAD's text stands in the working file too."""
    base = git("show", f"{old}:{path}").decode("utf-8").replace("\r\n", "\n").split("\n")
    mine = open(built, encoding="utf-8").read().replace("\r\n", "\n").split("\n")
    work = open(os.path.join(ROOT, path), encoding="utf-8", newline="").read().replace("\r\n", "\n")
    blocks = 0
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, base, mine, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        if op == "delete":
            sys.exit(f"{path}: the scripts deleted lines of HEAD's text (line {i1 + 1})")
        block = "\n".join(mine[j1:j2])
        if block.strip() and block not in work:
            sys.exit(f"{path}: a changed block (line {j1 + 1}) is not in the working file as it stands")
        blocks += 1
    if blocks == 0:
        sys.exit(f"{path}: the scripts changed nothing")
    print(f"{path}: {blocks} changed blocks, each in the working file")


def blob_of(path, src, env):
    raw = open(src, "rb").read()
    blob = git("hash-object", "-w", "--path", path, src, env=env).decode().strip()
    stored = git("cat-file", "-p", blob, env=env)
    if stored not in (raw, raw.replace(b"\r\n", b"\n")):
        sys.exit(f"{path}: the blob differs from the file as read ({len(stored)} against {len(raw)} bytes)")
    if b"\0" in stored:
        sys.exit(f"{path}: NUL bytes in the blob")
    return blob


def main():
    old = git("rev-parse", "HEAD").decode().strip()
    base = os.path.join(os.path.dirname(os.path.abspath(PRIVATE)), "head_copy")
    if os.path.exists(base):
        shutil.rmtree(base)
    build_from_head(old, base)
    code_paths = [p for ps in CODE_EDITS.values() for p in ps]
    note_paths = [p for ps in NOTE_EDITS.values() for p in ps] + list(FILE_EDITS.values())
    for p in code_paths + note_paths:
        check_in_working(p, old, os.path.join(base, p))
    env = dict(os.environ, GIT_INDEX_FILE=PRIVATE)
    git("read-tree", old, env=env)
    blobs = {}
    commit = old
    for paths, msg in ((code_paths, MSG_CODE), (note_paths + NEW_FILES, MSG_NOTES)):
        for p in paths:
            src = os.path.join(base, p) if p not in NEW_FILES else os.path.join(ROOT, p)
            blobs[p] = blob_of(p, src, env)
            git("update-index", "--add", "--cacheinfo", f"100644,{blobs[p]},{p}", env=env)
        tree = git("write-tree", env=env).decode().strip()
        commit = git("commit-tree", tree, "-p", commit, "-m", msg, env=env).decode().strip()
        print(f"commit {commit[:8]}: {len(paths)} paths")
    git("update-ref", "refs/heads/main", commit, old)
    for p, b in blobs.items():
        git("update-index", "--add", "--cacheinfo", f"100644,{b},{p}")
    print(f"main {old[:8]} -> {commit[:8]}")


if __name__ == "__main__":
    main()
