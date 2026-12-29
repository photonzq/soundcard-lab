"""Inserts plan Section 176 (section176.md, the evaluation of an external-excitation mode for H1 and H2) at the plan's
end, after Section 175, and commits it with its five figures (as bytes), its scripts, the git-ignore line for its PDFs
and the index's rows, through a temporary index: the plan, the index and .gitignore are HEAD's versions with this
work's lines alone, so that no other session's uncommitted line goes with them; the working files get the same edits
afterwards. main moves only if no other commit came first.

Run from the repository's root:
    python notes/framework/scripts_archive/external_mode/insert_section176.py
"""
import io
import os
import subprocess
import tempfile

from PIL import Image

PLAN = "notes/framework/framework_plan.md"
DIR = "notes/framework/scripts_archive/external_mode"
DRAFT = f"{DIR}/section176.md"
SCRIPT = f"{DIR}/insert_section176.py"
TEXTS = [f"{DIR}/fig_external_designs.py", f"{DIR}/edit_method_names.py", f"{DIR}/check_section176_numbers.py",
         SCRIPT, DRAFT]
FIGS = [f"notes/framework/figures/framework_external_{n}.png" for n in ("freerun", "hits", "correlation", "untick",
                                                                         "method")]
INDEX = "notes/framework/scripts_archive/README.md"
IGNORE = ".gitignore"
IGNORE_AFTER = "notes/framework/research_records/ratio_estimator/local/\n"
IGNORE_LINE = "notes/framework/research_records/external_mode/local/\n"
INDEX_HEAD = ("## An external-excitation mode for H1 and H2, the inputs averaged with no stimulus played "
              "(`external_mode/`, plan Section 176)")
INDEX_SECTION = INDEX_HEAD + """

| Script | What it does | Output |
|---|---|---|
| `external_mode/section176.md` | The text of plan Section 176, the evaluation of an external-excitation mode for $H_1$ and $H_2$, the program playing nothing and the two inputs averaged per FFT bin: what exists in four places, what carries over (Eqs. 575 and 576, Table 403, the SNR of the averaged estimate from the coherence and the count of records), what impact testing adds (Eq. 577), where the mode could live and how it could be entered (Table 404, Figures 508 to 512), what building it touches and the user's choices; inserted after Section 175 by `insert_section176.py`. | Historical |
| `external_mode/fig_external_designs.py` | Figures 508 to 512, a flow diagram for each design of Section 176 (flow_style.py, its layout check passing). The PNGs to `figures/`, the PDFs to the git-ignored `research_records/external_mode/local/`. Arguments: figure names, or none for all. | `framework_external_*` |
| `external_mode/edit_method_names.py` | A one-off edit of `fig_external_designs.py`, first run inline: the page's own names (the Method list, the Minimum dwell, the impulse method's fields) and the count of records in the SNR block. | Historical |
| `external_mode/check_section176_numbers.py` | Checks of Section 176's numbers, printed as value, reference, error and tolerance: the worked dB values, the delay's bias, the bins in a band, the table's windows, and a small Monte Carlo of Eq. 575's right side and of the coherence of unrelated signals. | Printed table |
| `external_mode/insert_section176.py` | The commit: Section 176 at the plan's end, after Section 175, with its figures (as bytes), its scripts, the git-ignore line and these rows, through a temporary index with HEAD's plan, index and .gitignore and this work's lines alone. | Historical |
"""
MESSAGE = (
    "Plan Section 176: an external-excitation mode for H1 and H2, the program playing nothing and the two inputs "
    "averaged per FFT bin, evaluated as the user asked (Eqs. 575-577, Tables 403-404, Figures 508-512): most of it "
    "exists (the FRA's External trigger, xspectrum, the correlation page's averager, the main page's cross-spectrum); "
    "the SNR of the averaged estimate is about N gamma^2/(1 - gamma^2), checked by a small Monte Carlo; impact testing "
    "needs a record per hit, a window per input and the exponential window's damping taken out; the FRA page running "
    "free or per hit, or the correlation page; unticking every output or a method of its own; what building touches "
    "and the choices for the user"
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


def png_of(path):
    raw = open(path, "rb").read()
    assert raw.startswith(b"\x89PNG\r\n\x1a\n") and raw.endswith(b"IEND\xaeB`\x82"), f"{path}: not a whole PNG"
    Image.open(io.BytesIO(raw)).load()
    return raw


def edit_working(path, edit):
    raw = open(path, "rb").read()
    assert b"\0" not in raw, f"{path}: the working file reads with NUL bytes"
    text = raw.decode("utf-8")
    crlf = "\r\n" in text
    new = edit(text.replace("\r\n", "\n"))
    open(path, "wb").write((new.replace("\n", "\r\n") if crlf else new).encode("utf-8"))


SECTION = text_of(DRAFT)
long_lines = [n for n, line in enumerate(SECTION.split("\n"), 1) if len(line) > 120 and not line.startswith("|")]
assert not long_lines, f"{DRAFT}: prose lines over 120 characters: {long_lines}"


def edit_plan(text):
    if "\n## 176. " not in text:
        start = text.index("\n## 175. ")
        nxt = text.find("\n## ", start + 1)  # another session's uncommitted section after 175, if any, stays after
        if nxt < 0:
            text = text.rstrip("\n") + "\n\n" + SECTION.rstrip("\n") + "\n"
        else:
            text = text[:nxt].rstrip("\n") + "\n\n" + SECTION.rstrip("\n") + "\n" + text[nxt:]
    return text


def edit_index(text):
    if INDEX_HEAD not in text:
        text = text.rstrip("\n") + "\n\n" + INDEX_SECTION
    return text


def edit_ignore(text):
    if IGNORE_LINE not in text:
        assert text.count(IGNORE_AFTER) == 1, ".gitignore: the ratio_estimator line is not as expected"
        text = text.replace(IGNORE_AFTER, IGNORE_AFTER + IGNORE_LINE)
    return text


def main():
    head = git("rev-parse", "HEAD").decode().strip()
    assert git("symbolic-ref", "HEAD").decode().strip() == "refs/heads/main"
    assert git("config", "user.email").decode().strip().endswith(".invalid"), "the repository's own identity is not set"
    assert not git("ls-tree", head, "--", SCRIPT).strip(), f"{SCRIPT}: already on main"
    plan = git("show", f"{head}:{PLAN}").decode("utf-8")
    assert "\n## 175. " in plan and "\n## 176. " not in plan, "the plan does not end at Section 175"
    meant = {
        PLAN: edit_plan(plan).encode("utf-8"),
        INDEX: edit_index(git("show", f"{head}:{INDEX}").decode("utf-8")).encode("utf-8"),
        IGNORE: edit_ignore(git("show", f"{head}:{IGNORE}").decode("utf-8")).encode("utf-8"),
    }
    for path in TEXTS:
        meant[path] = text_of(path).encode("utf-8")
    for path in FIGS:
        meant[path] = png_of(path)
    fd, index = tempfile.mkstemp(prefix="section176-insert-")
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
    edit_working(PLAN, edit_plan)  # other sessions' uncommitted lines kept
    edit_working(INDEX, edit_index)
    edit_working(IGNORE, edit_ignore)
    git("reset", "-q", "--", *meant)
    bad = [p for p in meant if git("cat-file", "blob", f"{commit}:{p}") != meant[p]]
    changed = git("diff", "--name-only", head, commit).decode().split()
    print(f"main {head[:8]} -> {commit[:8]}; {len(meant)} paths, {len(changed)} changed; committed unlike meant: "
          f"{bad or 'none'}; outside the list: {sorted(set(changed) - set(meant)) or 'none'}")
    for path in meant:
        working = png_of(path) if path.endswith(".png") else text_of(path).encode("utf-8")
        print(f"{path}: the working file equals the committed version: {working == meant[path]}")


if __name__ == "__main__":
    main()
