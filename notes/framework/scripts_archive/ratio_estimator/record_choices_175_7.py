"""Records the user's choices on plan Section 175 (2026-12-29: whole-window fits, a third curve, the name Hr, the
build to wait) as the late subsection 175.7, with no numbered item, and brings the manual's source map up to date: its
note on the ratio of the mean amplitudes (the design log now holds the comparison in P175, the user's choices) and the
equation rows that P175's Eqs. 572 to 574 now match. Commits through a temporary index: each file is HEAD's version
with these edits alone (each replacement must find its text exactly once), this script and its row; the working files
get the same edits afterwards, other sessions' lines kept. main moves only if no other commit came first.

Run from the repository's root:
    python notes/framework/scripts_archive/ratio_estimator/record_choices_175_7.py
"""
import os
import subprocess
import sys
import tempfile

PLAN = "notes/framework/framework_plan.md"
MAP = "notes/manual/source_map.md"
SCRIPT = "notes/framework/scripts_archive/ratio_estimator/record_choices_175_7.py"
INDEX = "notes/framework/scripts_archive/README.md"

SUBSECTION = (
    "### 175.7 The user's choices\n\n"
    "On 2026-12-29 the user chose to compute $H_\\mathrm{r}$ from whole-window fits of both inputs with one harmonic "
    "model\n"
    "(Figure 502), to show it as a third curve beside $H_1$ and the dashed $H_2$, every other use keeping $H_1$ "
    "(Figure 505),\n"
    "and to call it Hr, with the export columns `hr_db` and `hr_phase_deg`. The user asked for the choices to be "
    "recorded\n"
    "and the build to wait for a later request, so nothing is built yet; 175.5 lists what the build touches, and its\n"
    "as-built notes will follow as a late subsection with no new numbers.\n"
)

MAP_EDITS = [
    ("- **The ratio of the mean amplitudes** (`sec:fr-stepped-two`). Neither the design log nor I13 compares "
     "$\\hat H_1$ and\n"
     "  $\\hat H_2$ with dividing the two inputs' mean demodulated amplitudes; the manual does, as the user asked, "
     "with its\n"
     "  own derivation and a Monte Carlo of four segments (`manual_chapters/ch23_ratio_numbers.py`, 25 checks; the\n"
     "  figure's markers come from `manual_chapters/fig_ch23_estimators.py`, with another seed). The program computes\n"
     "  $\\hat H_1$, $\\hat H_2$ and $\\gamma^2$, not $\\hat H_\\mathrm{r}$; whether it should is for the user to "
     "decide.\n",
     "- **The ratio of the mean amplitudes** (`sec:fr-stepped-two`). The manual compared $\\hat H_1$ and $\\hat H_2$ "
     "with\n"
     "  dividing the two inputs' mean demodulated amplitudes first, as the user asked, with its own derivation and a "
     "Monte\n"
     "  Carlo of four segments (`manual_chapters/ch23_ratio_numbers.py`, 25 checks; the figure's markers come from\n"
     "  `manual_chapters/fig_ch23_estimators.py`, with another seed); the design log took the comparison into P175 "
     "with\n"
     "  the ways of adding it to the program. The program computes $\\hat H_1$, $\\hat H_2$ and $\\gamma^2$; the user "
     "chose\n"
     "  (2026-12-29) to add $\\hat H_\\mathrm{r}$, computed from whole-window fits of both inputs and shown as a third "
     "curve\n"
     "  named Hr (P175.7), not built yet. When it is built, the chapter's subsection, which analyses the four "
     "segments'\n"
     "  sums, gains the whole-window form.\n"),
    ("| `eq:fr-level-units` | Eq. 570 | `eq:fr-ratio` | — (derived here, as the user asked) |",
     "| `eq:fr-level-units` | Eq. 570 | `eq:fr-ratio` | Eq. 572 (P175, after the manual) |"),
    ("| `eq:fr-ratio-error` | — (derived here) | `eq:fr-ratio-gain` | — (derived here) |",
     "| `eq:fr-ratio-error` | Eq. 573 (P175) | `eq:fr-ratio-gain` | — (derived here) |"),
    ("| `eq:fr-ratio-bias` | — (derived here) | `eq:fr-ratio-db` | — (derived here) |",
     "| `eq:fr-ratio-bias` | Eq. 574 (P175) | `eq:fr-ratio-db` | — (derived here) |"),
]

ROW_AFTER = "| `ratio_estimator/insert_section175.py` |"
ROW = ("| `ratio_estimator/record_choices_175_7.py` | The user's choices on Section 175 as 175.7 (whole-window fits, a "
       "third curve, the name Hr, the build to wait) and the manual's source map brought up to date, through a "
       "temporary index. | Historical |\n")
MESSAGE = (
    "Plan 175.7: the user's choices on the third two-input estimate, Hr computed from whole-window fits of both "
    "inputs, shown as a third curve beside H1 and H2 with every other use keeping H1, named Hr (export columns hr_db, "
    "hr_phase_deg), the build to wait for a later request; the manual's source map notes the choices and P175's "
    "Eqs. 572-574"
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


def edit_plan(text):
    if "### 175.7 " in text:
        return text
    assert "\n## 175. " in text, "Section 175 is not in the plan"
    nxt = text.find("\n## 176. ")
    if nxt < 0:
        return text.rstrip("\n") + "\n\n" + SUBSECTION
    return text[:nxt].rstrip("\n") + "\n\n" + SUBSECTION + text[nxt:]


def edit_map(text):
    for old, new in MAP_EDITS:
        if new in text:
            continue
        assert text.count(old) == 1, f"source map: {old[:60]!r} not found once"
        text = text.replace(old, new)
    return text


def edit_index(text):
    if "`ratio_estimator/record_choices_175_7.py`" not in text:
        assert text.count(ROW_AFTER) == 1, "the row of insert_section175.py is not as expected"
        start = text.index(ROW_AFTER)
        end = text.index("\n", start) + 1
        text = text[:end] + ROW + text[end:]
    return text


def check_lengths():
    """--check: the lines this script writes into the notes, those over 120 characters named; nothing changes."""
    lines = SUBSECTION.split("\n") + [ln for _, new in MAP_EDITS for ln in new.split("\n")]
    long = [(len(ln), ln[:60]) for ln in lines if len(ln) > 120 and not ln.startswith("|")]
    print(f"{len(lines)} lines written; prose lines over 120 characters: {long or 'none'}")


def main():
    if "--check" in sys.argv:
        check_lengths()
        return
    head = git("rev-parse", "HEAD").decode().strip()
    assert git("symbolic-ref", "HEAD").decode().strip() == "refs/heads/main"
    assert git("config", "user.email").decode().strip().endswith(".invalid"), "the repository's own identity is not set"
    assert not git("ls-tree", head, "--", SCRIPT).strip(), f"{SCRIPT}: already on main"
    meant = {
        PLAN: edit_plan(git("show", f"{head}:{PLAN}").decode("utf-8")).encode("utf-8"),
        MAP: edit_map(git("show", f"{head}:{MAP}").decode("utf-8")).encode("utf-8"),
        INDEX: edit_index(git("show", f"{head}:{INDEX}").decode("utf-8")).encode("utf-8"),
        SCRIPT: text_of(SCRIPT).encode("utf-8"),
    }
    fd, index = tempfile.mkstemp(prefix="section175-7-")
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
    edit_working(PLAN, edit_plan)
    edit_working(MAP, edit_map)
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
