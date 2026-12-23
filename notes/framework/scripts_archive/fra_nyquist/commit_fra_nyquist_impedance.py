"""Plan Section 144.6: whether the FRA page's Nyquist pop-up extends easily to the Impedance page's result (the user:
"consider if it's ez to extend this to the impedace result"): what the Impedance page's complex plane already draws,
what carries over, what differs, what it costs if the pop-up is built as a module of its own, and the cases; this
script's row in the archive README; and the commit through a temporary index (main's tree with these paths alone
replaced). The plan and the README are main's versions with these edits, applied to the working files right before the
commit; then main moves with its old value as a guard, the real index of these paths is reset to it, and every
committed blob is compared with what was meant.

Run from the repository's root:  python notes/framework/scripts_archive/fra_nyquist/commit_fra_nyquist_impedance.py
                                  (--preview OUT.md writes the subsection alone)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pz_fit"))
from notes_pzfit_auto import bullets, wrap  # noqa: E402

SELF = "notes/framework/scripts_archive/fra_nyquist/commit_fra_nyquist_impedance.py"

HEAD = "### 144.6 The pop-up can serve the Impedance page too, if it is built as a module of its own"

S_A = (
    "The user asked whether the pop-up extends easily to the Impedance page's result: \"consider if it's ez to extend "
    "this to the impedace result\". It does, if it is built so from the start."
)

ITEMS = [
    "**What the Impedance page draws now.** Its Complex plane panel (impedance_plan.md, Section 7; `drawNyquist` in "
    "`frontend/web/impedance.js`) plots Im Z against Re Z in ohms for the device's sweep, with its own zoom and a "
    "readout at the page's cursor: the frequency, the two parts, and the stimulus level of a sweep made with the "
    "automatic level. It ranges the two axes apart, each to its own data, so that a circle, such as a loudspeaker's "
    "motional impedance, is drawn as an ellipse; and it draws neither the uncorrected impedance nor the T/S fit, which "
    "the |Z| and phase plots can overlay.",
    "**What carries over.** The view on equal scales fitted to the curves, the marks at each decade, the colours by "
    "frequency with the six maps, the zoom and the readout at the page's cursor depend only on curves of frequency, "
    "real part and imaginary part, so they serve an impedance as they serve a response.",
    "**What differs.** The page keeps one result, the device's sweep, and no history of measurements; its fixture "
    "calibration sets are not measurements. Its curves would be the corrected impedance, the uncorrected one while "
    "Uncorrected is ticked (`raw_re`, `raw_im`), and the T/S fit's while its overlay is ticked, made from the fit's "
    "`fit_abs` and `fit_phase_deg` as $Z = \\lvert Z \\rvert e^{j \\varphi}$. The unit is the ohm with the page's "
    "prefixes, and there is no unit circle and no critical point. Electrochemistry draws $-\\mathrm{Im}\\,Z$ upward, "
    "so that a capacitive arc rises; the page and loudspeaker practice draw $\\mathrm{Im}\\,Z$ upward.",
    "**What it costs.** Built for the FRA page alone, the pop-up would have to be split before a second page could use "
    "it. Built as a module of its own, `nyquist_popup.js`, it takes its curves through one accessor of the page: each "
    "curve's frequencies, real and imaginary parts, colour, dash and name; the unit; the critical point, if any; the "
    "cursor and a way to move it. The FRA page's parts (the history, the 1k Norm switch, the reference, the curve fit) "
    "stay in its accessor, and the Impedance page then needs a button, an accessor of some 40 lines and its checks.",
]

S_B = "The cases this adds:"

CASES = [
    "**What to build.** (a) The module of its own, with the FRA page and the Impedance page at once; (b) the module of "
    "its own with the FRA page now, the Impedance page later; (c) the FRA page alone.",
    "**The Impedance page's imaginary axis.** (a) $\\mathrm{Im}\\,Z$ upward, as its panel draws it; (b) "
    "$-\\mathrm{Im}\\,Z$ upward, electrochemistry's way; (c) a switch between the two.",
]

S_C = (
    "Recommendation: 9a, since the second page costs little once the module exists and its circles then read as "
    "circles; 10a, as the page's panel draws it, with 10c only if electrochemical cells are to be measured."
)


def subsection():
    cases = "\n".join(wrap(f"{n}. {t}", "", " " * (len(str(n)) + 2)) for n, t in enumerate(CASES, 9))
    return "\n\n".join([HEAD, wrap(S_A), bullets(ITEMS), wrap(S_B), cases, wrap(S_C)])


def edit_plan(text):
    assert "\n### 144.6" not in text, "Subsection 144.6 is already in the plan"
    start = text.index("\n### 144.5 Every case settled: the pop-up as it will be built\n")
    nxt = text.find("\n## 145.", start)
    block = "\n" + subsection() + "\n"
    if nxt < 0:
        return text.rstrip("\n") + "\n" + block
    return text[:nxt].rstrip("\n") + "\n" + block + text[nxt:]


ROW = (
    "| `fra_nyquist/commit_fra_nyquist_impedance.py` | Plan Section 144.6: the pop-up for the Impedance page's result "
    "too, as a module of its own (what carries over, what differs, the cost, the cases), this row, and the commit "
    "through a temporary index. `--preview OUT.md` writes the subsection alone. | Historical |"
)


def edit_readme(text):
    assert "fra_nyquist/commit_fra_nyquist_impedance.py" not in text
    anchor = "| `fra_nyquist/commit_fra_nyquist_settled.py` |"
    i = text.index(anchor)
    j = text.index("\n", i)
    return text[:j + 1] + ROW + "\n" + text[j + 1:]


SHARED = {
    "notes/framework/framework_plan.md": edit_plan,
    "notes/framework/scripts_archive/README.md": edit_readme,
}
MESSAGE = (
    "Plan Section 144.6: the Nyquist pop-up for the Impedance page's result too, as the user asked. The page's "
    "Complex plane panel draws Im Z against Re Z for its one sweep, its axes ranged apart, without the uncorrected "
    "impedance or the T/S fit. The pop-up's view, marks, colours and readout carry over; the page has no history, "
    "ohms with prefixes, no critical point, and electrochemistry's -Im Z convention differs. Built as a module of "
    "its own (nyquist_popup.js) with one accessor per page, the Impedance page costs a button, about 40 lines and "
    "its checks. Two cases: what to build, and the impedance's imaginary axis"
)


def git(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def content(path):
    return open(path, "rb").read().replace(b"\r\n", b"\n")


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
    meant = {SELF: content(SELF)}
    for path, edit in SHARED.items():
        meant[path] = edit(git("show", f"{head}:{path}").decode("utf-8")).encode("utf-8")
    fd, index = tempfile.mkstemp(prefix="fra-nyquist-impedance-index-")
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
        print(f"{path}: the working file equals the committed version: {content(path) == meant[path]}")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--preview":
        Path(sys.argv[2]).write_text(subsection() + "\n", encoding="utf-8", newline="\n")
        print("preview written")
    else:
        main()
