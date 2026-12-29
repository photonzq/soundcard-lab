"""The SI prefixes in the frequency and level fields (plan Section 174; interfaces.md, Sections 9.17 and 39.2),
committed through a temporary index. The shared files (units.js, the pages and the scripts that make marked fields, the
notes, the READMEs) are committed as HEAD's blobs plus this work's changes only: `review` prints each shared file's
changed lines against HEAD and keeps them in a manifest; `commit` finds the same changed lines against the HEAD of
that moment, or stops, so that another session's later edits in the same files are never taken. Contents are read by
Python and handed to git (git reading files on this Drive can see stale bytes), each text in the line endings of its
blob in HEAD (LF for a new file); update-ref is guarded by the old HEAD; the shared index is then reset for the paths
committed, and every committed blob is compared with its working file. Run from the repository's root:

    python commit_si_prefix.py review <manifest.json>
    python commit_si_prefix.py commit <manifest.json> <commit message file>
"""
import difflib
import json
import os
import subprocess
import sys
import tempfile
import time

SHARED = [
    "frontend/web/units.js", "frontend/web/filterblocks.js", "frontend/web/coeffparse.js", "frontend/web/genmod.js",
    "frontend/web/meters.js", "frontend/web/record.js", "frontend/web/fra_fit.js", "frontend/web/calibration.js",
    "frontend/web/index.html", "frontend/web/generator.html", "frontend/web/fra.html", "frontend/web/impedance.html",
    "frontend/web/sweeps.html", "frontend/web/lockin.html", "frontend/web/filters.html",
    "frontend/web/calibration.html", "frontend/web/waterfall.html", "frontend/web/zoomspectrum.html",
    "frontend/web/xy.html", "frontend/web/files.html", "frontend/README.md", "notes/framework/interfaces.md",
    "notes/framework/framework_plan.md", "notes/framework/scripts_archive/README.md",
]
OWN = [
    "frontend/checks/si_prefix_render_check.py", "notes/framework/figures/framework_si_prefix.png",
    "notes/framework/scripts_archive/si_prefix/mark_fields.py",
    "notes/framework/scripts_archive/si_prefix/fig_si_prefix.py",
    "notes/framework/scripts_archive/si_prefix/si_change_probe.py",
    "notes/framework/scripts_archive/si_prefix/si_change_probe2.py",
    "notes/framework/scripts_archive/si_prefix/si_insert_probe.py",
    "notes/framework/scripts_archive/si_prefix/si_filters_probe.py",
    "notes/framework/scripts_archive/si_prefix/commit_si_prefix.py",
]
BINARY = {"notes/framework/figures/framework_si_prefix.png"}


def git(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def lf(b):
    return b.replace(b"\r\n", b"\n")


def changed_lines(base, work):
    """The removed and added lines of work against base, in order, as '-text' and '+text'."""
    a, b = lf(base).decode("utf-8").split("\n"), lf(work).decode("utf-8").split("\n")
    out = []
    for line in difflib.unified_diff(a, b, n=0, lineterm=""):
        if line.startswith(("---", "+++", "@@")):
            continue
        out.append(line)
    return out


def blob_text(path, head):
    """The file as committed in head (None for a new file)."""
    r = subprocess.run(["git", "show", f"{head}:{path}"], capture_output=True)
    return r.stdout if r.returncode == 0 else None


def content(path, base):
    """The working file's bytes as they go into the blob: a text in its HEAD blob's line endings."""
    with open(path, "rb") as f:
        work = f.read()
    if path in BINARY:
        return work
    text = lf(work)
    return text.replace(b"\n", b"\r\n") if base is not None and b"\r\n" in base else text


def review(manifest):
    head = git("rev-parse", "HEAD").decode().strip()
    out = {"head": head, "changes": {}}
    for path in SHARED:
        base = blob_text(path, head)
        with open(path, "rb") as f:
            work = f.read()
        lines = changed_lines(base, work)
        out["changes"][path] = lines
        print(f"=== {path}: {sum(1 for x in lines if x[0] == '+')} added, {sum(1 for x in lines if x[0] == '-')} removed")
        for x in lines:
            print("   " + (x if len(x) < 160 else x[:157] + "..."))
    with open(manifest, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)


def wait_index_lock():
    lock = os.path.join(".git", "index.lock")
    for _ in range(50):
        if not os.path.exists(lock):
            return
        time.sleep(0.2)
    sys.exit(".git/index.lock stays; check that no git process runs, then remove it if it is stale")


def commit(manifest, msg_file):
    with open(manifest, encoding="utf-8") as f:
        want = json.load(f)["changes"]
    old_head = git("rev-parse", "HEAD").decode().strip()
    blobs = {}
    for path in SHARED:
        base = blob_text(path, old_head)
        with open(path, "rb") as f:
            work = f.read()
        if changed_lines(base, work) != want[path]:
            sys.exit(f"{path}: its changes against HEAD differ from the review's; review again")
        blobs[path] = content(path, base)
    for path in OWN:
        if blob_text(path, old_head) is not None and path not in BINARY:
            print(f"{path}: already in HEAD, its working file committed")
        blobs[path] = content(path, blob_text(path, old_head))
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=os.path.join(tmp, "index"))
        git("read-tree", old_head, env=env)
        for path, data in blobs.items():
            blob = git("hash-object", "-w", "--stdin", "--no-filters", data=data).decode().strip()
            git("update-index", "--add", "--cacheinfo", f"100644,{blob},{path}", env=env)
        tree = git("write-tree", env=env).decode().strip()
    new = git("commit-tree", tree, "-p", old_head, "-F", msg_file).decode().strip()
    git("update-ref", "-m", "SI prefixes in the number fields", "refs/heads/main", new, old_head)
    print("committed", new, "on", old_head)
    wait_index_lock()
    git("reset", "-q", "--", *blobs.keys())
    bad = [p for p, data in blobs.items() if git("show", f"{new}:{p}") != data]
    print("blobs as the working files:", "all" if not bad else f"NOT {bad}")


def main():
    if sys.argv[1] == "review":
        review(sys.argv[2])
    elif sys.argv[1] == "commit":
        commit(sys.argv[2], sys.argv[3])
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
