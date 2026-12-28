"""Commits the user's choice after plan Section 161.6 ("just say engine seems not started, not as an error"): first the
change of gateway/src/gw_core.cpp (edit_status_not_started.py), then the paragraph at the end of 161.6 with the code's
commit, the scripts and their rows in the scripts index (plan_section_161_6_choice.py).

Each shared file's blob is built from HEAD's text by this work's own script and accepted only when it equals the working
file, or, for the scripts index, which may hold other work's uncommitted rows, when this work's rows stand in the
working file once; the scripts' blobs come from the working files through git's own conversion (hash-object --path),
checked for NUL bytes. Main moves only from the HEAD read before each commit; the shared index then takes the new blobs
for these paths alone. The identity is the repository's own (git config).

    python commit_status_not_started.py code <repository root> <private index path>
    python commit_status_not_started.py notes <repository root> <private index path> HASH
"""
import os
import subprocess
import sys
import time

MODE, ROOT, PRIVATE = sys.argv[1], sys.argv[2], sys.argv[3]
A = "notes/framework/scripts_archive/instances/"
CODE_MSG = ("Gateway: until it has found an engine, a missing engine directory is the status \"engine seems not "
            "started\" at the level warning, the user's words, instead of \"no engine running (no engine directory)\" "
            "as an error, so that a normal start, whose gateway looks before the engine has opened its devices and "
            "published its directory, logs no error and a page shows the caution colour (plan Section 161.6). Once an "
            "engine has been found, a missing directory stays an error. On Windows the package builds with no compiler "
            "warning")
NOTES_MSG = ("Plan Section 161.6: the user's choice as built in {h}, a start without an engine yet said as "
             "\"engine seems not started\" at the level warning; the scripts in scripts_archive/instances/ and their "
             "rows. No numbered item")


def git(*args, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=ROOT, env=env, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def built(path, old, script, args, block=None):
    """HEAD's text with this work's edit, accepted when it equals the working file; with block (the text this work
    adds), when the working file, which may hold other work's uncommitted changes, holds that text once."""
    copy = os.path.join(os.path.dirname(os.path.abspath(PRIVATE)), "base_" + os.path.basename(path))
    open(copy, "wb").write(git("show", f"{old}:{path}"))
    subprocess.run([sys.executable, os.path.join(ROOT, A, script), *[a if a != "COPY" else copy for a in args]],
                   check=True)
    mine = open(copy, encoding="utf-8").read().replace("\r\n", "\n")
    work = open(os.path.join(ROOT, path), encoding="utf-8", newline="").read().replace("\r\n", "\n")
    if block is None and mine != work:
        sys.exit(f"{path}: HEAD's text with this edit differs from the working file; nothing committed")
    if block is not None and (mine.count(block) != 1 or work.count(block) != 1):
        sys.exit(f"{path}: this work's text is not once in HEAD's text with the edit and in the working file")
    print(f"{path}: {old[:8]}'s text with this edit", "equals the working file" if block is None
          else "and the working file hold this work's text once")
    return copy


def commit(sources, msg, env):
    old = git("rev-parse", "HEAD").decode().strip()
    git("read-tree", old, env=env)
    blobs = {}
    for p, src in sources.items():
        blobs[p] = git("hash-object", "-w", "--path", p, src(old) if callable(src) else src, env=env).decode().strip()
        if b"\0" in git("cat-file", "-p", blobs[p], env=env):
            sys.exit(f"{p}: NUL bytes in the blob")
        git("update-index", "--add", "--cacheinfo", f"100644,{blobs[p]},{p}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    new = git("commit-tree", tree, "-p", old, "-m", msg, env=env).decode().strip()
    git("update-ref", "refs/heads/main", new, old)
    for p, b in blobs.items():
        for attempt in range(10):
            r = subprocess.run(["git", "--no-optional-locks", "update-index", "--add", "--cacheinfo",
                                f"100644,{b},{p}"], cwd=ROOT, capture_output=True)
            if r.returncode == 0:
                break
            time.sleep(3)
        else:
            sys.exit(f"main moved to {new[:8]}, but the shared index could not be written for {p}")
    print(f"main {old[:8]} -> {new[:8]}: {len(sources)} paths")
    return new


def main():
    env = dict(os.environ, GIT_INDEX_FILE=PRIVATE)
    if MODE == "code":
        f = "gateway/src/gw_core.cpp"
        sources = {f: lambda old: built(f, old, "edit_status_not_started.py", ["COPY"]),
                   A + "edit_status_not_started.py": os.path.join(ROOT, A, "edit_status_not_started.py")}
        print("commit:", commit(sources, CODE_MSG, env)[:8])
    elif MODE == "notes":
        h = sys.argv[4]
        sys.path.insert(0, os.path.join(ROOT, A))
        import plan_section_161_6_choice as choice
        rows = choice.ROWS_ANCHOR + choice.ROWS
        plan, readme = "notes/framework/framework_plan.md", "notes/framework/scripts_archive/README.md"
        sources = {plan: lambda old: built(plan, old, "plan_section_161_6_choice.py", ["COPY", h]),
                   readme: lambda old: built(readme, old, "plan_section_161_6_choice.py", ["--readme", "COPY"], rows)}
        sources.update({A + n: os.path.join(ROOT, A, n) for n in ("plan_section_161_6_choice.py",
                                                                    "commit_status_not_started.py")})
        print("commit:", commit(sources, NOTES_MSG.format(h=h[:8]), env)[:8])
    else:
        sys.exit("mode: code or notes")


if __name__ == "__main__":
    main()
