"""The commits of plan Section 126.8 on main, through a private index as commit_multitone.py makes them, so that the
shared index and the other sessions' changes in the working tree stay as they are: (edges) the engine's edges on frames
fixed, with their checks; (pulse) the duty's ends refused, the main page's range, the pulse width and the level's note,
in the engine, the gateway and the pages, with their checks; (notes) plan Section 126.8 and Table 316's chosen cases,
interfaces.md, preset_file_format.md, Figure 384 and the scripts. Each text blob is the working file with LF line
ends, checked for NUL bytes; the figure byte for byte; the plan and the README, which other sessions edit too, are
built from HEAD's text by insert_section126_8.py. The identity is the repository's own (git config).

  prepare edges|pulse|notes   writes the tree on HEAD and prints it with the diff's files
  finish edges|pulse|notes T  commits tree T on the HEAD it was built from, moves main only from that HEAD, gives the
                              shared index the new blobs for these paths alone, and checks every committed blob

Run from the repository root.
"""
import importlib.util
import os
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
PC = "notes/framework/scripts_archive/pulse_check/"
GROUPS = {
    "edges": ["engine/src/generator.cpp", "engine/src/gen_mod.cpp", "engine/diagnostics/dsp_checks.cpp",
              "engine/diagnostics/mod_checks.cpp"],
    "pulse": ["engine/src/gen_commands.cpp", "engine/apps/engine_main.cpp", "engine/diagnostics/command_checks.cpp",
              "gateway/src/generator.cpp", "gateway/src/generator.h", "gateway/src/preset.cpp",
              "gateway/checks/gen_check.cpp", "gateway/checks/preset_check.cpp", "frontend/web/plot.js",
              "frontend/web/generator.js", "frontend/web/generator.html", "frontend/web/app.js",
              "frontend/web/index.html", "frontend/checks/page_logic_check.js",
              "frontend/checks/generator_page_check.js"],
    "notes": ["notes/framework/interfaces.md", "notes/framework/preset_file_format.md"] + [PC + n for n in """
fix_gen_mod_edges.py pages_pulse_level.py scripts_pulse.py checks_pulse.py mod_check_carrier.py mod_check_on_old.cmd
fig_pulse_width_flow.py render_pulse_dialog.py notes_interfaces_pulse.py section126_8.md insert_section126_8.py
commit_pulse_fixes.py""".split()],
}
BINARY = {"notes": ["notes/framework/figures/framework_pulse_width_flow.png"]}
FROM_HEAD = {"notes": ["notes/framework/framework_plan.md", "notes/framework/scripts_archive/README.md"]}
MSG = {
    "edges": (
        "Engine: a band-limited edge that falls on a frame is placed on the right side of it (plan Section 126.8, the "
        "defect of Section 126.6). blep_sum takes the frames since the latest edge and until the next from whichever "
        "exact 64-bit difference is the smaller, so that an edge up to 1024 phase units after a frame is no longer "
        "rounded onto it, a whole step off; the modulation's shapes take their edges' times the same way (since_until) "
        "and their level from the phase's top 53 bits. Checks: dsp_checks (every period alike for a one-frame pulse "
        "and a 50 % square at fs/N, N 8 to 400; frames 48 and 49 at 1000 Hz), mod_checks section 13 (AM by a square "
        "at three rates whose edges lie just after frames; it fails by 0.5 FS on the code before)\n"),
    "pulse": (
        "Square and pulse (plan Section 126.8, the user's choices of Table 316): the engine refuses a duty of 0 or 1 "
        "with \"duty not between 0 and 100 %\" instead of playing 50 % for 0 and saying \"no room for another source\" "
        "for 1; both dialogs refuse the ends with their reason; the main page's duty takes 0 to 100 as the Generator "
        "page's; a Pulse width row in samples or microseconds, kept by the gateway with the source (pulse_width, "
        "pulse_unit, in presets too), sets the square's duty d = w f / fs at every change so that the width stays "
        "when the frequency changes, a width not shorter than the period refused; an information note beside each "
        "level field on the level, the edges' overshoot and digital against analog clipping. Checks: command_checks, "
        "gen_check (section 11), preset_check, page_logic_check, generator_page_check; all engine, gateway and page "
        "checks pass, built and run on the local computer\n"),
    "notes": (
        "Plan Section 126.8 as built: the edge on a frame fixed, the duty's ends refused, the pulse width, the level's "
        "note and the checks; Table 316 gains the user's chosen cases; Figure 384, the pulse width's flow diagram; "
        "interfaces.md (code 40's duty, the source's pulse_width and pulse_unit) and preset_file_format.md (Table 9); "
        "the scripts in scripts_archive/pulse_check\n"),
}
STATE = pathlib.Path(".git") / "pulse_fixes_head"


def git(*args, data=None, env=None):
    r = subprocess.run(["git", *args], input=data, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args[:3])} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout


def lf(b):
    if b"\0" in b:
        raise SystemExit("a NUL byte: the file was read stale")
    return b.replace(b"\r\n", b"\n")


def wanted(group, head):
    want = {p: lf(pathlib.Path(p).read_bytes()) for p in GROUPS[group]}
    want.update({p: pathlib.Path(p).read_bytes() for p in BINARY.get(group, [])})
    if FROM_HEAD.get(group):
        spec = importlib.util.spec_from_file_location("ins", HERE / "insert_section126_8.py")
        ins = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ins)
        for path in FROM_HEAD[group]:
            text = git("cat-file", "-p", f"{head}:{path}").decode("utf-8")
            text = ins.EDITS[path](text)
            want[path] = lf(text.encode("utf-8"))
    return want


def blob(data):
    return git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()


def mode_of(path):
    return "100755" if path.endswith(".sh") else "100644"


def prepare(group):
    head = git("rev-parse", "HEAD").decode().strip()
    want = wanted(group, head)
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(pathlib.Path(tmp) / "index"))
        git("read-tree", head, env=env)
        for path, data in want.items():
            git("update-index", "--add", "--cacheinfo", f"{mode_of(path)},{blob(data)},{path}", env=env)
        tree = git("write-tree", env=env).decode().strip()
    STATE.write_text(head + "\n")
    pathlib.Path(".git/pulse_fixes_msg").write_bytes(MSG[group].encode())
    print("tree", tree, "on", head[:8])
    print(git("diff-tree", "-r", "--stat=150", head, tree).decode())


def finish(group, tree):
    head = STATE.read_text().strip()
    now = git("rev-parse", "HEAD").decode().strip()
    if now != head:
        raise SystemExit(f"main moved from {head[:8]} to {now[:8]}: prepare again")
    new = git("commit-tree", tree, "-p", head, "-F", "-", data=MSG[group].encode()).decode().strip()
    git("update-ref", "refs/heads/main", new, head)
    want = wanted(group, head)
    for path, data in want.items():
        git("update-index", "--add", "--cacheinfo", f"{mode_of(path)},{blob(data)},{path}")
        if git("cat-file", "-p", f"{new}:{path}") != data:
            raise SystemExit(f"committed blob of {path} differs from its text")
    STATE.unlink()
    pathlib.Path(".git/pulse_fixes_msg").unlink()
    print("commit", new[:8], "; blobs checked:", len(want))


if __name__ == "__main__":
    if sys.argv[1] == "prepare":
        prepare(sys.argv[2])
    elif sys.argv[1] == "finish":
        finish(sys.argv[2], sys.argv[3])
    else:
        raise SystemExit(__doc__)
