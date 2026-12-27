"""Commits a stream's normalized copy (framework_plan.md, Section 164.4, the user's choices): first the code, its checks
and interfaces.md (edit_norm_wav.py, edit_interfaces_norm.py; gateway/checks/norm_wav_check.cpp; the run scripts),
then the notes: the plan's 164.4 with the code's commit and the checks' results (edit_plan_164_4.py), the scripts of
scripts_archive/norm_wav/ and the archive's index (readme_norm_wav.py).

Each shared file's blob is built from HEAD's text by this work's own script, and accepted when it equals the working
file; otherwise only if every block the script changed or added stands in the working file word for word and every
block it deleted is absent from it (the plan's working file also holds another session's uncommitted Section 165).
Every other path's blob comes from the working file through git's own conversion (hash-object --path), checked against
an ordinary read of the file and for NUL bytes. Main moves only from the HEAD read before each commit; the shared index
then takes the new blobs for these paths alone. The identity is the repository's own (git config). The same method as
webgl_review/commit_correctness_fixes.py.

    python commit_norm_wav.py code <repository root> <private index path>
    python commit_norm_wav.py notes <repository root> <private index path> HASH RESULTS
"""
import difflib
import os
import subprocess
import sys
import time

MODE, ROOT, PRIVATE = sys.argv[1], sys.argv[2], sys.argv[3]
A = "notes/framework/scripts_archive/norm_wav/"
EDIT = "edit_norm_wav.py"
KEYS = {"gateway/src/record_files.h": "files_h", "gateway/src/record_files.cpp": "files_cpp",
        "gateway/src/record_web.h": "web_h", "gateway/src/record_web.cpp": "web_cpp", "gateway/src/files.cpp": "dispatch",
        "frontend/web/files.js": "page_js", "frontend/web/files.html": "page_html",
        "frontend/checks/files_page_check.js": "page_check"}
INTERFACES = "notes/framework/interfaces.md"
CODE_EXTRA = ["gateway/checks/norm_wav_check.cpp"] + [A + n for n in (
    "edit_norm_wav.py", "edit_interfaces_norm.py", "windows_norm_run.ps1", "linux_norm_run.sh",
    "commit_section_164.py")]
CODE_MSG = ("Recordings: a stream's normalized copy for listening in other programs, at the user's asking and as the user "
            "chose (plan Section 164.4): NAME_STREAM.norm.wav, one gain for all the stream's channels that brings its "
            "largest sample to -1 dBFS (Eq. 564), 24-bit integer PCM (WAVE_FORMAT_EXTENSIBLE past two channels, RF64 past "
            "the WAV limit), the gain in a LIST INFO comment; one of the recording's files, so listed, zipped and deleted "
            "with it; made by the gateway on the files message's action normalize. The Files page: a Normalize button "
            "on each finished stream's line, its share done while made, then a link with the gain in its title, and an "
            "information icon on Recordings. interfaces.md Section 15.5 and the files/GET /api/files rows. Checks: "
            "norm_wav_check (new) and files_page_check; on Windows and on the Linux test computer every check passes "
            "with no compiler warning")
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
NOTES_EXTRA = [A + n for n in ("edit_plan_164_4.py", "commit_norm_wav.py", "readme_norm_wav.py")]
NOTES_MSG = ("Plan Section 164.4: the normalized copy kept with the recording, as the user asked and chose (peak -1 dBFS, "
             "Zoom's manual giving no level; one gain per stream file; 24-bit PCM; a button that makes it and a link "
             "that downloads it), its design and what was built in {h}, with its checks; no numbered item. The scripts "
             "in scripts_archive/norm_wav/ and their rows in the index")


def git(*args, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=ROOT, env=env, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def built(path, old, script_args):
    """The text of path in commit old with this work's script run on it, in a copy beside the private index. Accepted
    when the copy equals the working file; otherwise only if every block the script changed or added stands in the
    working file word for word and every block it deleted is absent from it."""
    head = git("show", f"{old}:{path}")
    copy = os.path.join(os.path.dirname(os.path.abspath(PRIVATE)), "base_" + os.path.basename(path))
    open(copy, "wb").write(head)
    script, *rest = script_args
    args = [a if a != "COPY" else copy for a in rest]
    subprocess.run([sys.executable, os.path.join(ROOT, A, script), *args], check=True)
    mine = open(copy, encoding="utf-8").read().replace("\r\n", "\n").split("\n")
    base = head.decode("utf-8").replace("\r\n", "\n").split("\n")
    work = open(os.path.join(ROOT, path), encoding="utf-8", newline="").read().replace("\r\n", "\n")
    if "\n".join(mine) == work:
        print(f"{path}: {old[:8]}'s text with this work's edit equals the working file")
        return copy
    changed = 0
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, base, mine, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        if op == "delete":
            gone = "\n".join(base[i1:i2])
            if gone.strip() and gone in work:
                sys.exit(f"{path}: lines {i1 + 1} to {i2} of {old[:8]}'s text, deleted, still stand in the working file")
            continue
        block = "\n".join(mine[j1:j2])
        if block.strip() and block not in work:
            sys.exit(f"{path}: a changed block (line {j1 + 1}) is not in the working file as it stands")
        changed += j2 - j1
    print(f"{path}: {changed} lines changed or inserted in {old[:8]}'s text, each block also in the working file")
    return copy


def blob_of(path, src, env):
    raw = open(src, "rb").read()
    blob = git("hash-object", "-w", "--path", path, src, env=env).decode().strip()
    stored = git("cat-file", "-p", blob, env=env)
    if stored not in (raw, raw.replace(b"\r\n", b"\n")):
        sys.exit(f"{path}: the blob differs from the file as read ({len(stored)} against {len(raw)} bytes)")
    if b"\0" in stored:
        sys.exit(f"{path}: NUL bytes in the blob")
    return blob


def commit(sources, msg, env):
    """sources: path -> the file whose bytes become the path's blob. Returns the new commit."""
    old = git("rev-parse", "HEAD").decode().strip()
    git("read-tree", old, env=env)
    blobs = {}
    for p, src in sources.items():
        blobs[p] = blob_of(p, src(old) if callable(src) else src, env)
        git("update-index", "--add", "--cacheinfo", f"100644,{blobs[p]},{p}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    new = git("commit-tree", tree, "-p", old, "-m", msg, env=env).decode().strip()
    git("update-ref", "refs/heads/main", new, old)
    # the shared index for these paths alone; another git process's lock (a status left hanging on the Drive) is waited
    # for a while, and if it stays, the commands that finish the step are printed
    for p, b in blobs.items():
        for attempt in range(10):
            r = subprocess.run(["git", "--no-optional-locks", "update-index", "--add", "--cacheinfo", f"100644,{b},{p}"],
                               cwd=ROOT, capture_output=True)
            if r.returncode == 0:
                break
            time.sleep(3)
        else:
            left = " ".join(f"100644,{bb},{pp}" for pp, bb in blobs.items())
            sys.exit(f"main moved to {new[:8]}, but the shared index could not be written: "
                     f"{r.stderr.decode(errors='replace').strip()}; finish with git update-index --add --cacheinfo for "
                     f"each of: {left}")
    print(f"main {old[:8]} -> {new[:8]}: {len(sources)} paths")
    return new


def main():
    env = dict(os.environ, GIT_INDEX_FILE=PRIVATE)
    if MODE == "code":
        sources = {p: (lambda old, p=p, k=k: built(p, old, [EDIT, "--file", "COPY", k])) for p, k in KEYS.items()}
        sources[INTERFACES] = lambda old: built(INTERFACES, old, ["edit_interfaces_norm.py", "COPY"])
        sources.update({p: os.path.join(ROOT, p) for p in CODE_EXTRA})
        print("commit:", commit(sources, CODE_MSG, env)[:8])
    elif MODE == "notes":
        h, results = sys.argv[4], sys.argv[5]
        sources = {p: os.path.join(ROOT, p) for p in NOTES_EXTRA}
        sources[PLAN] = lambda old: built(PLAN, old, ["edit_plan_164_4.py", "COPY", h, results])
        sources[README] = lambda old: built(README, old, ["readme_norm_wav.py", "COPY"])
        print("commit:", commit(sources, NOTES_MSG.format(h=h[:8]), env)[:8])
    else:
        sys.exit("mode: code or notes")


if __name__ == "__main__":
    main()
