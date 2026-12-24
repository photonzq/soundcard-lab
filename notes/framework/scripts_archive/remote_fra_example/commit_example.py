"""The REST front end's second example program, frontend/examples/rest_fra_example.py (an FRA run with wait=), and its
notes: plan Section 50.11 (what it does and how it was checked) and Table 303 (the examples the package installs),
interfaces.md Section 39 (its introduction and 39.7), the examples' README, the package checks' lists of examples and
the archive index. The shared files are committed as HEAD's blobs plus these edits only (a temporary index, update-ref
guarded by the old HEAD), this work's own files from their working files; the shared index is then reset for every path
committed, and a shared file's working copy is written only while it equals HEAD's blob. Run from the repository's
root:

    python commit_example.py <commit message file> <own path> ...
"""
import os
import subprocess
import sys
import tempfile

EDITS = {
    "notes/framework/framework_plan.md": [
        ("""| `rest_example.py` | The REST routes (interfaces.md, Section 39), there before | |
""",
         """| `rest_example.py` | The REST routes (interfaces.md, Section 39), there before | |
| `rest_fra_example.py` | A stepped-sine FRA run over the REST routes, started with `wait=` and drawn in gain and phase (Section 50.11) | |
"""),
        ("## 51. Eight additions on what the program already computes\n",
         """**A second example program, an FRA run.** `frontend/examples/rest_fra_example.py` asks for the view `fra`, starts a
stepped-sine FRA run with one request, `POST /api/v1/message?wait=S` with `{"type": "fra", "action": "start", ...}`,
and reads the FRA's reply among the answer's messages, the run's end state under `fra_status` and the final result
under `fra_result`, passing over the partial results the run sends while it measures. It prints the points and draws
the gain and the phase; Ctrl-C cancels the run. It exits 0 for a complete run, 2 for a run that ended without a result
(with the status's message) and 1 for an error. Each stepped run first plays a short pilot to find where its
excitation begins (Section 89), on the reference input when one is named, unless a delay kept by Align delay serves a
run against the generator. Through a laptop's own loudspeakers and microphones the pilot was not found at −30 or at
−20 dBFS, whether against the generator or against the second microphone: the runs ended failed after 1.6 s, which the
example reported with exit code 2. The rest of it was checked against a stand-in for the three routes
(`scripts_archive/remote_fra_example/standin_check.py`): a complete run's partial result passed over, its 15 points
printed and drawn, the PNG and the PDF written, and a failed run's message given with exit code 2, all passed.
`frontend/checks/remote_live_check.py` now runs it once beside `rest_example.py`, a complete run or one that ended
without a result counting as passing, and expects the thirteen rows a stepped sine's result holds since the drive and
the automatic level's outcome were added (interfaces.md, Section 13); on the same computer, with both of its FRA runs
ended failed, all its checks passed.

## 51. Eight additions on what the program already computes
"""),
    ],
    "notes/framework/interfaces.md": [
        ("""Any language with an HTTP client can use the routes; `frontend/examples/rest_example.py` is a complete
program in Python.
""",
         """Any language with an HTTP client can use the routes. Two complete programs in Python come with the
program: `frontend/examples/rest_example.py` sets a tone and reads a fresh spectrum and the scope as binary frames,
and `frontend/examples/rest_fra_example.py` runs a stepped-sine FRA with `wait=` and draws its result.
"""),
        ("""`Origin`, and the example program run once.""",
         """`Origin`, and the two example programs run once each, the FRA example's run counting as passing when it
completes or ends without a result."""),
    ],
    "frontend/examples/README.txt": [
        ("""    the scope trace and the spectrum, and plots them. The program must be running.

""",
         """    the scope trace and the spectrum, and plots them. The program must be running.

rest_fra_example.py
    Measures a frequency response over the REST routes: starts a stepped-sine FRA run with one request that waits
    until the run has ended, prints the points and plots the gain and the phase. Ctrl-C cancels the run. Each run
    first plays a short pilot to find its delay, which a path through the air may be too weak for; a cable from an
    output to an input is not. The program must be running.

"""),
    ],
    "packaging/package_check_windows.py": [
        ('''                "examples/fra_script_lti.py", "examples/fra_loopback_e2x2.py",''',
         '''                "examples/fra_script_lti.py", "examples/fra_loopback_e2x2.py", "examples/rest_fra_example.py",'''),
    ],
    "packaging/package_check_linux.py": [
        ('''                "examples/fra_script_lti.py", "examples/fra_loopback_e2x2.py",''',
         '''                "examples/fra_script_lti.py", "examples/fra_loopback_e2x2.py", "examples/rest_fra_example.py",'''),
    ],
    "notes/framework/scripts_archive/README.md": [
        ("""| `remote_gap_fixes.py` |""",
         """| `remote_fra_example/` | The REST front end's second example program, `frontend/examples/rest_fra_example.py`: `standin_check.py` runs it against a stand-in for the three routes (a complete run with a partial result first, and a failed run); `commit_example.py` commits it with its notes (plan Section 50.11 and Table 303, interfaces.md Section 39, the examples' README, the package checks' lists, this index) from HEAD's blobs. Run from the repository's root. | Historical |
| `remote_gap_fixes.py` |"""),
    ],
}


def run(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def main():
    msg_file, own = sys.argv[1], sys.argv[2:]
    old_head = run("rev-parse", "HEAD").decode().strip()
    shared = {}
    for path, edits in EDITS.items():
        base = run("show", f"{old_head}:{path}")
        text = base.decode("utf-8")
        for old, new in edits:
            if text.count(old) != 1:
                sys.exit(f"{path}: anchor found {text.count(old)} times: {old[:60]!r}")
            text = text.replace(old, new)
        shared[path] = (base, text.encode("utf-8"))
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=os.path.join(tmp, "index"))
        run("read-tree", old_head, env=env)
        for path, (_, new) in shared.items():
            blob = run("hash-object", "-w", "--stdin", "--path", path, data=new).decode().strip()
            run("update-index", "--add", "--cacheinfo", f"100644,{blob},{path}", env=env)
        for path in own:
            blob = run("hash-object", "-w", "--path", path, path).decode().strip()
            run("update-index", "--add", "--cacheinfo", f"100644,{blob},{path}", env=env)
        tree = run("write-tree", env=env).decode().strip()
    commit = run("commit-tree", tree, "-p", old_head, "-F", msg_file).decode().strip()
    run("update-ref", "-m", "REST FRA example", "refs/heads/main", commit, old_head)
    run("reset", "-q", "--", *shared.keys(), *own)
    for path, (base, new) in shared.items():
        with open(path, "rb") as f:
            work = f.read()
        crlf = b"\r\n" in work
        text = work.replace(b"\r\n", b"\n").decode("utf-8")
        if text.encode("utf-8") == base:
            out = new.decode("utf-8")
        else:  # another session's unfinished edits: the same anchored edits made in its working copy, theirs kept
            out = text
            for old, rep in EDITS[path]:
                if out.count(old) != 1:
                    print(f"{path}: the working file holds other edits and an anchor is not found once; add by hand")
                    out = None
                    break
                out = out.replace(old, rep)
        if out is None:
            continue
        data = (out.replace("\n", "\r\n") if crlf else out).encode("utf-8")
        with open(path, "rb") as f:  # nobody wrote it meanwhile
            if f.read() != work:
                print(f"{path}: changed while this ran; add the edits by hand")
                continue
        with open(path, "wb") as f:
            f.write(data)
        print(f"{path}: working file written" + ("" if text.encode("utf-8") == base else ", the other edits kept"))
    print(commit)


if __name__ == "__main__":
    main()
