"""Plan Section 50.11: the features built after the REST front end's first build, checked against the remote page and
its routes (what is covered, three gaps, what only the pages do, the routes outside /api/v1/). The plan is shared by
several sessions: the commit is built from HEAD's blob plus this insert only (a temporary index, update-ref guarded by
the old HEAD), the shared index then reset for the plan alone, and the same insert written into the working file only
when that file still equals HEAD's blob. Run from the repository's root."""
import hashlib
import os
import subprocess
import sys
import tempfile

PLAN = "notes/framework/framework_plan.md"
NEXT = "## 51. Eight additions on what the program already computes\n"

SECTION = r"""### 50.11 The features built since, and what the REST front end covers of them

The features built after the first build were checked against the remote page and its routes by reading the code at
main 18fdc4a5: the page messages and actions the gateway takes now against those it took at the first build, the
views and binary kinds, the parts that run something, the HTTP routes, and the pages' new scripts. Three request
types are new, `genmod`, `sti` and `zoom`, and five actions, `asio`, `clear_rows`, `decay`, `fit` and `fit_cancel`.

**Covered as they were built.** A program reaches each of these as a page does, with nothing further to build:

- the zoom spectrum (Section 99; interfaces.md, Section 40): the message `zoom`, the view `zoom` and the binary kinds 10
  and 11, which the remote page keeps as `zoom` and `zoom_rows` (interfaces.md, Section 39.1), its replies tagged;
- the curve fit (`fra` with `fit` and `fit_cancel`; interfaces.md, Section 13.8): `wait=` also waits for a fit the
  remote page asked for, its reply comes among the answer's messages, and a message may now hold 1 MiB, for the data;
- the modulated signals (`genmod`), the decay views (`fra` with `decay`, its slices in the reply `fra_decay`), the
  speech transmission index of an impulse (`fra_sti`), the ASIO back end (the mode `asio` of the `input` and `output`
  requests), and the state's new fields (`sti`, `zoom`, the devices' `backend`);
- the gateway's announcement by multicast DNS (Section 112), whose service, `_http._tcp`, is the pages' and the
  routes' alike.

**Three gaps.** Each leaves a program a way round, and each is a few lines in the part concerned:

1. *The STI levels' measurement is not waited for.* `{"type": "sti", "action": "measure", "what": "noise"}` (or
   `speech` or `file`; Section 106) runs for its measuring time, ten seconds by default, in the main loop's passes
   (`sti_levels_tick`), but the part has no question whether a measurement the remote page started is still going, so
   `wait=` returns at once. A program follows `GET /api/v1/state?field=sti.status` until `measuring` is empty, with
   `done_s` and `total_s` for the progress. The remedy is the page whose request started the job, kept beside
   `g_job`, and `sti_levels_run_going` in `remote_runs_going`.
2. *The STI levels' replies carry no origin.* The part keeps its reply as plain text (`g_message`, written with
   `jset_str` as `sti.status.message`), not as a tagged reply (`reply.h`), so the answer's `replies` never hold it, and
   every page shows a refusal that another page's request caused, against interfaces.md, Section 8.3. A program reads
   `sti.status.message` from the state. The remedy is a `GwReply` written with `jset_reply`, and a case in
   `replies_check.cpp`.
3. *The zoom spectrum's single acquisition is not waited for.* `{"type": "zoom", "action": "single", ...}` (Section
   99.15) runs until the engine's average holds its segments (`state.zoom.single` true meanwhile), but no part answers
   for it. A program follows `GET /api/v1/traces/zoom` with `after=` and `wait=`, or the state's `zoom.single`. The
   remedy is the page that asked, kept beside `g_single`, and a `zoom_run_going` in the list.

**Done only in a page.** These are the pages' own work on what they receive, so a program does them itself from what
it reads:

- the FRA page's Save .m and Save .py (`fra_export.js`; Section 116): the script's text, written by the page from the
  measurement (`fra_result`) and the fit's table (the fit's reply);
- the decay views' Save CSV in REW's conventions (`fra_decay.js`): the file of the slices that `fra_decay` brings;
- a fit relative to a reference measurement, or with the gain the 1k Norm switch shows (Sections 114 and 115): the
  page divides by the reference it keeps (`fra_history.js`) and takes the gain off before it sends `fit` with the
  data, and a program sends its data the same way;
- the 3D drawings (`wf3d.js`) of the spectrogram's and the zoom's rows, which the remote page keeps only as their
  newest message (interfaces.md, Section 39.1): a program that wants every row follows them with `after=` faster than
  they come, or records the input.

**The routes outside `/api/v1/` send no CORS header.** The new `/api/calibrations` (the calibration files' list) and the
older routes of the files, the presets, the data folder and the traces' CSVs answer without
`Access-Control-Allow-Origin`, as Section 50.9 left them. A program reads them; a page of another site sends its
request but cannot read the answer [RC11, §3.3.3]. A plug-in that needs them needs that header on them, the remote
page's `Access-Control-Allow-Origin: *` added to those answers.

"""


def run(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def main():
    if run("diff", "--cached", "--name-only").strip():
        print("the shared index holds staged changes: the commit goes through a temporary index")
    old_head = run("rev-parse", "HEAD").decode().strip()
    base = run("show", f"{old_head}:{PLAN}")
    text = base.decode("utf-8")
    if "### 50.11 " in text or text.count(NEXT) != 1:
        sys.exit("Section 50.11 exists, or the anchor is not found once")
    new = text.replace(NEXT, SECTION + NEXT).encode("utf-8")
    blob = run("hash-object", "-w", "--stdin", "--path", PLAN, data=new).decode().strip()
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=os.path.join(tmp, "index"))
        run("read-tree", old_head, env=env)
        run("update-index", "--cacheinfo", f"100644,{blob},{PLAN}", env=env)
        tree = run("write-tree", env=env).decode().strip()
    msg = ("Plan Section 50.11: the features built since the REST front end's first build, checked against it at "
           "18fdc4a5: the zoom spectrum, the curve fit, the modulated signals, the decay views, the STI result, ASIO "
           "and the multicast-DNS announcement covered; three gaps (the STI levels' measurement and the zoom's single "
           "acquisition not waited for, the STI levels' replies without an origin tag), each with its way round and "
           "its remedy; what only the pages do (Save .m/.py, the decay views' CSV, a fit relative to a reference, the "
           "3D drawings); the routes outside /api/v1/ without the CORS header")
    commit = run("commit-tree", tree, "-p", old_head, "-m", msg).decode().strip()
    run("update-ref", "-m", "plan 50.11", "refs/heads/main", commit, old_head)
    run("reset", "-q", "--", PLAN)  # the shared index: the plan as the new HEAD, nothing else touched
    with open(PLAN, "rb") as f:
        work = f.read()
    if work.replace(b"\r\n", b"\n") == base:
        with open(PLAN, "wb") as f:
            f.write(new)
        print("working file written")
    else:
        print("the working plan differs from the old HEAD: insert Section 50.11 into it by hand")
    print(commit)


if __name__ == "__main__":
    main()
