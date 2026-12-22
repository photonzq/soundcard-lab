"""The commits of plan Section 132.4 on main, the least hop of nfft/32 the user chose for C25, through a private index:

  code   the rule in spectrum.h, the engine's refusal, the gateway's refusal, the preset's note, dsp_checks and
         preset_check (edit_overlap_limit.py)
  notes  Section 132.4 with Figure 397, Section 132's opening and 132.2 brought up to date, interfaces.md (code 33 and
         the spectrum message), preset_file_format.md, performance_review.md (C25), meters_csv_and_dsp_review.md's row
         20, the scripts and their README rows

Every text file is built from HEAD's text by this work's edits, so another session's change to the same file is kept;
each code file built so must equal its working file (LF line ends). The scripts and the figure are taken from their
working files. Every committed blob is checked, and the shared index is given the new blobs for these paths alone. The
identity is the repository's own (git config).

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
AL = "notes/framework/scripts_archive/analysis_load/"
SCRIPTS = [AL + n for n in ("edit_overlap_limit.py", "fig_overlap_limit_flow.py", "section132_4.md",
                            "commit_overlap_limit.py")]
FIGURE = "notes/framework/figures/framework_overlap_limit_flow.png"
PLAN = "notes/framework/framework_plan.md"
IFACE = "notes/framework/interfaces.md"
PRESET = "notes/framework/preset_file_format.md"
PERF = "notes/framework/performance_review.md"
REVIEW = "notes/framework/meters_csv_and_dsp_review.md"
README = "notes/framework/scripts_archive/README.md"
ROWS = (
    "| `analysis_load/edit_overlap_limit.py` | The least hop of nfft/32 (plan Section 132.4): the rule in `spectrum.h`, "
    "the engine's and the gateway's refusals, the preset's note, `dsp_checks` and `preset_check`. Run from the "
    "repository's root. | Historical |\n"
    "| `analysis_load/fig_overlap_limit_flow.py` | Figure 397, the highest overlap as built, with `flow_style.py`. | "
    "`figures/framework_overlap_limit_flow.png` |\n"
    "| `analysis_load/section132_4.md` | The text of plan Section 132.4 as inserted. | Historical |\n"
    "| `analysis_load/commit_overlap_limit.py` | The two commits, code and notes, through a private index from HEAD's "
    "text; the notes' edits applied to the working files with `apply notes`. Run from the repository's root. | "
    "Historical |\n")
MSG = {
    "code": (
        "Spectrum: an overlap above 96.875 %, beyond the pages' choices, is refused with a reason everywhere (plan "
        "Section 132.4, C25, the user's choice of a least hop of nfft/32). spectrum.h holds the rule (kWelchMaxOverlap, "
        "welch_overlap_ok), which the gateway compiles too; the engine's code 33 refuses it from any client; the "
        "gateway refuses the whole spectrum message with the reason in spectrum.message; a preset's spectrum section "
        "loads without it, with a note. The worst load is then the pages' own: at most 30 % of a core for eight "
        "channels at 192 kHz with FFTW. Checks: dsp_checks, preset_check\n"),
    "notes": (
        "Plan Section 132.4: the least hop of nfft/32 as built, Figure 397, its checks and the Linux run; Section 132's "
        "opening and 132.2 brought up to date; interfaces.md (code 33, the spectrum message's overlap), "
        "preset_file_format.md, performance_review.md (C25) and meters_csv_and_dsp_review.md's row 20 record the "
        "choice; the scripts in scripts_archive/analysis_load\n"),
}
STATE = pathlib.Path(".git") / "overlap_limit_head"


def swap(text, old, new):
    if text.count(old) != 1:
        raise SystemExit(f"not found once: {old[:80]!r}")
    return text.replace(old, new)


def edit_plan(text):
    if "### 132.4 " in text:
        raise SystemExit("the plan already has Section 132.4")
    text = swap(text, "choose; nothing in it is built yet.\n",
                "choose. The user chose a least hop of $N/32$, refused with a reason; Section 132.4 records it as built.\n")
    text = swap(text, """The pages offer overlaps up to 96.875 %, a hop of $N/32$. The gateway, though, takes any overlap below 1
(`main_page.cpp`) and the engine any from 0 to below 1 (`engine_main.cpp`), so a program through the REST interface or
a preset can set a hop of one frame. Table 330 and Figure 396 give the load for eight channels at 192 kHz, by Eqs. 509
to 511 (`scripts_archive/analysis_load/load_cases.py`).
""", """The pages offer overlaps up to 96.875 %, a hop of $N/32$. Before Section 132.4, though, the gateway took any
overlap below 1 (`main_page.cpp`) and the engine any from 0 to below 1 (`engine_main.cpp`), so a program through the
REST interface or a preset could set a hop of one frame. Table 330 and Figure 396 give the load for eight channels at
192 kHz, by Eqs. 509 to 511 (`scripts_archive/analysis_load/load_cases.py`).
""")
    section = (HERE / "section132_4.md").read_text(encoding="utf-8").replace("\r\n", "\n")
    if "LINUX_RUN" in section:
        raise SystemExit("section132_4.md still holds the place of the Linux run")
    return text.rstrip("\n") + "\n\n" + section.rstrip("\n") + "\n"


def edit_iface(text):
    text = swap(text, "`args[0]` overlap (0 to below 1),",
                "`args[0]` overlap (0 to 0.96875, a hop of at least `nfft`/32 frames; framework_plan.md, Section 132),")
    return swap(text, "overlap` (from 0 up to below 1 of a segment; the page offers 0, 0.5, 0.75, 0.875, 0.9375 and 0.96875)",
                "overlap` (0 to 0.96875 of a segment, which the page offers as 0, 0.5, 0.75, 0.875, 0.9375 and 0.96875; a "
                "higher one refuses the whole message, the reason in `spectrum.message`; framework_plan.md, Section 132)")


def edit_preset(text):
    return swap(text, "| | `overlap` | 0 up to below 1 |",
                "| | `overlap` | 0 to 0.96875; a higher one is left out with a note, the section's other settings loaded "
                "(framework_plan.md, Section 132) |")


def edit_perf(text):
    text = swap(text, "| holds | larger, read below; a load limit is the user's setting |",
                "| holds | larger, read below; the user chose a least hop of $N/32$, built (plan Section 132) |")
    text = swap(text, "from the length, the rate and the channels, refused above a share the user sets.\n",
                "from the length, the rate and the channels, refused above a share the user sets. The user chose the least\n"
                "hop of $N/32$, refused with a reason (plan Section 132).\n")
    return swap(text, "previews' time response (C24); a limit on the analysis load and its cases (C25); and the harmonic playback's cap at\n",
                "previews' time response (C24); a limit on the analysis load (C25, since built as a least hop of $N/32$, plan\n"
                "Section 132); and the harmonic playback's cap at\n")


def edit_review(text):
    return swap(text, "| A limit on the analysis load remains the user's decision (C25). |",
                "| The user chose a least hop of $N/32$, refused with a reason; built in plan Section 132.4. |")


def edit_readme(text):
    if "edit_overlap_limit.py" in text:
        raise SystemExit("the README already has these rows")
    lines = text.splitlines(keepends=True)
    at = [i for i, line in enumerate(lines) if line.startswith("| `analysis_load/commit_section132.py` |")]
    if len(at) != 1:
        raise SystemExit("the README's commit_section132.py row was not found once")
    lines.insert(at[0] + 1, ROWS)
    return "".join(lines)


NOTE_EDITS = {PLAN: edit_plan, IFACE: edit_iface, PRESET: edit_preset, PERF: edit_perf, REVIEW: edit_review,
              README: edit_readme}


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
        for path, ed in load("edit_overlap_limit").EDITS.items():
            built = apply_edits(head_text(path), ed).encode("utf-8")
            if built != lf(pathlib.Path(path).read_bytes()):
                raise SystemExit(f"{path}: HEAD's text with this work's edits differs from the working file")
            want[path] = built
        return want
    for path, edit in NOTE_EDITS.items():
        want[path] = edit(head_text(path)).encode("utf-8")
    for path in SCRIPTS:
        want[path] = lf(pathlib.Path(path).read_bytes())
    want[FIGURE] = pathlib.Path(FIGURE).read_bytes()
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
