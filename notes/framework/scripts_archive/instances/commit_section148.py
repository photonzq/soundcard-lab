"""Plan Section 148 (design, nothing built): several copies of the program on one computer, the gateway's port searched
upward from 8765 and an engine for each copy (Table 350, Figures 433 and 434); this folder's rows in the archive
README; the ignore line of its local folder; and the commit through a temporary index (main's tree with these paths
alone replaced).

The plan, the README and .gitignore are main's versions with these edits, applied to the working files right before
the commit; the scripts and the figures, this work's own files, go in as they are (the figures as their bytes). Then
main moves with its old value as a guard, the real index of these paths is reset to it, and every committed blob is
compared with what was meant.

Run from the repository's root:  python notes/framework/scripts_archive/instances/commit_section148.py
                                  (--preview OUT.md writes the section alone)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "pz_fit"))
from notes_pzfit_auto import bullets, wrap  # noqa: E402

A = "notes/framework/scripts_archive/instances/"
F = "notes/framework/figures/"

HEAD = ("## 148. Several copies on one computer: the gateway's port searched upward, and an engine for each copy "
        "(design)")

INTRO = (
    "The user asked: \"one issue is the possibility of running >1 instances on machines with more than 1 interface or "
    "in shared mode, currently it fails when cannot bind to 8765, but it shall retry with probably incrementing +1, "
    "till a prescribed upper limit (default to 16)\". A second copy of the program ends today when its gateway cannot "
    "take port 8765 (Section 38.10). This section first reads what a second copy shares with the first, since a free "
    "port alone does not give a second instrument (Sections 148.1 and 148.2, Figure 433, Table 350); it then sets out "
    "the port search (Section 148.3), an engine for each copy (Section 148.4, Figure 434) and the cases for the user "
    "(Section 148.5). Nothing is built."
)

H1 = "### 148.1 A free port alone gives a second page for the first copy's engine"

S1 = "Three facts from the code decide what a second copy does:"

ITEMS1 = [
    "**The launcher uses an engine that runs.** `running_engine` (`launcher/launcher.cpp`, lines 160–172) opens the "
    "engine's directory mapping, and an engine named there that still runs is used and left running; the launcher then "
    "starts only a gateway (lines 345–349 on Windows and 602–604 on Linux; Section 38.2).",
    "**The directory has one name for each user, and one entry.** It is `/scm-<uid>-engine` on Linux and "
    "`Local\\scm-engine` on Windows (`engine/src/engine_dir.cpp`, lines 14–18, with the prefixes of "
    "`platform_posix.cpp`, lines 19–23, and `platform_win.cpp`, line 26), and it holds one engine's entry "
    "(`engine_dir.h`, lines 15–23). An engine started beside a running one would write its entry over the first's and, "
    "when it stopped, withdraw that entry, which then names it (`engine_dir.cpp`, lines 49–61), leaving the first "
    "engine unnamed.",
    "**Every client finds the engine there.** The gateway attaches to the engine that the directory names "
    "(`gateway/src/engine_link.cpp`, line 22), and so do the Python client (`frontend/scm_client/engine.py`, line 15) "
    "and the live checks.",
]

S1B = (
    "So a port search alone would give the second launcher a gateway on 8766 that attaches to the first copy's engine "
    "(Figure 433). Two pages would drive one instrument, each gateway with its own state for the generator and the "
    "measurements, and each page's settings would overwrite the other's in that engine. A port search alone still "
    "helps when an unrelated program holds 8765, but it does not give a second instrument."
)

FIG433 = ("![Figure 433](figures/framework_instances_port_only.png)\n\n"
          + wrap("*Figure 433. A port search alone: the second launcher finds the first copy's engine through the one "
                 "directory and starts only a gateway, whose page on 8766 drives the same engine as the first page. "
                 "Drawing: `scripts_archive/instances/fig_instances.py`.*"))

H2 = "### 148.2 What two copies would share, and two logs that would delete each other's files"

S2 = (
    "Table 350 lists what a copy uses that another copy could use too. The port and the engine's directory stop a "
    "second instrument (Sections 148.3 and 148.4). Two subfolders of the data folder would do harm: the lock-in's "
    "history on disk and the Meters log each delete every segment file of their kind in their folder when they first "
    "write there (`remove_leftovers` in `gateway/src/lockin_disk.cpp`, lines 106–118, and in `meters_log.cpp`, lines "
    "117–129; Section 147.8), whichever copy wrote it, so that a second copy's first write would remove the first "
    "copy's segments. On Linux a removed file that the first copy still holds open loses its name, and what is written "
    "to it after that is gone once the file is closed; on Windows the removal of a file that another process holds "
    "open was not tried. The rest is separate already or shared on purpose."
)

TABLE350_CAPTION = wrap(
    "*Table 350. What two copies of the program on one computer use in common today, and what each copy would need "
    "for several instruments.*")

TABLE350 = "\n".join([
    "| What | Where | Two copies today | For several instruments |",
    "|---|---|---|---|",
    "| The gateway's port | `--port`, 8765 by default (`launcher/launcher.cpp`, line 69) | the second gateway ends "
    "(Section 38.10) | searched upward (Section 148.3) |",
    "| The engine's directory | `engine/src/engine_dir.cpp`, lines 14–18 | one entry; the second launcher uses the "
    "first engine | one for each instance (Section 148.4) |",
    "| The engine's control, command, results and stream mappings | names fresh for every run (`engine_dir.h`, lines "
    "1–2) | separate | nothing |",
    "| The sound card | the engine's input and output | in exclusive mode the second engine cannot open it and says so "
    "(on Linux the message of `engine/src/alsa_stream.cpp`, line 100) | nothing: another card, or shared mode |",
    "| Snapshots, presets, calibrations, impedance sets | the data folder, `~/soundcard-recordings` by default "
    "(`gateway/src/record_files.cpp`, lines 731 and 820) | shared | shared on purpose: a preset or a calibration "
    "serves every copy |",
    "| The lock-in's history and the Meters log | the data folder's `lockin_history` and `meters_log` "
    "(`lockin_disk.cpp`, line 230; `meters_log.cpp`, line 405) | a second copy's first write removes the first "
    "copy's segments | kept apart by instance (case 3) |",
    "| The FFT wisdom file | `fftw-wisdom.txt` in the user's cache folder (`engine/src/fft.cpp`, lines 124–138) | "
    "read by both; written by `fft_wisdom` at a package's first start | nothing (two first starts at the same moment "
    "were not looked at) |",
    "| The mDNS name | \"soundcardlab on HOST\" | the second renamed by Avahi or the DNS Client "
    "(`gateway/src/announce_linux.cpp`, lines 101 and 131; `announce_win.cpp`, lines 112–117) | the port announced "
    "is the one taken |",
    "| The pages' settings kept by the browser | kept for each origin, which includes the port | separate for each "
    "port | a copy finds its settings only on the port it had before |",
    "| The Python client and the live checks | the directory's fixed name (`frontend/scm_client/engine.py`, line 15) "
    "| they find the engine the directory names | instance 1 keeps the name; an instance option where it is "
    "needed |",
])

H3 = "### 148.3 The gateway's port searched upward from the one asked for"

S3A = (
    "The gateway would try the port it is given and, when CivetWeb cannot bind it because it is in use, the next one, "
    "up to a number of ports in all set by a new option, `--port-tries N`, 16 by default; 1 keeps today's behaviour. "
    "It would take the first port it binds and print the ports it found taken and the one it took. CivetWeb's message "
    "carries the system's error number (Section 38.10), 10048 on Windows and 98 on Linux for a port in use; a refusal "
    "for another reason, such as an address this computer does not have or IPv6 switched off "
    "(`gateway/src/server.cpp`, lines 1061–1073 and 1146–1152), would end the gateway as today, since every port "
    "would fail in the same way. With `--local-only` and `--ipv6` CivetWeb listens on two addresses with one port "
    "(`gateway/src/listen_address.h`, lines 35–44), and a port would count as free only when both bind. With every "
    "port of the range taken, the gateway would end with a line that names "
    "the range and `--port` as the way out, and the launcher would stop the engine it started, as in Section 38.10."
)

S3B = (
    "The launcher would hand the gateway the first port and the limit, and then find the port its own gateway took "
    "with the test it already makes, `port_listener_owned_by` (`launcher/port_owner.h`; Section 38.10), run over the "
    "range, so that it names and opens the right page without a new channel between the two programs. The mDNS "
    "announcement would carry the port taken. The Python tools keep their `--url`."
)

H4 = "### 148.4 An engine and a directory for each instance"

S4 = (
    "Each copy would be an instance with a number $k$ from 1 to the same limit. The engine and the gateway would take "
    "`--instance k`. The directory's name would stay `<prefix>-engine` for $k = 1$ and become `<prefix>-engine-k` "
    "from $k = 2$, so that every tool that finds the engine today still finds instance 1 (Figure 434). The launcher "
    "would take the first $k$ whose directory names no live engine, by the test `running_engine` makes today, and "
    "hand $k$ to both programs; the engine's other mappings already have names fresh for every run. The gateway's "
    "console and the launcher's Page line would name the instance, and the two logs of Section 148.2 would be kept "
    "apart by instance (case 3)."
)

FIG434 = ("![Figure 434](figures/framework_instances_per_engine.png)\n\n"
          + wrap("*Figure 434. The design: the second launcher takes instance 2, whose engine writes a directory of "
                 "its own and whose gateway, finding 8765 taken, binds 8766; the first copy keeps today's names. "
                 "Drawing: `scripts_archive/instances/fig_instances.py`.*"))

H5 = "### 148.5 The cases for the user"

S5 = (
    "The limit is the user's 16, and `--port-tries` is the option's proposed name. Four choices remain, each set out "
    "with what follows from it."
)

CASES = [
    "**A launcher that finds an engine running.** (a) It always starts a new instance, so that each launcher is an "
    "instrument of its own; an engine started by hand, as `start.ps1` and the checks start one, is then never used by "
    "a launcher. (b) It uses the running engine, as today, and starts a new instance only when asked, by a new option "
    "such as `--new-instance`; without it a second launcher still gives a second page for the same engine (Section "
    "148.1), now on the next free port. (c) It starts a new instance when the running engine was started by a "
    "launcher and uses one started by hand, which keeps `start.ps1`'s way and gives each launcher an instrument, at "
    "the cost of a mark in the directory that says which program started the engine.",
    "**The port of instance $k$.** (a) Searched from 8765 for every instance: the first free port, usually "
    "$8765 + k - 1$ but not always, since an unrelated program may hold one, so that the address does not tell the "
    "instance. (b) Tied to the instance, $8765 + k - 1$: the launcher takes the first $k$ whose directory and port are "
    "both free, so that an address names its instance, and a port held by an unrelated program makes its number "
    "skipped.",
    "**Where the two logs go apart.** (a) A subfolder for each instance from $k = 2$ (`lockin_history/2/` and "
    "`meters_log/2/`), instance 1 unchanged. (b) The instance's number in the segment files' names in the same "
    "folders, with `remove_leftovers` removing only its own instance's files.",
    "**What the page shows.** (a) The instance's number in the page's title and header from $k = 2$, so that two tabs "
    "are told apart; (b) nothing new, the address alone telling them apart.",
]

S5B = (
    "Recommendation: 1a, since each launcher is then the instrument the user starts, as both of the user's uses need; "
    "2a, the user's own search from 8765, with the Page line naming the port; 3a, the simplest to find on disk; 4a."
)

H6 = "### 148.6 What else would change"

ITEMS6 = [
    "**Checks.** The package checks' run with the port held (Section 38.10) would expect the next port and its Page "
    "line instead of the end; a new run with the whole range held would expect today's end; a run of two launchers "
    "would expect two engines, two directories and two pages, on Windows and on Linux. The Python client would take "
    "the instance for its directory's name.",
    "**Documents.** interfaces.md, Sections 3 and 27.1 (the directory's name); `BUILDING.md` (lines 120 and "
    "292–298), `engine/README.md` (lines 470–474), `gateway/README.md` (lines 37 and 54), `frontend/README.md` (line "
    "63) and the packages' READMEs, which name 8765 as the port.",
]


def section():
    cases = "\n".join(wrap(f"{n}. {t}", "", "   ") for n, t in enumerate(CASES, 1))
    return "\n\n".join([
        HEAD, wrap(INTRO),
        H1, S1, bullets(ITEMS1), wrap(S1B), FIG433,
        H2, wrap(S2), TABLE350_CAPTION, TABLE350,
        H3, wrap(S3A), wrap(S3B),
        H4, wrap(S4), FIG434,
        H5, wrap(S5), cases, wrap(S5B),
        H6, bullets(ITEMS6),
    ])


def edit_plan(text):
    assert "\n## 148. " not in text, "Section 148 is already in the plan"
    assert "\n### 147.8 " in text, "Section 147.8 is not in the plan"
    assert "\n## 149. " not in text
    return text.rstrip("\n") + "\n\n" + section() + "\n"


README_ROWS = [
    ('`instances/fig_instances.py`',
     "Figures 433 (a port search alone: the second launcher's gateway drives the first copy's engine) and 434 (an "
     "engine and a directory for each instance, the port searched from 8765), with `flow_style.py`'s layout check.",
     'Figures 433 and 434, `framework_instances_port_only.png`, `framework_instances_per_engine.png`'),
    ('`instances/commit_section148.py`',
     "Plan Section 148 appended after Section 147, these rows, the ignore line of the figures' PDFs and the commit "
     "of the scripts and figures through a temporary index. `--preview OUT.md` writes the section alone.",
     'Historical'),
]
README = ("\n## Several copies on one computer (`instances/`, plan Section 148)\n\n"
          "| Script | What it does | Output |\n|---|---|---|\n"
          + "".join(f"| {a} | {b} | {c} |\n" for a, b, c in README_ROWS))


def edit_readme(text):
    assert "`instances/`" not in text
    return text.rstrip("\n") + "\n" + README


IGNORE = "notes/framework/research_records/instances/local/"


def edit_ignore(text):
    assert IGNORE not in text.split("\n")
    return text.rstrip("\n") + "\n" + IGNORE + "\n"


SHARED = {
    "notes/framework/framework_plan.md": edit_plan,
    "notes/framework/scripts_archive/README.md": edit_readme,
    ".gitignore": edit_ignore,
}
OWN = [A + "fig_instances.py", A + "commit_section148.py",
       F + "framework_instances_port_only.png", F + "framework_instances_per_engine.png"]
MESSAGE = (
    "Plan Section 148 (design, nothing built): several copies on one computer, as the user asked: the gateway's port "
    "searched upward from 8765, up to 16 ports, and an engine for each copy. A free port alone would give a second "
    "page for the first copy's engine, since a launcher uses an engine that runs, found through the one directory "
    "mapping of each user (Figure 433); and the lock-in's history and the Meters log of two copies would delete each "
    "other's segment files (Table 350). The design: --port-tries, and --instance k with a directory for each "
    "instance, instance 1 keeping today's names (Figure 434); four cases"
)


def git(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def content(path):
    raw = open(path, "rb").read()
    if path.endswith(".png"):
        return raw
    assert b"\0" not in raw, f"{path}: the working file reads with NUL bytes"
    return raw.replace(b"\r\n", b"\n")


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
    meant = {path: content(path) for path in OWN}
    for path, edit in SHARED.items():
        meant[path] = edit(git("show", f"{head}:{path}").decode("utf-8")).encode("utf-8")
    fd, index = tempfile.mkstemp(prefix="instances-index-")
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
        Path(sys.argv[2]).write_text(section() + "\n", encoding="utf-8", newline="\n")
        print("preview written")
    else:
        main()
