"""Plan Section 50.12: the work a view starts (the meter bank above all) and a program's remote page, whose views outlive
the program, with the remedies as cases; interfaces.md Section 39.1 says that the remote page's views last; an index
row. The shared files are committed as HEAD's blobs plus these edits only (a temporary index, update-ref guarded by
the old HEAD), this script from its working file; a shared file's working copy, other sessions' unfinished edits kept,
gets the same anchored edits. Run from the repository's root:

    python remote_views_work.py <commit message file>
"""
import os
import subprocess
import sys
import tempfile

SECTION = r"""### 50.12 Work that a view starts, and a program that leaves its views on

Some of the gateway's work runs only while a page shows the view that needs it, so that nobody pays for what nobody
reads. The user asked how this maps onto the REST front end, having noticed that the meter bank runs only while a page
uses it.

**The work a view starts.** The meter bank is the largest: while it is on, the engine runs the weighting filters and
the time weightings over every sample of every input channel (code 80; interfaces.md, Section 19), and the gateway
switches it on at the interval in force while a page shows `meters` or the Meters trend's log is being saved with a
trace the meters feed, and off otherwise (`meters_wanted` in `gateway/src/meters.cpp`; Section 56.4). The meters'
harmonic fit runs only with the bank. Others: the readout, built five times a second while a page shows `readout`; the
histogram, while a page shows `histogram`; the output's preview, which reads the output ring while a page shows
`out_scope` or `out_spectrum`; and the FRA's status, read four times a second while a page shows `fra`, `impedance` or
`sweep` (`fra_tick`).

**A program's remote page counts as a page.** The question whether a page shows a view (`view_wanted` in
`gateway/src/server.cpp`) walks every page, the remote page included, so `{"type": "views", "meters": true}` from a
program switches the bank on as a page does, at the interval in force (the state's `meters_interval`, which the
Meters page shares; `{"type": "meters", "interval_s": x}` sets it for both). Each interval reaches the remote page as a
`meters` message with its capture indices `first_index` and `end_index`; the remote page keeps the newest, which a
program follows with `GET /api/v1/traces/meters?after=N&wait=S`. A jump of the sequence number, or an interval whose
`first_index` is not the previous one's `end_index`, shows an interval missed. A record without gaps is the trend's
log (Section 55): saved with `{"type": "meters", "log_record": true}` and read as CSV from
`/api/trace/meters_log.csv`. `{"type": "views", "meters": false}` switches the bank off again once no page shows the
meters and the log does not need them.

**The difference: a program's views outlive it.** A page's views end with its connection, since a page that closes
leaves the server's list of pages. The remote page stays until the gateway ends, and so do its views: a program that
ends without asking for no views leaves them on, and with them the work they start, the meter bank above all, until a
program sends `views` again or the gateway starts again. Both example programs leave their views on as built:
`rest_example.py` the scope, the spectrum and the readout, `rest_fra_example.py` the FRA.

**Three ways to answer it.**

1. *The program's own duty.* interfaces.md, Section 39.1 says that the views last and that a program asks for no
   views when it is done, and both examples do so at their end, also after an error. Nothing changes in the gateway; a
   program that stops on its own way, or forgets, leaves the work running.
2. *Views that lapse.* The gateway ends the remote page's views after a time $T$ without a request to `/api/v1/` (a
   request that waits, or one that follows traces, counts while it lasts). A program that stopped or forgot costs
   nothing after $T$; a program idle for longer than $T$, between two parts of a long test, finds its views gone and
   asks for them again, and $T$ is a setting to choose.
3. *Both.* The examples clean up, and the lapse catches what a program leaves.
"""

PLAN_ANCHOR = "## 51. Eight additions on what the program already computes\n"

IFACE_OLD = """  page showing its view serves the remote page on the same terms: an FRA start, for one, is taken only from a page
  that shows `fra` (Section 8, the `fra` row).
"""
IFACE_NEW = """  page showing its view serves the remote page on the same terms: an FRA start, for one, is taken only from a page
  that shows `fra` (Section 8, the `fra` row). The remote page's views last until a program changes them: a page's
  end with its connection, but the remote page stays until the gateway ends, so views that a program leaves on keep
  the work they start running after the program has ended, the meter bank in the engine above all (framework_plan.md,
  Section 50.12). A program asks for no views when it is done.
"""

README_ANCHOR = "| `remote_fra_example/` |"
README_ROW = ("| `remote_views_work.py` | `../framework_plan.md`, Section 50.12: the work a view starts and a program's views, "
              "which outlive it, with the remedies as cases; `../interfaces.md`, Section 39.1. Commits HEAD's blobs plus "
              "its edits through a temporary index guarded by the old HEAD. Run from the repository's root. | Historical |\n")

PLAN = "notes/framework/framework_plan.md"
IFACE = "notes/framework/interfaces.md"
README = "notes/framework/scripts_archive/README.md"
SELF = "notes/framework/scripts_archive/remote_views_work.py"


def edit(path, text):
    if path == PLAN:
        if "### 50.12 " in text or text.count(PLAN_ANCHOR) != 1:
            return None
        return text.replace(PLAN_ANCHOR, SECTION + "\n" + PLAN_ANCHOR)
    if path == IFACE:
        if text.count(IFACE_OLD) != 1:
            return None
        return text.replace(IFACE_OLD, IFACE_NEW)
    if text.count(README_ANCHOR) != 1 or "remote_views_work.py" in text:
        return None
    i = text.index(README_ANCHOR)
    return text[:i] + README_ROW + text[i:]


def run(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def main():
    old_head = run("rev-parse", "HEAD").decode().strip()
    shared = {}
    for path in (PLAN, IFACE, README):
        base = run("show", f"{old_head}:{path}")
        new = edit(path, base.decode("utf-8"))
        if new is None:
            sys.exit(f"{path}: an anchor is not found once, or the edit is there")
        shared[path] = (base, new.encode("utf-8"))
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=os.path.join(tmp, "index"))
        run("read-tree", old_head, env=env)
        for path, (_, new) in shared.items():
            blob = run("hash-object", "-w", "--stdin", "--path", path, data=new).decode().strip()
            run("update-index", "--add", "--cacheinfo", f"100644,{blob},{path}", env=env)
        blob = run("hash-object", "-w", "--path", SELF, SELF).decode().strip()
        run("update-index", "--add", "--cacheinfo", f"100644,{blob},{SELF}", env=env)
        tree = run("write-tree", env=env).decode().strip()
    commit = run("commit-tree", tree, "-p", old_head, "-F", sys.argv[1]).decode().strip()
    run("update-ref", "-m", "plan 50.12", "refs/heads/main", commit, old_head)
    run("reset", "-q", "--", *shared.keys(), SELF)
    for path, (base, new) in shared.items():
        with open(path, "rb") as f:
            work = f.read()
        crlf = b"\r\n" in work
        text = work.replace(b"\r\n", b"\n").decode("utf-8")
        out = new.decode("utf-8") if text.encode("utf-8") == base else edit(path, text)
        if out is None:
            print(f"{path}: the working file holds other edits and an anchor is not found once; add by hand")
            continue
        with open(path, "rb") as f:
            if f.read() != work:
                print(f"{path}: changed while this ran; add the edits by hand")
                continue
        with open(path, "wb") as f:
            f.write((out.replace("\n", "\r\n") if crlf else out).encode("utf-8"))
        print(f"{path}: working file written" + ("" if text.encode("utf-8") == base else ", the other edits kept"))
    print(commit)


if __name__ == "__main__":
    main()
