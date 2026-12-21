"""The multitone build's two commits on main (plan Section 123), code and notes, through a private index, so that the
shared index and the other sessions' changes in the working tree stay as they are. Each text blob is the working file
with its line ends made LF, as HEAD stores text, checked for NUL bytes (a stale read); the figures go byte for byte.
The plan and the archive's README, which hold other sessions' lines in the working tree, are built instead from HEAD's
text by this work's own scripts (notes_section123_built.py, readme_rows_multitone.py) run in a scratch tree. The
identity is the repository's own (git config).

  prepare code|notes   writes the tree (HEAD's plus these paths) and prints it, with the diff's file list
  finish code|notes T  commits tree T on the HEAD it was built from, moves main only from that HEAD, gives the shared
                       index the new blobs for these paths alone, and checks every committed blob against its text

Run from the repository root.
"""
import os
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
MT = "notes/framework/scripts_archive/multitone_presets/"
CODE = """engine/apps/engine_main.cpp engine/src/gen_commands.cpp engine/src/gen_commands.h
engine/diagnostics/command_checks.cpp gateway/src/generator.cpp gateway/src/generator.h gateway/src/preset.cpp
gateway/checks/gen_check.cpp gateway/checks/preset_check.cpp frontend/web/plot.js frontend/web/generator.js
frontend/web/generator.html frontend/web/app.js frontend/web/index.html frontend/checks/page_logic_check.js
frontend/checks/generator_page_check.js frontend/checks/usability_interactions_check.py""".split()
NOTES = ["notes/framework/interfaces.md", "notes/framework/preset_file_format.md"] + [MT + n for n in """
preset_numbers.py fig_multitone_presets.py tip_multitone_levels.py generator_js_multitone.py wrap_generator_js.py
tidy_generator_js.py app_js_multitone.py units_text_multitone.py checks_multitone.py linux_run_all.sh
notes_interfaces_preset.py section123_built.md notes_section123_built.py readme_rows_multitone.py
commit_multitone.py""".split()]
FIGURES = ["notes/framework/figures/framework_multitone_presets_tones.png",
           "notes/framework/figures/framework_multitone_presets_flow.png"]
FROM_HEAD = {"notes/framework/framework_plan.md": "notes_section123_built.py",
             "notes/framework/scripts_archive/README.md": "readme_rows_multitone.py"}
MSG = {
    "code": (
        "Multitone: the standard two- and three-tone signals in both source dialogs, each tone at its own level, the "
        "level the peak of the tones' sum (plan Section 123, as the user chose). The Generator page's and the main "
        "page's dialogs gain a Signal list (SMPTE, DIN, DIN 70 Hz, CCIF, CCIF 13 kHz, AES17 MD, AES17 DFD, Borberly, "
        "Cordell, Klingelnberg) and a Tone levels field, the signals and the arithmetic shared in plot.js (MT_SIGNALS, "
        "mtTones); the gateway keeps the signal's key with the source and in presets (signal); the engine holds the "
        "tones' sum at the level limit, every tone scaled alike, and answers that sum (gen_hold_multitone); the "
        "gateway fits four tones into the command's 63 characters by giving the amplitudes fewer digits, where the "
        "text was cut before. Checks: command_checks (14 new), gen_check (11 new), preset_check (6 new), "
        "page_logic_check (12 new), generator_page_check's multitone summary changed; every engine diagnostic, gateway "
        "check and Node page check passes on Linux\n"),
    "notes": (
        "Plan Section 123 as built: Subsection 123.7 (the dialogs, the signal's key, the level limit on the tones' "
        "sum, the command's 63 characters, the checks), Table 307's two added signals (DIN at 70 Hz, CCIF at 13 kHz), "
        "Table 309's chosen cases, Figures 377 and 378 redrawn; interfaces.md Sections 5 and 8 (code 40's text and "
        "level limit, the source message's level_db, tones and signal, the level words); preset_file_format.md "
        "Table 9; the scripts in scripts_archive/multitone_presets\n"),
}
STATE = pathlib.Path(".git") / "multitone_commit_head"  # the HEAD a prepared tree was built from


def git(*args, data=None, env=None):
    r = subprocess.run(["git", *args], input=data, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args[:3])} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout


def lf(b):
    if b"\0" in b:
        raise SystemExit("a NUL byte: the file was read stale")
    return b.replace(b"\r\n", b"\n")


def from_head(head, path, script):
    with tempfile.TemporaryDirectory() as tmp:
        dst = pathlib.Path(tmp) / path
        dst.parent.mkdir(parents=True)
        dst.write_bytes(git("cat-file", "-p", f"{head}:{path}"))
        r = subprocess.run([sys.executable, str(HERE / script)], cwd=tmp, capture_output=True, text=True)
        if r.returncode != 0:
            raise SystemExit(f"{script} on HEAD's {path} failed: {r.stdout} {r.stderr}")
        return lf(dst.read_bytes())


def wanted(mode, head):
    if mode == "code":
        return {p: lf(pathlib.Path(p).read_bytes()) for p in CODE}
    want = {p: lf(pathlib.Path(p).read_bytes()) for p in NOTES}
    want.update({p: pathlib.Path(p).read_bytes() for p in FIGURES})
    for path, script in FROM_HEAD.items():
        want[path] = from_head(head, path, script)
    return want


def blob(data):
    return git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()


def mode_of(path):
    return "100755" if path.endswith(".sh") else "100644"


def prepare(mode):
    head = git("rev-parse", "HEAD").decode().strip()
    want = wanted(mode, head)
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(pathlib.Path(tmp) / "index"))
        git("read-tree", head, env=env)
        for path, data in want.items():
            git("update-index", "--add", "--cacheinfo", f"{mode_of(path)},{blob(data)},{path}", env=env)
        tree = git("write-tree", env=env).decode().strip()
    STATE.write_text(head + "\n")
    print("tree", tree, "on", head[:8])
    print(git("diff-tree", "-r", "--stat=160", head, tree).decode())


def finish(mode, tree):
    head = STATE.read_text().strip()
    now = git("rev-parse", "HEAD").decode().strip()
    if now != head:
        raise SystemExit(f"main moved from {head[:8]} to {now[:8]}: prepare again")
    new = git("commit-tree", tree, "-p", head, "-F", "-", data=MSG[mode].encode()).decode().strip()
    git("update-ref", "refs/heads/main", new, head)
    want = wanted(mode, head)
    for path, data in want.items():  # the shared index takes the new blobs for these paths alone
        git("update-index", "--add", "--cacheinfo", f"{mode_of(path)},{blob(data)},{path}")
        if git("cat-file", "-p", f"{new}:{path}") != data:
            raise SystemExit(f"committed blob of {path} differs from its text")
    STATE.unlink()
    print("commit", new[:8], "; blobs checked:", len(want))


if __name__ == "__main__":
    if sys.argv[1] == "prepare":
        prepare(sys.argv[2])
    elif sys.argv[1] == "finish":
        finish(sys.argv[2], sys.argv[3])
    else:
        raise SystemExit(__doc__)
