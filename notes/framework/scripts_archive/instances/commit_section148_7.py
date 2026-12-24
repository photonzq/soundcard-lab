"""Plan Section 148.7: the user's choices for several copies on one computer (1c, 2a, 3a, 4b), after Section 148.6;
this script's row in the archive README; and the commit through a temporary index (main's tree with these paths alone
replaced), as commit_section148.py does.

Run from the repository's root:  python notes/framework/scripts_archive/instances/commit_section148_7.py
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

A = "notes/framework/scripts_archive/instances/"

H7 = "### 148.7 The user's choices: a launcher's engine is never shared, the port searched, the logs apart by instance"

S7 = "The user chose 1c, 2a, 3a and 4b of Section 148.5:"

ITEMS7 = [
    "**1c, a new instance when the running engine came from a launcher.** A launcher still uses an engine started by "
    "hand, as `start.ps1` and the checks start one, and starts a new instance when the engine that runs was started "
    "by another launcher. The mark can be read rather than written: a launcher's engine is its child, and it does not "
    "outlive its launcher (the parent-death signal on Linux, the job object on Windows; `launcher/launcher.cpp`, lines "
    "13–18), so an engine whose parent process is a running `soundcardlab` was started by a launcher, and any other "
    "was started by hand. The launcher would read the parent from `/proc/PID/stat` and its program from "
    "`/proc/PPID/exe` on Linux, and from the system's snapshot of processes on Windows. The directory's layout then "
    "stays as it is; the other way, a field that the engine writes into its entry, would raise the directory's layout "
    "version and change every reader of it. Two launchers started after one engine started by hand both use it, as "
    "today.",
    "**2a, the port searched from 8765 for every instance,** up to `--port-tries` ports, 16 by default; the launcher's "
    "Page line names the port taken.",
    "**3a, a subfolder for each instance from $k = 2$:** `lockin_history/2/` and `meters_log/2/`, and so on; instance "
    "1 keeps today's folders.",
    "**4b, nothing new on the page:** the address tells the instances apart, and the gateway's console and the "
    "launcher's lines name the instance.",
]

S7B = (
    "The launcher then goes through $k = 1, 2, \\ldots$ up to the limit and reads instance $k$'s directory. A live "
    "engine started by hand is used: the launcher starts only a gateway for instance $k$. A live engine started by a "
    "launcher sends it on to the next $k$. A directory that names no live engine gives instance $k$ a new engine and "
    "gateway. With every instance taken by a launcher's engine, it ends with a line that says so and starts nothing."
)


def subsection():
    return "\n\n".join([H7, S7, bullets(ITEMS7), wrap(S7B)])


def edit_plan(text):
    assert "\n### 148.7 " not in text, "Section 148.7 is already in the plan"
    assert "\n### 148.6 " in text, "Section 148.6 is not in the plan"
    assert "\n## 149. " not in text, "Section 149 follows 148 already"
    return text.rstrip("\n") + "\n\n" + subsection() + "\n"


ROW = ("| `instances/commit_section148_7.py` | Plan Section 148.7 (the user's choices 1c, 2a, 3a, 4b) after Section "
       "148.6, this row and the commit through a temporary index. `--preview OUT.md` writes the subsection alone. | "
       "Historical |\n")


def edit_readme(text):
    anchor = "| `instances/commit_section148.py` |"
    assert anchor in text and "`instances/commit_section148_7.py`" not in text
    start = text.index(anchor)
    end = text.index("\n", start) + 1
    return text[:end] + ROW + text[end:]


SHARED = {
    "notes/framework/framework_plan.md": edit_plan,
    "notes/framework/scripts_archive/README.md": edit_readme,
}
OWN = [A + "commit_section148_7.py"]
MESSAGE = (
    "Plan Section 148.7: the user's choices for several copies on one computer. 1c: a launcher uses an engine started "
    "by hand and starts a new instance when the running engine came from another launcher, the mark read from the "
    "engine's parent process, so that the directory's layout stays; 2a: the port searched from 8765 for every "
    "instance, up to --port-tries (16); 3a: the lock-in's history and the Meters log in a subfolder for each instance "
    "from k = 2; 4b: nothing new on the page"
)


def git(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def content(path):
    raw = open(path, "rb").read()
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
        Path(sys.argv[2]).write_text(subsection() + "\n", encoding="utf-8", newline="\n")
        print("preview written")
    else:
        main()
