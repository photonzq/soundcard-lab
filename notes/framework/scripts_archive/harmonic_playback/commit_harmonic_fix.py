"""The commits of plan Section 133.4 on main, the harmonic playback's fix the user chose, through a private index:

  code   four interleaved chains with the AVX2 and FMA copy (engine/src/harmonic_sum.h, .cpp, _avx2.cpp, new), the
         budget across the sources, the render thread's timing and the console line, the build and dsp_checks
         (edit_harmonic_fix.py for the files that were there)
  notes  Section 133.4 with Figures 399 and 400 and Table 332, Section 133's opening, performance_review.md (C14),
         meters_csv_and_dsp_review.md's row 21, the scripts and their README rows

Every text file that was there is built from HEAD's text by this work's edits, so another session's change to the same
file is kept; each code file built so must equal its working file (LF line ends), and the new files are taken from
theirs. The scripts and the figures are taken from their working files. Every committed blob is checked, and the
shared index is given the new blobs for these paths alone. The identity is the repository's own (git config).

  apply notes            applies the notes' edits to the working files
  prepare code|notes     writes the tree on HEAD and prints it with the diff's files
  finish code|notes T    commits tree T on the HEAD it was built from and moves main only from that HEAD

Run from the repository root.
"""
import importlib.util
import os
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
AL = "notes/framework/scripts_archive/harmonic_playback/"
SCRIPTS = [AL + n for n in ("edit_harmonic_fix.py", "render_bench.cpp", "linux_fix_run.sh", "fig_harmonic_fix_flow.py",
                            "fig_render_before_after.py", "section133_4.md", "commit_harmonic_fix.py")]
FIGURES = ["notes/framework/figures/framework_harmonic_fix_flow.png",
           "notes/framework/figures/framework_harmonic_render.png"]
NEW_CODE = ["engine/src/harmonic_sum.h", "engine/src/harmonic_sum.cpp", "engine/src/harmonic_sum_avx2.cpp"]
PLAN = "notes/framework/framework_plan.md"
PERF = "notes/framework/performance_review.md"
REVIEW = "notes/framework/meters_csv_and_dsp_review.md"
README = "notes/framework/scripts_archive/README.md"
ROWS = (
    "| `harmonic_playback/edit_harmonic_fix.py` | The fix (plan Section 133.4) in the files that were there: the "
    "kernel call and the fade weights up to 2047 in `generator.cpp`, the budget (`kHarmonicsPerSecond`, "
    "`harmonic_budget`), the render thread's timing (`output.h`, `output.cpp`), the console lines "
    "(`engine_main.cpp`), the AVX2 file's build (`engine/CMakeLists.txt`) and `dsp_checks`; the new "
    "`harmonic_sum.h`, `.cpp` and `_avx2.cpp` written beside it. Run from the repository's root. | Historical |\n"
    "| `harmonic_playback/render_bench.cpp` | The harmonic playback timed through `gen_render` for one square at "
    "100 Hz, one at 30 Hz and two at 30 Hz at 192 kHz, built against an engine library (Table 332). | "
    "`research_records/harmonic_playback/local/render_before.txt`, `render_after.txt` (git-ignored) |\n"
    "| `harmonic_playback/linux_fix_run.sh` | On the Linux test computer: `build.sh --run-checks` on the changed "
    "tree, then `render_bench.cpp` against the engine library before and after the fix. Argument: the work folder. "
    "| Check |\n"
    "| `harmonic_playback/fig_harmonic_fix_flow.py` | Figure 399, the fix as built, with `flow_style.py`. | "
    "`figures/framework_harmonic_fix_flow.png` |\n"
    "| `harmonic_playback/fig_render_before_after.py` | Figure 400, the render time before and after, from the "
    "benchmark's outputs. | `figures/framework_harmonic_render.png` |\n"
    "| `harmonic_playback/section133_4.md` | The text of plan Section 133.4 as inserted. | Historical |\n"
    "| `harmonic_playback/commit_harmonic_fix.py` | The two commits, code and notes, through a private index from "
    "HEAD's text; the notes' edits applied to the working files with `apply notes`. Run from the repository's root. | "
    "Historical |\n")
MSG = {
    "code": (
        "Harmonic playback: four interleaved Horner chains with an AVX2 and FMA copy chosen at run time, a budget of "
        "2047 harmonics a frame at 192 kHz across all the sources, and a console line when the generator's block takes "
        "longer to render than it lasts (plan Section 133.4, the user's choices A, B, E and F). harmonic_sum.cpp holds "
        "the portable chains and the choice, harmonic_sum_avx2.cpp the vector copy built with AVX2 and FMA on x86-64 "
        "and sharing nothing with the rest of the engine; the fade weights hold up to 2047; gen_render lowers the "
        "sources' bands through amplitude modulation's cut when together they exceed the budget; output_render times "
        "each block and the main loop names a slow one. On the Linux test computer one 30 Hz square at 192 kHz takes "
        "21 % of real time instead of 130 %. Checks: dsp_checks (966) and mod_checks on Windows; build.sh "
        "--run-checks on Linux (11 diagnostics, 41 gateway, 30 page checks)\n"),
    "notes": (
        "Plan Section 133.4: the harmonic playback's fix as built (Eq. 515, Table 332, Figures 399 and 400), the "
        "render times before and after on the Linux test computer, the checks and the Linux run; Section 133's "
        "opening, "
        "performance_review.md (C14) and meters_csv_and_dsp_review.md's row 21 record the choice; the scripts in "
        "scripts_archive/harmonic_playback\n"),
}
STATE = pathlib.Path(".git") / "harmonic_fix_head"


def swap(text, old, new):
    if text.count(old) != 1:
        raise SystemExit(f"not found once: {old[:80]!r}")
    return text.replace(old, new)


def edit_plan(text):
    if "### 133.4 " in text:
        raise SystemExit("the plan already has Section 133.4")
    text = swap(text, "and leaves the choice to the user; nothing in it is built yet.\n",
                "and leaves the choice to the user. The user chose four chains with the AVX2 and FMA copy, a budget "
                "across the\nsources and a console line; Section 133.4 records them as built.\n")
    section = (HERE / "section133_4.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    return text.rstrip("\n") + "\n\n" + section.rstrip("\n") + "\n"


def edit_perf(text):
    text = swap(text, "starts, would fit each computer but make the played waveform depend on the machine.\n",
                "starts, would fit each computer but make the played waveform depend on the machine. The user chose "
                "four\ninterleaved chains with an AVX2 and FMA copy, a budget across the sources and a console line "
                "(plan\nSection 133.4).\n")
    return swap(text, "Section 132); and the harmonic playback's cap at\n192 kHz and its cases (found with C14). One "
                "finding is a bug rather than a cost, found by reading and not yet tested:\n",
                "Section 132); and the harmonic playback's cap at 192 kHz and its cases (found with C14, since built: "
                "plan Section\n133.4). One finding is a bug rather than a cost, found by reading and not yet tested:\n")


def edit_review(text):
    return swap(text, "| A warning or a cap per frame is the user's decision. Plan Section 129's \"about 2 ns\" a "
                "harmonic understates the 3.36 ns measured. |",
                "| The user chose four chains with an AVX2 and FMA copy, a budget across the sources and a console "
                "line; built in plan Section 133.4, a harmonic now 0.5 to 0.8 ns on the Linux test computer. Plan "
                "Section 129's \"about 2 ns\" understated the 3.36 ns measured before. |")


def edit_readme(text):
    if "edit_harmonic_fix.py" in text:
        raise SystemExit("the README already has these rows")
    lines = text.splitlines(keepends=True)
    at = [i for i, line in enumerate(lines) if line.startswith("| `harmonic_playback/commit_section133.py` |")]
    if len(at) != 1:
        raise SystemExit("the README's commit_section133.py row was not found once")
    lines.insert(at[0] + 1, ROWS)
    return "".join(lines)


NOTE_EDITS = {PLAN: edit_plan, PERF: edit_perf, REVIEW: edit_review, README: edit_readme}


def load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def git(*args, data=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], input=data, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args[:3])} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout


def lf(b):
    if b"\0" in b:
        raise SystemExit("a NUL byte: the file was read stale")
    return b.replace(b"\r\n", b"\n")


def apply_edits(text, edits):
    for old, new in edits:
        text = swap(text, old, new)
    return text


def wanted(group, head):
    head_text = lambda p: git("cat-file", "-p", f"{head}:{p}").decode("utf-8")
    want = {}
    if group == "code":
        for path, ed in load("edit_harmonic_fix").EDITS.items():
            built = apply_edits(head_text(path), ed).encode("utf-8")
            if built != lf(pathlib.Path(path).read_bytes()):
                raise SystemExit(f"{path}: HEAD's text with this work's edits differs from the working file")
            want[path] = built
        for path in NEW_CODE:
            if git("ls-tree", head, "--", path).strip():
                raise SystemExit(f"{path} is already in HEAD")
            want[path] = lf(pathlib.Path(path).read_bytes())
        return want
    for path, edit in NOTE_EDITS.items():
        want[path] = edit(head_text(path)).encode("utf-8")
    for path in SCRIPTS:
        want[path] = lf(pathlib.Path(path).read_bytes())
    for path in FIGURES:
        want[path] = pathlib.Path(path).read_bytes()
    return want


def apply_notes():
    for path, edit in NOTE_EDITS.items():
        p = pathlib.Path(path)
        raw = p.read_bytes()
        crlf = b"\r\n" in raw
        text = edit(lf(raw).decode("utf-8"))
        p.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
        print("edited", path)


def blob(data):
    return git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()


def prepare(group):
    head = git("rev-parse", "HEAD").decode().strip()
    want = wanted(group, head)
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(pathlib.Path(tmp) / "index"))
        git("read-tree", head, env=env)
        for path, data in want.items():
            git("update-index", "--add", "--cacheinfo", f"100644,{blob(data)},{path}", env=env)
        tree = git("write-tree", env=env).decode().strip()
    STATE.write_text(head + "\n")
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
        if git("cat-file", "-p", f"{new}:{path}") != data:
            raise SystemExit(f"committed blob of {path} differs from its text")
        git("update-index", "--add", "--cacheinfo", f"100644,{blob(data)},{path}")
    STATE.unlink()
    print("commit", new[:8], "; blobs checked:", len(want))


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "apply" and sys.argv[2] == "notes":
        apply_notes()
    elif len(sys.argv) == 3 and sys.argv[1] == "prepare":
        prepare(sys.argv[2])
    elif len(sys.argv) == 4 and sys.argv[1] == "finish":
        finish(sys.argv[2], sys.argv[3])
    else:
        raise SystemExit(__doc__)
