"""Puts plan Section 163 (a Bluetooth audio device under Windows) into the repository's shared files:

  framework_plan.md   Section 163 (section163.md beside this script) appended after the last section; the references
                      [W26] to [W30] after [W25] and [M23] after [M22] (references_section163.md); [L10] widened with
                      FlexASIO's note on latency over Bluetooth.
  .gitignore          the figures' local PDF folder, research_records/bluetooth/local/.
  scripts_archive/README.md   the rows of this folder's scripts.

Every anchor must occur exactly once and nothing of it may exist yet, or nothing is written. The working files keep
their line endings. With --stage the same changes are applied to HEAD's blobs, which are staged in their place, so
that another session's uncommitted changes in these files stay out of the commit; the script then says whether each
working file equals HEAD with these changes.

    python insert_section163.py [--stage]"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FW = HERE.parents[1]
REPO = FW.parents[1]
PLAN = FW / "framework_plan.md"
GITIGNORE = REPO / ".gitignore"
README = HERE.parent / "README.md"


def read(name):
    return (HERE / name).read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n")


SECTION = read("section163.md")
REFS = read("references_section163.md").split("\n- [M23]")
W_REFS = REFS[0]
M_REFS = "- [M23]" + REFS[1]

W25_END = ("  https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-waitforsingleobject\n"
           "- [P1] ")
M22_END = "  https://www.baudline.com/manual/piano_keys.html\n- [H1] "
L10_OLD = ("- [L10] E. Dechamps, FlexASIO: README (universal ASIO drivers; ASIO4ALL and ASIO2KS on kernel streaming, "
           "ASIO2WASAPI on\n"
           "  WASAPI's exclusive mode, FlexASIO on PortAudio) and FAQ (\"Why am I getting glitches\": scheduling is "
           "tighter with\n"
           "  input and output than with either alone, even on one device). https://github.com/dechamps/FlexASIO\n")
L10_NEW = ("- [L10] E. Dechamps, FlexASIO: README (universal ASIO drivers; ASIO4ALL and ASIO2KS on kernel streaming, "
           "ASIO2WASAPI on\n"
           "  WASAPI's exclusive mode, FlexASIO on PortAudio) and FAQ (\"Why am I getting glitches\": scheduling is "
           "tighter with\n"
           "  input and output than with either alone, even on one device; \"How reliable are the latency numbers "
           "reported by\n"
           "  FlexASIO?\": the reported latency usually leaves out the hardware below, so over Bluetooth it leaves out "
           "the Bluetooth\n"
           "  stack and is far too low). https://github.com/dechamps/FlexASIO\n")
IGNORE_LINE = "notes/framework/research_records/bluetooth/local/\n"
README_BLOCK = (
    "\n## A Bluetooth audio device under Windows (`bluetooth/`, plan Section 163)\n\n"
    "| Script | What it does | Output |\n"
    "|---|---|---|\n"
    "| `bluetooth/fig_bluetooth.py` | Figures 481 to 486: the band each documented Bluetooth format carries (Table "
    "385), the paths by A2DP, by HFP when the device's microphone is opened and by LE Audio, what each measurement "
    "gives (Table 386), and case 2's mark for Bluetooth endpoints; the diagrams with `flow_style.py`, whose layout "
    "check must pass; the PDFs go to `../research_records/bluetooth/local/`; `--preview DIR` writes quarter-size "
    "copies. | Current |\n"
    "| `bluetooth/section163.md` | The text of plan Section 163, as `insert_section163.py` puts it into the plan. | "
    "Historical |\n"
    "| `bluetooth/references_section163.md` | The plan's reference entries [W26] to [W30] and [M23], as inserted. | "
    "Historical |\n"
    "| `bluetooth/insert_section163.py` | Appends Section 163 to the plan, inserts [W26] to [W30] after [W25] and "
    "[M23] after [M22], widens [L10] with FlexASIO's note on latency over Bluetooth, adds the figures' local PDF "
    "folder to `.gitignore` and these rows here; `--stage` stages the three files as HEAD's blobs with these changes. "
    "| Historical |\n")


def plan_changed(t):
    if "\n## 163. " in t or "[W26]" in t or "[M23]" in t:
        sys.exit("framework_plan.md: Section 163, [W26] or [M23] exists already: nothing written")
    for name, anchor in (("[W25]'s end", W25_END), ("[M22]'s end", M22_END), ("[L10]", L10_OLD)):
        if t.count(anchor) != 1:
            sys.exit(f"framework_plan.md: {name} occurs {t.count(anchor)} times: nothing written")
    t = t.replace(W25_END, W25_END[:-len("- [P1] ")] + W_REFS + "\n- [P1] ")
    t = t.replace(M22_END, M22_END[:-len("- [H1] ")] + M_REFS + "\n- [H1] ")
    t = t.replace(L10_OLD, L10_NEW)
    return t.rstrip("\n") + "\n\n" + SECTION + "\n"


def gitignore_changed(t):
    if IGNORE_LINE in t:
        sys.exit(".gitignore: the line exists already: nothing written")
    return t.rstrip("\n") + "\n" + IGNORE_LINE


def readme_changed(t):
    if "`bluetooth/section163.md`" in t:
        sys.exit("README.md: the rows exist already: nothing written")
    return t.rstrip("\n") + "\n" + README_BLOCK


FILES = [(PLAN, plan_changed), (GITIGNORE, gitignore_changed), (README, readme_changed)]


def git(*args, data=None):
    return subprocess.run(["git", "--no-optional-locks", *args], cwd=REPO, input=data, capture_output=True,
                          check=True).stdout


def main():
    out = []
    for path, change in FILES:
        raw = path.read_bytes()
        nl = "\r\n" if b"\r\n" in raw else "\n"
        out.append((path, nl, change(raw.decode("utf-8").replace("\r\n", "\n"))))
    for path, nl, text in out:
        path.write_bytes(text.replace("\n", nl).encode("utf-8"))
        print("written:", path.relative_to(REPO).as_posix())
    if "--stage" in sys.argv[1:]:
        for (path, change), (_, _, work) in zip(FILES, out):
            rel = path.relative_to(REPO).as_posix()
            staged = change(git("show", f"HEAD:{rel}").decode("utf-8"))
            sha = git("hash-object", "-w", "--no-filters", "--stdin", data=staged.encode("utf-8")).decode().strip()
            subprocess.run(["git", "update-index", "--cacheinfo", f"100644,{sha},{rel}"], cwd=REPO, check=True)
            same = "equals" if staged == work else "differs from (another session's changes stay unstaged)"
            print(f"staged {rel} as {sha[:12]}; the working file {same} HEAD with these changes")


if __name__ == "__main__":
    main()
