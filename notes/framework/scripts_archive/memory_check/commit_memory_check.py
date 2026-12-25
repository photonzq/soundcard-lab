"""BUILDING.md's section on a build with debug symbols and heaptrack, with the scripts of the memory check on the Linux
test computer in scripts_archive/memory_check/ and their rows in scripts_archive/README.md. BUILDING.md and the README
are built from HEAD's text with these edits alone (the section taken from the working BUILDING.md, between its heading
and the next); the scripts are taken from their working files. Committed through a private index, every committed blob
checked, and the shared index given the new blobs for these paths alone. The identity is the repository's own.

  prepare     writes the tree on HEAD and prints it with the diff's files
  finish T    commits tree T on the HEAD it was built from and moves main only from that HEAD

Run from the repository root.
"""
import os
import pathlib
import subprocess
import sys
import tempfile

BUILDING = "BUILDING.md"
README = "notes/framework/scripts_archive/README.md"
AL = "notes/framework/scripts_archive/memory_check/"
FILES = [AL + n for n in ("linux_heaptrack_build.sh", "linux_heaptrack_run.sh", "linux_mem_sampler.sh",
                          "commit_memory_check.py")]
HEADING = "## A build with debug symbols, and heaptrack to look for memory leaks"
NEXT = "## Notes for a build server"
ROWS = """
## Memory over time and heaptrack on the Linux test computer (`memory_check/`; BUILDING.md, "A build with debug symbols, and heaptrack to look for memory leaks")

| Script | Purpose | Output |
|---|---|---|
| `memory_check/linux_heaptrack_build.sh` | The engine and the gateway of an exported tree built with debug symbols: `build.sh` with the release preset and `-g` through `CFLAGS` and `CXXFLAGS`, with `HOME` pointed at a scratch folder so that the preset build folders are the run's own. Argument: the work folder, holding the export in `src/`. | `<work>/home/soundcard-{engine,gateway}-build/linux-release`, `<work>/logs/build.log` and `build.status` |
| `memory_check/linux_heaptrack_run.sh` | The engine, then the gateway under heaptrack, started as the launcher starts them (port 8765, every interface), detached, with the user's real home folder, and `linux_mem_sampler.sh` beside them; refuses while an engine or a gateway runs. Arguments: the work folder and the log folder. | `<log>/gateway.zst` (heaptrack's file, complete once the gateway ends normally), `engine.log`, `gateway.log`, `pids.txt`, `samples.txt` |
| `memory_check/linux_mem_sampler.sh` | Once a minute from `/proc`, for the engine and the gateway: the heap, the shared and private memory, the threads, the descriptors, the mappings (with the engine's deleted segments still mapped) and the CPU used; the gateway's connections by state and the segments in `/dev/shm`. First run from main 0aad79fd, logs in `~/scm-work/logs/heaptrack-0aad79f` there. | One line per minute in the file named |
| `memory_check/commit_memory_check.py` | BUILDING.md's section and these rows committed through a private index from HEAD's text. Arguments: `prepare`, `finish T`. Run from the repository's root. | Historical |
"""
MSG = ("BUILDING.md: a build with debug symbols and heaptrack to look for memory leaks, on Linux. The packages' "
       "programs are stripped, so build.sh with the release preset and -g through CFLAGS and CXXFLAGS, with HOME "
       "pointed at a folder of its own (and --deps from the real one) so that the usual builds stay as they are; "
       "heaptrack from the distribution; the engine started first and the gateway under heaptrack as the launcher "
       "starts them; a normal stop so that heaptrack completes its file (-o NAME gives NAME.zst in heaptrack 1.5.0); "
       "heaptrack_print --print-leaks to read it, and how a leak differs from memory freed only at exit; and a "
       "sampler of /proc for following memory without a profiler. The scripts of the first run on the Linux test "
       "computer are in notes/framework/scripts_archive/memory_check\n")
STATE = pathlib.Path(".git") / "memory_check_head"


def git(*args, data=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], input=data, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args[:3])} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout


def lf(b):
    if b"\0" in b:
        raise SystemExit("a NUL byte: the file was read stale")
    return b.replace(b"\r\n", b"\n")


def section():
    text = lf(pathlib.Path(BUILDING).read_bytes()).decode("utf-8")
    a = text.find("\n" + HEADING + "\n")
    b = text.find("\n" + NEXT + "\n")
    if a < 0 or b < a:
        raise SystemExit("the working BUILDING.md has no such section before the build server's")
    return text[a + 1:b].rstrip("\n") + "\n"


def edit_building(text):
    if HEADING in text:
        raise SystemExit("BUILDING.md already has the section")
    at = text.find("\n" + NEXT + "\n")
    if at < 0:
        raise SystemExit("BUILDING.md has no build server's section")
    return text[:at + 1] + section() + "\n" + text[at + 1:]


def edit_readme(text):
    if "`memory_check/linux_mem_sampler.sh`" in text:
        raise SystemExit("the README already has these rows")
    return text.rstrip("\n") + "\n" + ROWS


EDITS = {BUILDING: edit_building, README: edit_readme}


def wanted(head):
    head_text = lambda p: git("cat-file", "-p", f"{head}:{p}").decode("utf-8")
    want = {path: edit(head_text(path)).encode("utf-8") for path, edit in EDITS.items()}
    for path in FILES:
        want[path] = lf(pathlib.Path(path).read_bytes())
    return want


def blob(data):
    return git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()


def prepare():
    head = git("rev-parse", "HEAD").decode().strip()
    want = wanted(head)
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(pathlib.Path(tmp) / "index"))
        git("read-tree", head, env=env)
        for path, data in want.items():
            git("update-index", "--add", "--cacheinfo", f"100644,{blob(data)},{path}", env=env)
        tree = git("write-tree", env=env).decode().strip()
    STATE.write_text(head + "\n")
    print("tree", tree, "on", head[:8])
    print(git("diff-tree", "-r", "--stat=120", head, tree).decode())


def finish(tree):
    head = STATE.read_text().strip()
    now = git("rev-parse", "HEAD").decode().strip()
    if now != head:
        raise SystemExit(f"main moved from {head[:8]} to {now[:8]}: prepare again")
    new = git("commit-tree", tree, "-p", head, "-F", "-", data=MSG.encode()).decode().strip()
    git("update-ref", "refs/heads/main", new, head)
    STATE.unlink()
    for path, data in wanted(head).items():
        if git("cat-file", "-p", f"{new}:{path}") != data:
            raise SystemExit(f"committed blob of {path} differs from its text")
        git("update-index", "--add", "--cacheinfo", f"100644,{blob(data)},{path}")
    print("commit", new[:8])


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "prepare":
        prepare()
    elif len(sys.argv) == 3 and sys.argv[1] == "finish":
        finish(sys.argv[2])
    else:
        raise SystemExit(__doc__)
