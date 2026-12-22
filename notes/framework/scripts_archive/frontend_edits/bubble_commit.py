"""One bubble's rewrite into the record and into git (framework_plan.md, Section 78.6): its paragraph,
bubbles/<page>__<id>.plan.md, goes at the end of Section 78.6, and with --commit the page (HEAD's with only the
bubble's content from the working page, so that other sessions' uncommitted edits stay out), the plan as HEAD's with
only that paragraph, the source and the paragraph are committed through a temporary index on top of main (each blob
from bytes Python read; update-ref with the old HEAD as guard). The scripts given after --also go into the same commit
as read, and this script's README row is added where HEAD's README lacks it. Run from the repository's root:

    python <this file> <page> <id>                    (writes the paragraph into the working plan)
    python <this file> <page> <id> --commit [--also <file> ...]
    python <this file> --fix <name> [--commit [--title <first line>] --also <file> ...]   (a change that is no
        bubble's span in a page, its paragraph bubbles/<name>.plan.md: a check, or a bubble built in a script)"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path.cwd()
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
FE = "notes/framework/scripts_archive/frontend_edits"
NEXT = "## 79. A web server in front of the gateway adds encryption and a password, and costs the handling of slow links\n"
ROW_AFTER = "| `frontend_edits/notes_bubbles_786.py` |"
ROW = ("| `frontend_edits/bubble_commit.py` | `../framework_plan.md`, Section 78.6: one bubble's rewrite recorded, its "
       "paragraph `bubbles/<page>__<id>.plan.md` at the end of the section, and with `--commit` committed with the page "
       "and its source through a temporary index. Run from the repository's root. | Current |")


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], cwd=REPO, env=env, input=inp, capture_output=True)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def with_paragraph(text, par):
    if par.strip() in text:
        sys.exit("plan: the paragraph is in already")
    if text.count(NEXT) != 1 or "### 78.6 " not in text:
        sys.exit("plan: Section 78.6 or the anchor after it not found once")
    i = text.index(NEXT)
    return text[:i] + par.rstrip("\n") + "\n\n" + text[i:]


def with_row(text):
    lines = text.split("\n")
    if ROW in lines:
        return text
    at = [k for k, ln in enumerate(lines) if ln.startswith(ROW_AFTER)]
    if len(at) != 1:
        sys.exit("README: the anchor row not found once")
    lines.insert(at[0] + 1, ROW)
    return "\n".join(lines)


def fix(a):
    """A change that goes with the rewrites but is no bubble (a check that reads a bubble's text): its paragraph
    bubbles/<name>.plan.md at the end of Section 78.6 and the files after --also, committed as read."""
    name = a[1]
    parf = f"{FE}/bubbles/{name}.plan.md"
    par = (REPO / parf).read_text(encoding="utf-8")
    if "--commit" not in a:
        p = REPO / PLAN
        p.write_text(with_paragraph(p.read_text(encoding="utf-8"), par), encoding="utf-8", newline="\n")
        print("written", PLAN)
        return
    also = a[a.index("--also") + 1:]
    # --title <text>, given before --also: the commit's first line, for a bubble built in a script (no page's span)
    title = a[a.index("--title") + 1] if "--title" in a[:a.index("--also")] else \
        f"{name}: what the bubble rewrites needed besides the bubbles (plan Section 78.6)"
    head = git("rev-parse", "HEAD").decode().strip()
    work_plan = (REPO / PLAN).read_bytes().decode("utf-8").replace("\r\n", "\n")
    if par.strip() not in work_plan:
        sys.exit("plan: the working file lacks the paragraph")
    blobs = {PLAN: with_paragraph(git("show", f"{head}:{PLAN}").decode("utf-8"), par).encode("utf-8"),
             parf: par.encode("utf-8")}
    for f in also:
        blobs[f] = (REPO / f).read_bytes()
    msg = f"{title}\n\n{' '.join(par.split())}\n"
    write_commit(head, blobs, msg, name)


def write_commit(head, blobs, msg, label):
    fd, idx = tempfile.mkstemp(prefix="scm-index-")
    os.close(fd)
    os.remove(idx)
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    git("read-tree", head, env=env)
    for f, data in blobs.items():
        if b"\0" in data:
            sys.exit(f"{f}: NUL bytes, a stale read")
        sha = git("hash-object", "-w", "--stdin", f"--path={f}", inp=data).decode().strip()
        git("update-index", "--add", "--cacheinfo", f"100644,{sha},{f}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    c = git("commit-tree", tree, "-p", head, "-F", "-", inp=msg.encode()).decode().strip()
    git("update-ref", "-m", f"commit: {label}", "refs/heads/main", c, head)
    os.remove(idx)
    print(head[:8], "->", c[:8])
    print(git("diff", "--stat", head, c).decode())


def main():
    a = sys.argv[1:]
    if a[:1] == ["--fix"]:
        fix(a)
        return
    page, pid = a[0], a[1]
    src = f"{FE}/bubbles/{page}__{pid}.txt"
    parf = f"{FE}/bubbles/{page}__{pid}.plan.md"
    par = (REPO / parf).read_text(encoding="utf-8")
    if "--commit" not in a:
        p = REPO / PLAN
        p.write_text(with_paragraph(p.read_text(encoding="utf-8"), par), encoding="utf-8", newline="\n")
        r = REPO / README
        r.write_text(with_row(r.read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
        print("written", PLAN)
        return
    also = a[a.index("--also") + 1:] if "--also" in a else []
    if git("symbolic-ref", "HEAD").decode().strip() != "refs/heads/main":
        sys.exit("not on main")
    head = git("rev-parse", "HEAD").decode().strip()
    web = f"frontend/web/{page}"
    # the page as HEAD has it with only this bubble's content from the working page: other sessions' uncommitted edits
    # of the page stay out; HEAD's bubble must still be the one the source was written from
    sys.path.insert(0, str(REPO / FE))
    import bubble_tool as bt
    base = next((ln.split(":", 1)[1].strip() for ln in (REPO / src).read_text(encoding="utf-8").split("\n")
                 if ln.startswith("# base:")), None)
    head_page = git("show", f"{head}:{web}").decode("utf-8")
    base_page = git("show", f"{base}:{web}").decode("utf-8")
    work_page = (REPO / web).read_bytes().decode("utf-8").replace("\r\n", "\n")
    ha, hb = bt.bubble_span(head_page, pid)
    ba, bb = bt.bubble_span(base_page, pid)
    wa, wb = bt.bubble_span(work_page, pid)
    if head_page[ha:hb] != base_page[ba:bb]:
        sys.exit(f"{web}: the bubble at HEAD is not the one at {base}")
    page_blob = (head_page[:ha] + work_page[wa:wb] + head_page[hb:]).encode("utf-8")
    work_plan = (REPO / PLAN).read_bytes().decode("utf-8").replace("\r\n", "\n")
    if par.strip() not in work_plan:
        sys.exit("plan: the working file lacks the paragraph")
    blobs = {web: page_blob,
             PLAN: with_paragraph(git("show", f"{head}:{PLAN}").decode("utf-8"), par).encode("utf-8"),
             src: (REPO / src).read_bytes(), parf: par.encode("utf-8")}
    head_readme = git("show", f"{head}:{README}").decode("utf-8")
    if ROW not in head_readme.split("\n"):
        blobs[README] = with_row(head_readme).encode("utf-8")
    for f in also:
        blobs[f] = (REPO / f).read_bytes()
    body = " ".join(par.split())
    msg = f"{page}: the {pid} information bubble rewritten under heads (plan Section 78.6)\n\n{body}\n"
    write_commit(head, blobs, msg, f"bubble {pid}")


if __name__ == "__main__":
    main()
