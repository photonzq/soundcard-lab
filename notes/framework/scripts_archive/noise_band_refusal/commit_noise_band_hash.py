"""The commit that stamps ui_audit.md's GEN-26 with the commit that fixed it (12d376b6, commit_noise_band.py), this
script and its row, through a temporary index: ui_audit.md is HEAD's version with GEN-26's "**Fixed.**" paragraph
alone replaced, the archive's index HEAD's version with this row put in after the commit_noise_band.py row, and the
working files get the same edits afterwards, other sessions' lines kept. main moves only if no other commit came first.

Run from the repository's root:
    python notes/framework/scripts_archive/noise_band_refusal/commit_noise_band_hash.py
"""
import os
import subprocess
import tempfile

FIX = "12d376b"
AUDIT = "notes/framework/ui_audit.md"
OLD = (
    "  **Fixed.** The builder returns a code of its own for each (`kGenBandEmpty`, `kGenBandNoStiOctave`), and the row is\n"
    "  refused with \"band holds no bin in the STI octaves, 89.1 Hz to 11.22 kHz\" or \"band holds no bin of the period\"\n"
    "  (plan Section 106.9; interfaces.md, Section 5, code 40). `command_checks` refuses five such bands with their reasons\n"
    "  and builds two that hold bins.\n"
)
NEW = (
    f"  **Fixed** in {FIX}. The builder returns a code of its own for each (`kGenBandEmpty`, `kGenBandNoStiOctave`), and\n"
    "  the row is refused with \"band holds no bin in the STI octaves, 89.1 Hz to 11.22 kHz\" or \"band holds no bin of the\n"
    "  period\" (plan Section 106.9; interfaces.md, Section 5, code 40). `command_checks` refuses five such bands with their\n"
    "  reasons and builds two that hold bins.\n"
)
SCRIPT = "notes/framework/scripts_archive/noise_band_refusal/commit_noise_band_hash.py"
INDEX = "notes/framework/scripts_archive/README.md"
ROW_AFTER = "| `noise_band_refusal/commit_noise_band.py` |"
ROW = (
    "| `noise_band_refusal/commit_noise_band_hash.py` | The commit that stamps ui_audit.md's GEN-26 with the commit "
    "that fixed it, this script and this row, through a temporary index. | Historical |\n"
)
MESSAGE = "ui_audit.md: GEN-26, found while writing the manual's Chapter 25, fixed in 12d376b6"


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


def edit_audit(text):
    if NEW not in text:
        assert text.count(OLD) == 1, "GEN-26's Fixed paragraph is not as expected"
        text = text.replace(OLD, NEW)
    return text


def edit_index(text):
    if "`noise_band_refusal/commit_noise_band_hash.py`" not in text:
        assert text.count(ROW_AFTER) == 1, "the row of commit_noise_band.py is not as expected"
        start = text.index(ROW_AFTER)
        end = text.index("\n", start) + 1
        text = text[:end] + ROW + text[end:]
    return text


def main():
    head = git("rev-parse", "HEAD").decode().strip()
    assert git("symbolic-ref", "HEAD").decode().strip() == "refs/heads/main"
    assert git("config", "user.email").decode().strip().endswith(".invalid"), "the repository's own identity is not set"
    assert git("merge-base", "--is-ancestor", FIX, head, env=None) == b"", "the fix is not on main"
    assert not git("ls-tree", head, "--", SCRIPT).strip(), f"{SCRIPT}: already on main"
    for name, line in (("ui_audit.md", NEW), ("README.md", ROW)):
        for piece in line.split("\n"):
            assert len(piece) <= 120 or name == "README.md", f"{name}: a line of {len(piece)} characters"
    meant = {
        AUDIT: edit_audit(git("show", f"{head}:{AUDIT}").decode("utf-8")).encode("utf-8"),
        INDEX: edit_index(git("show", f"{head}:{INDEX}").decode("utf-8")).encode("utf-8"),
        SCRIPT: text_of(SCRIPT).encode("utf-8"),
    }
    fd, index = tempfile.mkstemp(prefix="noise-band-hash-index-")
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
    edit_working(AUDIT, edit_audit)
    edit_working(INDEX, edit_index)
    git("reset", "-q", "--", *meant)
    bad = [p for p in meant if git("cat-file", "blob", f"{commit}:{p}") != meant[p]]
    changed = git("diff", "--name-only", head, commit).decode().split()
    print(f"main {head[:8]} -> {commit[:8]}; {len(meant)} paths, {len(changed)} changed; committed unlike meant: "
          f"{bad or 'none'}; outside the list: {sorted(set(changed) - set(meant)) or 'none'}")
    for path in meant:
        print(f"{path}: the working file equals the committed version: {text_of(path).encode('utf-8') == meant[path]}")


if __name__ == "__main__":
    main()
