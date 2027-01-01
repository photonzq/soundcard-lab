"""Figures of the plan's section on building and checking the program with GitHub's hosted runners (framework_plan.md,
Section 184): one flow diagram for each way the section weighs.
  framework_ci_checks: way (a), every push to main built and checked on Windows and Linux with build.ps1 -RunChecks and
      build.sh --run-checks (good: the scripts as they stand; the checks that need a sound card stay manual).
  framework_ci_packages: way (b), the two packages built from nothing on each version tag, their archives checked without
      the launcher's runs and attached to a release (good; the launcher's runs need an audio device).
  framework_ci_android: way (c), the APK built on a Linux runner with the NDK installed in the job and the signing key
      from a repository secret (limited: only with the user's key stored as a secret).
  framework_ci_arm: way (d), the Linux build and its checks on an ARM runner, where the NEON kinds run (good; it checks
      Linux on ARM, not the phone's Android build).
  framework_ci_selfhosted: way (e), the live checks on the Linux test computer as a self-hosted runner, started by hand
      (limited: a self-hosted runner on a public repository needs its triggers locked down).
Diagrams with flow_style.py (its layout check must pass); no numbers in the diagrams. The PNGs go into figures/, the
PDFs into the git-ignored research_records/github_ci/local/ (only the PNG a note embeds is kept in git).
Run:  python fig_ci_designs.py [figure name ...]   (all of them without a name)
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # flow_style.py, in the archive's top folder
import flow_style  # noqa: E402
from flow_style import COLORS, Diagram, _tint  # noqa: E402

FIG = HERE.parent.parent / "figures"
LOCAL = HERE.parent.parent / "research_records" / "github_ci" / "local"

flow_style.ROLES.clear()
flow_style.ROLES.update({
    "data": ("Commits, archives or logs", COLORS["grey_accent"], _tint(COLORS["grey_accent"], 0.86), "-"),
    "job": ("Job on a GitHub-hosted runner", COLORS["primary"], _tint(COLORS["primary"], 0.88), "-"),
    "script": ("The repository's script as it stands", COLORS["cool_accent"], _tint(COLORS["cool_accent"], 0.86), "-"),
    "new": ("To be added for the way", COLORS["purple_accent"], _tint(COLORS["purple_accent"], 0.88), "-"),
    "own": ("The user's own computer", COLORS["brown_accent"], _tint(COLORS["brown_accent"], 0.86), "-"),
    "limit": ("Where the way is limited", COLORS["warm_accent"], _tint(COLORS["warm_accent"], 0.88), "--"),
})
flow_style.LINES["data"] = ("What a step hands on",) + flow_style.LINES["data"][1:]
flow_style.LINES["control"] = ("Uses, or what limits the way",) + flow_style.LINES["control"][1:]

CELL_W, CELL_H, GAP_X, GAP_Y = 1.08, 0.86, 0.34, 0.46
WIDE = 2 * CELL_W + GAP_X
LEFT_COL = (CELL_W / 2) / WIDE
RIGHT_COL = (CELL_W + GAP_X + CELL_W / 2) / WIDE


def grid(legend_rows):
    """The diagrams' common grid, with as many legend rows as the legend's two columns need."""
    return dict(cell_w=CELL_W, cell_h=CELL_H, gap_x=GAP_X, gap_y=GAP_Y, legend_rows=legend_rows, legend_ncol=2,
                top_extra=0.06)


def checks():
    d = Diagram(cols=4, rows=2, verdict="Good: every push built and checked on both systems by the scripts as they "
                "stand; no sound card there", verdict_kind="good", **grid(3))
    d.block("push", 0, 0, "Commit", ["pushed to", "main"], role="data")
    d.block("win", 1, 0, "Windows job", ["build.ps1", "-RunChecks"], role="job")
    d.block("lin", 1, 1, "Linux job", ["build.sh", "--run-checks"], role="job")
    d.block("logs", 2, 0, "Logs", ["build-info.txt and", "the checks' output", "kept"], role="data")
    d.block("mark", 3, 0, "Result", ["a failed build", "or check marks", "the commit"], role="data")
    d.block("cache", 2, 1, "Library caches", ["each system's", "libraries, kept", "between runs"], role="new")
    d.block("live", 3, 1, "No sound card", ["live checks", "stay a manual", "step"], role="limit")
    d.link("push", "win", sa="r", sb="l")
    d.link("push", "lin", sa="b", sb="l")
    d.link("win", "logs", sa="r", sb="l")
    d.link("lin", "logs", sa="t", sb="b", fa=0.75, fb=0.25)
    d.link("logs", "mark", sa="r", sb="l")
    d.link("cache", "lin", sa="l", sb="r", kind="control")
    d.link("mark", "live", sa="b", sb="t", kind="control")
    return d


def packages():
    d = Diagram(cols=5, rows=2, verdict="Good: both archives built from nothing on each tag and attached to a release; "
                "the launcher's runs stay manual", verdict_kind="good", **grid(4))
    d.block("tag", 0, 0, "Version tag", ["pushed"], role="data")
    d.block("win", 1, 0, "Windows job", ["the package", "script"], role="job")
    d.block("lin", 1, 1, "Linux job", ["the package", "script"], role="job")
    d.block("check", 2, 0, "Archive check", ["layout, licences", "and version, no", "launcher run"], role="new")
    d.block("rel", 3, 0, "Release", ["both archives", "attached"], role="data")
    d.block("dbg", 4, 0, "Debug files", ["kept as", "artifacts"], role="data")
    d.block("runs", 3, 1, "Launcher runs", ["the package check's", "starts need an", "audio device"],
            role="limit", colspan=2)
    d.link("tag", "win", sa="r", sb="l")
    d.link("tag", "lin", sa="b", sb="l")
    d.link("win", "check", sa="r", sb="l")
    d.link("lin", "check", sa="r", sb="b")
    d.link("check", "rel", sa="r", sb="l")
    d.link("rel", "dbg", sa="r", sb="l")
    d.link("rel", "runs", sa="b", sb="t", fb=LEFT_COL, kind="control")
    return d


def android():
    d = Diagram(cols=5, rows=2, verdict="Limited: the APK builds as on the Linux test computer, but only with the "
                "user's signing key as a secret", verdict_kind="limited", **grid(4))
    d.block("tag", 0, 0, "Version tag", ["pushed"], role="data")
    d.block("job", 1, 0, "Android job", ["NDK, SDK and", "JDK installed", "in the job"], role="job")
    d.block("apk", 2, 0, "APK build", ["build_apk.sh", "--build", "--release"], role="script")
    d.block("rel", 3, 0, "Release", ["the APK", "attached"], role="data")
    d.block("sym", 4, 0, "Symbols", ["kept as", "artifacts"], role="data")
    d.block("key", 2, 1, "Signing key", ["a repository", "secret"], role="new")
    d.block("same", 3, 1, "The user's key", ["without it an APK", "cannot update", "the installed app"],
            role="limit", colspan=2)
    d.link("tag", "job", sa="r", sb="l")
    d.link("job", "apk", sa="r", sb="l")
    d.link("apk", "rel", sa="r", sb="l")
    d.link("rel", "sym", sa="r", sb="l")
    d.link("key", "apk", sa="t", sb="b", kind="control")
    d.link("key", "same", sa="r", sb="l", kind="control")
    return d


def arm():
    d = Diagram(cols=4, rows=2, verdict="Good: the NEON code runs on an ARM processor at every push; Linux on ARM, "
                "not the phone's build", verdict_kind="good", **grid(4))
    d.block("push", 0, 0, "Commit", ["pushed to", "main"], role="data")
    d.block("job", 1, 0, "ARM Linux job", ["build.sh", "--run-checks"], role="job")
    d.block("neon", 2, 0, "NEON kinds", ["every kind", "against the", "plain code"], role="script")
    d.block("logs", 3, 0, "Logs", ["kept as", "artifacts"], role="data")
    d.block("libs", 1, 1, "ARM libraries", ["FFTW with NEON", "from the library", "script"], role="script")
    d.block("notand", 2, 1, "Not Android", ["glibc Linux, not", "the phone's", "Android build"], role="limit",
            colspan=2)
    d.link("push", "job", sa="r", sb="l")
    d.link("job", "neon", sa="r", sb="l")
    d.link("neon", "logs", sa="r", sb="l")
    d.link("libs", "job", sa="t", sb="b", kind="control")
    d.link("neon", "notand", sa="b", sb="t", fb=LEFT_COL, kind="control")
    return d


def selfhosted():
    d = Diagram(cols=4, rows=2, verdict="Limited: the live checks on the real sound card, with the runner's triggers "
                "locked down", verdict_kind="limited", **grid(4))
    d.block("start", 0, 0, "Manual start", ["a run asked", "for by hand"], role="data")
    d.block("box", 1, 0, "Test computer", ["a self-hosted", "runner"], role="own")
    d.block("suite", 2, 0, "Live suite", ["the live checks", "over the", "loopback"], role="script")
    d.block("res", 3, 0, "Results", ["logs kept as", "artifacts"], role="data")
    d.block("card", 2, 1, "Sound card", ["the interface", "and its cable"], role="own")
    d.block("risk", 0, 1, "Public repository", ["code from others", "must never run", "on the computer"],
            role="limit", colspan=2)
    d.link("start", "box", sa="r", sb="l")
    d.link("box", "suite", sa="r", sb="l")
    d.link("suite", "res", sa="r", sb="l")
    d.link("suite", "card", sa="b", sb="t", kind="control")
    d.link("box", "risk", sa="b", sb="t", fb=RIGHT_COL, kind="control")
    return d


FIGURES = {"framework_ci_checks": checks, "framework_ci_packages": packages, "framework_ci_android": android,
           "framework_ci_arm": arm, "framework_ci_selfhosted": selfhosted}

if __name__ == "__main__":
    names = sys.argv[1:] or list(FIGURES)
    LOCAL.mkdir(parents=True, exist_ok=True)
    for name in names:
        print(name)
        FIGURES[name]().save(FIG / name)
        pdf = FIG / f"{name}.pdf"
        if pdf.exists():
            pdf.replace(LOCAL / pdf.name)
