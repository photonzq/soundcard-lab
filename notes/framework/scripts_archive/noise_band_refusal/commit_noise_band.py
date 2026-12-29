"""The commit of the periodic noise's band refusals and the room and STI comment fixes, as the user asked ("the code
comment and the confusing refusal shall be fixed. the sti cap is too minor, as mentioned in code comments is all
good"): the engine's builder returns a code of its own for a band without a bin and for a speech-spectrum band without
a bin in the seven octaves, the command path refuses each with its reason, command_checks checks them; the comments of
room_acoustics.cpp and sti.cpp on the external trigger's band and on Lundeby's fit ends, and I13.4, corrected; plan
Section 106.9, interfaces.md Section 5 (code 40), ui_audit.md GEN-26 and the manual's source map record it.

Through a temporary index: each edited file is committed as HEAD's version with this work's hunks alone applied. The
hunks are the differences between HEAD's version and the working file, found with difflib on lines; a hunk is this
work's when its new or old text holds one of the file's markers, and any other hunk (another session's uncommitted
work) is left out and listed. The new files are committed as they are. The archive's index is HEAD's version with this
work's section appended, and the working index gets the same section afterwards. main moves only if no other commit
came first.

Run from the repository's root, first with --dry-run to see the hunks:
    python notes/framework/scripts_archive/noise_band_refusal/commit_noise_band.py [--dry-run]
"""
import difflib
import os
import subprocess
import sys
import tempfile

# each edited file and the strings that mark this work's hunks in it
EDITED = {
    "engine/src/generator.h": ["kGenBand"],
    "engine/src/generator.cpp": ["kGenBand"],
    "engine/src/gen_commands.cpp": ["kGenBand", "band holds no bin"],
    "engine/diagnostics/command_checks.cpp": ["check_noise_band"],
    "gateway/src/room_acoustics.cpp": ["the block before the first one within", "fit leaves", "Every run states one"],
    "gateway/src/sti.cpp": ["Every run states one"],
    "notes/framework/interfaces.md": ["band holds no bin", "every run states one"],
    "notes/framework/framework_plan.md": ["nothing to fill"],
    "notes/framework/ui_audit.md": ["GEN-26"],
    "notes/manual/source_map.md": ["Fixed: the external trigger's band", "Fixed: Lundeby's fits", "GEN-26",
                                   "band holds no bin", "the cap at 1", "end index", "states none", "now refused"],
}
FOLDER = "notes/framework/scripts_archive/noise_band_refusal/"
NEW_TEXT = [FOLDER + name for name in (
    "noise_band_refusal_numbers.py", "check_noise_band_windows.cmd", "commit_noise_band.py")]
INDEX = "notes/framework/scripts_archive/README.md"
SECTION = (
    "\n## The periodic noise's band refusals and the room and STI comments (`noise_band_refusal/`, plan Section "
    "106.9)\n\n"
    "| Script | What it does | Output |\n"
    "|---|---|---|\n"
    "| `noise_band_refusal/noise_band_refusal_numbers.py` | The numbers of plan Section 106.9's paragraph on the band "
    "refusals and of `command_checks`' `check_noise_band`, replayed as the engine computes them: the seven octaves' "
    "outer edges, 89.1 Hz and 11.22 kHz, the bin spacings at 16, 4096 and 65 536 frames, each case's bins and "
    "outcome, the bins 122 to 136 of 80 to 100 Hz, and the two reasons' lengths, 31 and 58 characters; 21 checks. "
    "| Check |\n"
    "| `noise_band_refusal/check_noise_band_windows.cmd` | Builds and runs on this computer the engine's "
    "`command_checks` and `dsp_checks` and the gateway's `room_acoustics_check` and `sti_check` from the last "
    "commit exported with git archive, the changed files of the working tree copied over it, each in a build folder "
    "of its own, a log each. Arguments: the repository root, a new export folder, the engine's and the gateway's "
    "build folders and a log folder. | Tool |\n"
    "| `noise_band_refusal/commit_noise_band.py` | The commit: the engine's band refusals and their check, the room "
    "and STI comments, plan Section 106.9, interfaces.md, ui_audit.md GEN-26, the source map, these scripts and rows, "
    "through a temporary index with HEAD's version of each edited file and this work's hunks alone. | Historical |\n"
)
MESSAGE = (
    "Engine: a periodic noise row whose band holds no bin of the period, or a speech-spectrum row whose bins all lie "
    "outside the seven STI octaves, is refused with its reason (\"band holds no bin of the period\", \"band holds no "
    "bin in the STI octaves, 89.1 Hz to 11.22 kHz\") instead of \"no room for another source\", as the user asked "
    "(ui_audit.md GEN-26; plan Section 106.9; interfaces.md Section 5, code 40); command_checks refuses five such "
    "bands and builds two; the room parameters' and the STI's comments on the external trigger's band and on "
    "Lundeby's fit ends corrected, and I13.4 likewise; the manual's source map records the outcomes, the STI's cap "
    "at 1 left as it is by the user's decision"
)


def git(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def text_of(path):
    raw = open(path, "rb").read()
    assert b"\0" not in raw, f"{path}: the working file reads with NUL bytes"
    return raw.decode("utf-8").replace("\r\n", "\n")


def edit_working(path, edit):
    raw = open(path, "rb").read()
    assert b"\0" not in raw, f"{path}: the working file reads with NUL bytes"
    text = raw.decode("utf-8")
    crlf = "\r\n" in text
    new = edit(text.replace("\r\n", "\n"))
    open(path, "wb").write((new.replace("\n", "\r\n") if crlf else new).encode("utf-8"))


def with_my_hunks(path, head_text, work_text, markers, dry):
    """HEAD's text with the hunks of the working file that hold a marker; prints each hunk and whether it is taken."""
    a = head_text.splitlines(keepends=True)
    b = work_text.splitlines(keepends=True)
    out, taken, left = [], 0, 0
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(a=a, b=b, autojunk=False).get_opcodes():
        if tag == "equal":
            out.extend(a[i1:i2])
            continue
        old, new = "".join(a[i1:i2]), "".join(b[j1:j2])
        mine = any(m in new or m in old for m in markers)
        out.extend(b[j1:j2] if mine else a[i1:i2])
        taken, left = taken + mine, left + (not mine)
        if dry or not mine:
            print(f"--- {path}, lines {i1 + 1}-{i2} of HEAD -> {j1 + 1}-{j2}: {'TAKEN' if mine else 'LEFT OUT'}")
            for line in a[i1:i2]:
                print("  - " + line.rstrip("\n"))
            for line in b[j1:j2]:
                print("  + " + line.rstrip("\n"))
    print(f"{path}: {taken} hunk(s) taken, {left} left out")
    return "".join(out), taken, left


def edit_index(text):
    if "`noise_band_refusal/commit_noise_band.py`" not in text:
        text = text.rstrip("\n") + "\n" + SECTION
    return text


def main():
    dry = "--dry-run" in sys.argv
    head = git("rev-parse", "HEAD").decode().strip()
    assert git("symbolic-ref", "HEAD").decode().strip() == "refs/heads/main"
    email = git("config", "user.email").decode().strip()
    assert email.endswith(".invalid"), "the repository's own identity is not set"
    for path in NEW_TEXT:
        assert not git("ls-tree", head, "--", path).strip(), f"{path}: already on main; merge by hand"
    meant = {}
    for path, markers in EDITED.items():
        head_text = git("show", f"{head}:{path}").decode("utf-8")
        text, taken, _ = with_my_hunks(path, head_text, text_of(path), markers, dry)
        assert taken > 0, f"{path}: no hunk of this work found"
        meant[path] = text.encode("utf-8")
    for path in NEW_TEXT:
        meant[path] = text_of(path).encode("utf-8")
    meant[INDEX] = edit_index(git("show", f"{head}:{INDEX}").decode("utf-8")).encode("utf-8")
    if dry:
        print(f"dry run: {len(meant)} paths would be committed on {head[:8]}")
        return
    fd, index = tempfile.mkstemp(prefix="noise-band-index-")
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
    edit_working(INDEX, edit_index)  # the working index after the commit, other sessions' lines kept
    git("reset", "-q", "--", *meant)
    bad = [p for p in meant if git("cat-file", "blob", f"{commit}:{p}") != meant[p]]
    changed = git("diff", "--name-only", head, commit).decode().split()
    print(f"main {head[:8]} -> {commit[:8]}; {len(meant)} paths, {len(changed)} changed; committed unlike meant: "
          f"{bad or 'none'}; outside the list: {sorted(set(changed) - set(meant)) or 'none'}")
    for path in meant:
        print(f"{path}: the working file equals the committed version: {text_of(path).encode('utf-8') == meant[path]}")


if __name__ == "__main__":
    main()
