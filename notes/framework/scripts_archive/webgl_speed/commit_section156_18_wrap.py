"""Plan Section 156.18's paragraph on the 3D window's gap wrapped again at 120 characters (one line of ce093b8f had 128),
in the plan and in section156_18.md, each made from HEAD's blob and committed through a temporary index on top of main,
main moved with the old HEAD as guard. Afterwards each is written back to the working tree only if the working file
still equals HEAD's blob as it was before the commit; otherwise it is left and reported.

    python commit_section156_18_wrap.py MESSAGE_FILE [--update]     (from the repository's root)
"""
import os
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

HERE = "notes/framework/scripts_archive/webgl_speed"
ME = f"{HERE}/commit_section156_18_wrap.py"
FILES = ["notes/framework/framework_plan.md", f"{HERE}/section156_18.md"]
README = "notes/framework/scripts_archive/README.md"
START = "**A gap that the 3D window may show after five minutes minimized.**"
ROW_AFTER = "| `webgl_speed/commit_section156_18.py` |"
ROW = ("| `webgl_speed/commit_section156_18_wrap.py` | Plan Section 156.18's paragraph on the 3D window's gap wrapped again"
       " at 120 characters, in the plan and in `section156_18.md`, committed through a temporary index. | Historical |")


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=inp)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def rewrap(f, text):
    if text.count(START) != 1:
        sys.exit(f"{f}: the paragraph not found once")
    i = text.index(START)
    j = text.index("\n\n", i)
    para = " ".join(text[i:j].split("\n"))
    new = "\n".join(textwrap.wrap(para, width=120, break_long_words=False, break_on_hyphens=False))
    if " ".join(new.split()) != " ".join(para.split()):
        sys.exit(f"{f}: the words changed")
    return text[:i] + new + text[j:]


def readme_edit(text):
    if "`webgl_speed/commit_section156_18_wrap.py`" in text:
        sys.exit("README: the row is there already")
    lines = text.split("\n")
    at = [k for k, l in enumerate(lines) if l.startswith(ROW_AFTER)]
    if len(at) != 1:
        sys.exit("README: the 156.18 commit row not found once")
    lines.insert(at[0] + 1, ROW)
    return "\n".join(lines)


def main():
    msg = Path(sys.argv[1]).read_text(encoding="utf-8")
    head = git("rev-parse", "HEAD").decode().strip()
    before = {f: git("show", f"{head}:{f}") for f in FILES + [README]}
    blobs = {f: rewrap(f, before[f].decode("utf-8")).encode("utf-8") for f in FILES}
    blobs[README] = readme_edit(before[README].decode("utf-8")).encode("utf-8")
    for f in FILES:
        long = [n for n, l in enumerate(blobs[f].decode("utf-8").split("\n"), 1)
                if len(l) > 120 and l.startswith(("would", "**A gap", "Meanwhile"))]
        print(f, "lines over 120 in the paragraph:", long)
    me = Path(ME).read_bytes().replace(b"\r\n", b"\n")
    if b"\0" in me:
        sys.exit(f"{ME}: NUL bytes, a stale read")
    blobs[ME] = me
    fd, idx = tempfile.mkstemp(prefix="scm-index-")
    os.close(fd)
    os.remove(idx)
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    git("read-tree", head, env=env)
    for f, data in blobs.items():
        mode = (git("ls-tree", head, "--", f).decode().split() or ["100644"])[0]
        sha = git("hash-object", "-w", "--stdin", f"--path={f}", inp=data).decode().strip()
        git("update-index", "--add", "--cacheinfo", f"{mode},{sha},{f}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    c = git("commit-tree", tree, "-p", head, "-F", "-", inp=msg.encode()).decode().strip()
    os.remove(idx)
    print("commit", c, "on", head[:8])
    print(git("diff", "--stat", head, c).decode())
    if "--update" not in sys.argv:
        return
    git("update-ref", "-m", "commit: plan Section 156.18 wrapped", "refs/heads/main", c, head)
    for f in FILES + [README]:
        p = Path(f)
        work = p.read_bytes()
        if work.replace(b"\r\n", b"\n") != before[f]:
            print(f"{f}: the working file differs from HEAD's blob before the commit (another session's edit?): left "
                  "as it is; bring it to the new HEAD by hand")
            continue
        p.write_bytes(blobs[f].replace(b"\n", b"\r\n") if b"\r\n" in work else blobs[f])
    git("reset", "-q", "--", *blobs.keys())
    print("main ->", c[:8])


if __name__ == "__main__":
    main()
