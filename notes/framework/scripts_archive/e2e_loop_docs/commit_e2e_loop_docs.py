"""The documentation of the end-to-end checks made clear that they need a pass-through from the output to the input, as
the user asked ("the documentation shall be clear that a output-input pass through is needed for the e2e test"):
BUILDING.md ("Checks that need a sound card"), frontend/README.md ("Checks" and the suite runner), engine/README.md
(the Linux checks), the docstring of gateway/tools/live_suite.py and the header of
scripts_archive/linux_port/e2e_suite_linux.sh, with this script's row in the archive README. Each edit is a function
of the file's text, applied to the working files right before the commit and to main's versions for the commit, which
goes through a temporary index (main's tree with these paths alone replaced). Then main moves with its old value as a
guard, the real index of these paths is reset to it, and every committed blob is compared with what was meant.

Run from the repository's root:  python notes/framework/scripts_archive/e2e_loop_docs/commit_e2e_loop_docs.py
                                  (--preview OUT.md writes the new BUILDING.md paragraphs alone)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pz_fit"))
from notes_pzfit_auto import bullets, wrap  # noqa: E402

SELF = "notes/framework/scripts_archive/e2e_loop_docs/commit_e2e_loop_docs.py"

# ---- BUILDING.md -----------------------------------------------------------------------------------------------------
B_OLD_START = "The live checks start the engine and the gateway and play and record through the sound card;"
B_OLD_END = "and the package checks above belong here too.\n"
B_PARA = (
    "The live checks start the engine and the gateway and play and record through the sound card; "
    "`frontend/README.md`, \"Checks\", describes each. `python gateway/tools/live_suite.py --dbfs -16 --log "
    "live.txt` runs them one after another, each with its own engine. They find the programs in the preset build "
    "folders, or where `SCM_ENGINE_BIN` and `SCM_GATEWAY_BIN` say. Only one engine may run at a time: stop any other "
    "first. The render checks that start "
    "the engine (`page_render_check.py`, `pages_header_check.py`, `meters_page_render_check.py`, "
    "`usability_interactions_check.py` and others) and the package checks above belong here too."
)
B_LOOP = (
    "**The end-to-end checks need a pass-through from the output to the input.** Most of them play a tone on the "
    "output and look for it on the input, so what the sound card plays must come back to it:"
)
B_ITEMS = [
    "Connect output 1 to input 1 with a cable, split with a Y-cable to input 2 as well: `loopback_page_check.py` reads "
    "both inputs. The Linux test set-up has a Topping E2x2 whose line output 1 is split to its inputs 1 and 2; its "
    "suite (`notes/framework/scripts_archive/linux_port/e2e_suite_linux.sh`) switches PipeWire's default output and "
    "input to the interface for the run.",
    "The loop's gain at 1 kHz must be at least -40 dB (`loopback_page_check.py --min-loop-gain`), without clipping the "
    "inputs. Through the shared device the tone must reach the inputs above 1e-4 FS rms for `retune_live_check.py`.",
    "The checks written for a laptop (`fra_live_check.py`, `fra_periodic_live_check.py`, `histogram_live_check.py`, "
    "`meters_live_check.py`, `tone_bin_lock_check.py` and `passthrough_live_check.py`) work through the cable, and "
    "also through the air from a laptop's speakers to its microphone in a quiet room.",
    "A few need no pass-through: `device_loss_live_check.py`, `duplex_live_check.py`, `files_live_check.py` and "
    "`page_render_check.py --silent`. `event_console_live_check.py` and `genmod_live_check.py` use the E2x2's digital "
    "loop, its USB output channels 3 to 6 returned as inputs 3 to 6, and `genmod_live_check.py` also uses the analog "
    "cable.",
    "Without the pass-through the checks that look for the tone fail. That is the missing loop, not a fault of the "
    "program.",
]


def edit_building(text):
    assert "pass-through from the output to the input" not in text
    i = text.index(B_OLD_START)
    j = text.index(B_OLD_END, i) + len(B_OLD_END)
    return text[:i] + wrap(B_PARA) + "\n\n" + wrap(B_LOOP) + "\n\n" + bullets(B_ITEMS) + "\n" + text[j:]


# ---- frontend/README.md ----------------------------------------------------------------------------------------------
F_HEAD = "## Checks\n\n"
F_LOOP = (
    "**The live checks need a pass-through from the output to the input.** Most of them play a tone on the output and "
    "look for it on the input: connect output 1 to input 1 with a cable, split with a Y-cable to input 2 as well, at a "
    "loop gain of at least -40 dB at 1 kHz that does not clip the inputs. The checks written for a laptop also work "
    "through the air from its speakers to its microphone in a quiet room. Without a pass-through the checks that look "
    "for the tone fail, which is the missing loop and not a fault of the program; `BUILDING.md`, \"Checks that need a "
    "sound card\", lists which checks need what."
)
F_SUITE_OLD = ("runs every live check through the gateway one after the other, each with its own engine, and prints "
               "a line per check\nwith the failed lines; `--only NAME ...` runs some of them.\n")
F_SUITE_NEW = (
    "runs every live check through the gateway one after the other, each with its own engine, and prints a line per "
    "check with the failed lines; `--only NAME ...` runs some of them. Like the checks it runs, it needs the "
    "pass-through from the output to the input described at the start of this section."
)


def edit_frontend(text):
    assert "pass-through from the output to the input" not in text
    i = text.index(F_HEAD) + len(F_HEAD)
    assert text.count(F_SUITE_OLD) == 1
    text = text[:i] + wrap(F_LOOP) + "\n\n" + text[i:]
    return text.replace(F_SUITE_OLD, wrap(F_SUITE_NEW) + "\n")


# ---- engine/README.md ------------------------------------------------------------------------------------------------
E_OLD = ("Most live checks play a tone on the output and expect it on the input, so without a cable from the output "
         "to the input\nthey fail where they look for the tone; that is the missing loopback, not the port. The page "
         "logic checks\n(`frontend/checks/*.js`) run with Node.js (`sudo apt install -y nodejs`).\n")
E_NEW = (
    "Most live checks, and so the end-to-end suite, need a pass-through from the output to the input: they play a tone "
    "on the output and look for it on the input. Connect output 1 to input 1 with a cable, split with a Y-cable to "
    "input 2 as well, at a loop gain of at least -40 dB at 1 kHz that does not clip the inputs. Without it they fail "
    "where they look for the tone; that is the missing loop, not the port. The page logic checks "
    "(`frontend/checks/*.js`) run with Node.js (`sudo apt install -y nodejs`)."
)


def edit_engine(text):
    assert text.count(E_OLD) == 1
    return text.replace(E_OLD, wrap(E_NEW) + "\n")


# ---- gateway/tools/live_suite.py -------------------------------------------------------------------------------------
L_OLD = ("why it stopped) and the lines of failed checks. The engine is SCM_ENGINE_BIN. The checks play quiet tones "
         "on the\ndefault output and record the default input; nothing else may use the engine meanwhile.\n")
L_NEW = (
    "why it stopped) and the lines of failed checks. The engine is SCM_ENGINE_BIN. The checks play quiet tones on the\n"
    "default output and record the default input, so they need a pass-through from the output to the input: a cable\n"
    "from output 1 to input 1, split with a Y-cable to input 2 as well, at a loop gain of at least -40 dB at 1 kHz\n"
    "that does not clip the inputs (or, for the checks written for a laptop, its speakers and microphone in a quiet\n"
    "room). Without it the checks that look for the tone fail. Nothing else may use the engine meanwhile.\n"
)


def edit_live_suite(text):
    assert text.count(L_OLD) == 1
    return text.replace(L_OLD, L_NEW)


# ---- scripts_archive/linux_port/e2e_suite_linux.sh -------------------------------------------------------------------
S_AFTER = "# programs' paths, is run after it with them. A status file $L/status says where the run stands.\n"
S_ADD = (
    "# It needs the interface's pass-through from the output to the input: line output 1 cabled to inputs 1 and 2 (a\n"
    "# Y-cable), its gain at 1 kHz at least -40 dB without clipping the inputs; the interface returns its USB output\n"
    "# channels 3 to 6 as inputs 3 to 6 by itself. Without the cable the checks that look for the tone fail.\n"
)


def edit_suite_sh(text):
    assert text.count(S_AFTER) == 1 and S_ADD not in text
    return text.replace(S_AFTER, S_AFTER + S_ADD)


# ---- scripts_archive/README.md ---------------------------------------------------------------------------------------
ROWS = [
    "## The end-to-end checks' need for a pass-through from the output to the input, made clear (`e2e_loop_docs/`)",
    "",
    "| Script | Purpose | Output |",
    "|---|---|---|",
    "| `e2e_loop_docs/commit_e2e_loop_docs.py` | BUILDING.md, frontend/README.md, engine/README.md, the docstring of "
    "`gateway/tools/live_suite.py` and the header of `linux_port/e2e_suite_linux.sh` say that the end-to-end checks "
    "need a cable from output 1 to inputs 1 and 2, at what loop gain, which checks need no loop, and what fails "
    "without it; committed through a temporary index from main's versions. Run from the repository's root. | "
    "Historical |",
]


def edit_readme(text):
    assert "(`e2e_loop_docs/`)" not in text
    return text.rstrip("\n") + "\n\n" + "\n".join(ROWS) + "\n"


SHARED = {
    "BUILDING.md": edit_building,
    "frontend/README.md": edit_frontend,
    "engine/README.md": edit_engine,
    "gateway/tools/live_suite.py": edit_live_suite,
    "notes/framework/scripts_archive/linux_port/e2e_suite_linux.sh": edit_suite_sh,
    "notes/framework/scripts_archive/README.md": edit_readme,
}
MESSAGE = (
    "Docs: the end-to-end checks need a pass-through from the output to the input, said plainly, as the user asked. "
    "BUILDING.md (Checks that need a sound card) gives the wiring (output 1 to input 1, split to input 2), the loop "
    "gain (at least -40 dB at 1 kHz, no clipping; above 1e-4 FS rms through the shared device for the retune check), "
    "the laptop checks that also work through the air, the checks that need no loop, and that without the loop the "
    "checks looking for the tone fail; frontend/README.md (Checks and the suite runner), engine/README.md (Linux), the "
    "docstring of gateway/tools/live_suite.py and the header of the Linux suite script say the same"
)


def git(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def main():
    head = git("rev-parse", "HEAD").decode().strip()
    assert git("symbolic-ref", "HEAD").decode().strip() == "refs/heads/main"
    for path, edit in SHARED.items():  # the working files first, other sessions' lines kept
        raw = open(path, "rb").read()
        assert b"\0" not in raw, f"{path}: the working file reads with NUL bytes"
        text = raw.decode("utf-8")
        crlf = "\r\n" in text
        new = edit(text.replace("\r\n", "\n"))
        open(path, "wb").write((new.replace("\n", "\r\n") if crlf else new).encode("utf-8"))
    meant = {SELF: open(SELF, "rb").read().replace(b"\r\n", b"\n")}
    for path, edit in SHARED.items():
        meant[path] = edit(git("show", f"{head}:{path}").decode("utf-8")).encode("utf-8")
    fd, index = tempfile.mkstemp(prefix="e2e-loop-docs-index-")
    os.close(fd)
    os.remove(index)
    env = dict(os.environ, GIT_INDEX_FILE=index)
    try:
        git("read-tree", head, env=env)
        for path, data in meant.items():
            sha = git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()
            listed = git("ls-tree", head, "--", path).decode().split()
            mode = listed[0] if listed else "100644"
            git("update-index", "--add", "--cacheinfo", f"{mode},{sha},{path}", env=env)
        tree = git("write-tree", env=env).decode().strip()
    finally:
        if os.path.exists(index):
            os.remove(index)
    commit = git("commit-tree", tree, "-p", head, "-m", MESSAGE).decode().strip()
    git("update-ref", "refs/heads/main", commit, head)
    git("reset", "-q", "--", *meant)
    bad = [p for p in meant if git("cat-file", "blob", f"{commit}:{p}") != meant[p]]
    changed = git("diff", "--name-only", head, commit).decode().split()
    print(f"main {head[:8]} -> {commit[:8]}; {len(meant)} paths, {len(changed)} changed; committed unlike meant: "
          f"{bad or 'none'}; outside the list: {sorted(set(changed) - set(meant)) or 'none'}")
    for path in SHARED:
        same = open(path, "rb").read().replace(b"\r\n", b"\n") == meant[path]
        print(f"{path}: the working file equals the committed version: {same}")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--preview":
        Path(sys.argv[2]).write_text(wrap(B_PARA) + "\n\n" + wrap(B_LOOP) + "\n\n" + bullets(B_ITEMS) + "\n",
                                     encoding="utf-8", newline="\n")
        print("preview written")
    else:
        main()
