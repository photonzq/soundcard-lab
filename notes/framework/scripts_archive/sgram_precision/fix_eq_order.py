"""Plan Section 162's equations put in reading order, as plan_numbers_check.py asks: 728dcac2 defined Eq. 560 (the
colour steps) in 162.1, Eq. 559 in 162.2 and Eq. 558 (the bytes) in 162.3. Eqs. 558 and 560 trade numbers, in every
reference to them, in section162.md and fig_sgram_level_precision.py (working files, rewritten here), in the plan's
Section 162 (made from HEAD's blob with the section replaced by section162.md) and in the README's row of the figure
script; the plan and the README are committed through a temporary index on top of main, main moved with the old HEAD
as guard, and written back only if the working file still equals HEAD's blob.

    python fix_eq_order.py MESSAGE_FILE [--update]     (from the repository's root)
"""
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = "notes/framework/scripts_archive/sgram_precision"
SECTION = f"{HERE}/section162.md"
FIG = f"{HERE}/fig_sgram_level_precision.py"
ME = f"{HERE}/fix_eq_order.py"
PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
REF = re.compile(r"(Eqs?\. \(?|\\tag\{)(558|560)(?=\D)")
README_OLD = "with the colour steps (Eqs. 559 and 560)"
README_NEW = "with the colour steps (Eqs. 558 and 559)"
ROW_AFTER = "| `sgram_precision/rewrap_md.py` |"
ROW = ("| `sgram_precision/fix_eq_order.py` | Section 162's Eqs. 558 and 560 trading numbers so that they rise in reading"
       " order, in the plan, the section's text, the figure script and its row here. | Historical |")


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=inp)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def swap(text):
    """558 and 560 traded in each reference; a range "Eqs. 558 to 560" stays as it is."""
    text = text.replace("Eqs. 558 to 560", "\x01")
    text = REF.sub(lambda m: m.group(1) + ("560" if m.group(2) == "558" else "558"), text)
    return text.replace("\x01", "Eqs. 558 to 560")


def rewrite(path):
    """The working file with its references swapped, once: refused if its tags already rise."""
    p = Path(path)
    raw = p.read_bytes()
    text = raw.decode("utf-8")
    new = swap(text)
    p.write_bytes(new.encode("utf-8"))
    return new.replace("\r\n", "\n")


def main():
    msg = Path(sys.argv[1]).read_text(encoding="utf-8")
    section = Path(SECTION).read_text(encoding="utf-8")
    tags = re.findall(r"\\tag\{(\d+)\}", section)
    if tags == ["560", "559", "558"]:
        section = rewrite(SECTION)
        rewrite(FIG)
    tags = re.findall(r"\\tag\{(\d+)\}", section)
    if tags != ["558", "559", "560"]:
        sys.exit(f"section162.md's tags are {tags}")
    head = git("rev-parse", "HEAD").decode().strip()
    before = {f: git("show", f"{head}:{f}") for f in (PLAN, README)}
    plan = before[PLAN].decode("utf-8")
    at = plan.find("\n## 162. ")
    if at < 0 or plan.count("\n## 162. ") != 1:
        sys.exit("plan: Section 162 not found once")
    blobs = {PLAN: (plan[:at + 1] + section.rstrip("\n") + "\n").encode("utf-8")}
    readme = before[README].decode("utf-8")
    if readme.count(README_OLD) != 1:
        sys.exit("README: the figure script's row not found once")
    lines = readme.replace(README_OLD, README_NEW).split("\n")
    k = [i for i, l in enumerate(lines) if l.startswith(ROW_AFTER)]
    if len(k) != 1:
        sys.exit("README: the rewrap row not found once")
    lines.insert(k[0] + 1, ROW)
    blobs[README] = "\n".join(lines).encode("utf-8")
    for f in (SECTION, FIG, ME):
        data = Path(f).read_bytes().replace(b"\r\n", b"\n")
        if b"\0" in data:
            sys.exit(f"{f}: NUL bytes, a stale read")
        blobs[f] = data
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
    git("update-ref", "-m", "commit: Section 162's equations in order", "refs/heads/main", c, head)
    for f in (PLAN, README):
        p = Path(f)
        work = p.read_bytes()
        if work.replace(b"\r\n", b"\n") != before[f]:
            print(f"{f}: the working file differs from HEAD's blob before the commit: left as it is")
            continue
        p.write_bytes(blobs[f].replace(b"\n", b"\r\n") if b"\r\n" in work else blobs[f])
    r = subprocess.run(["git", "reset", "-q", "--", *blobs.keys()], capture_output=True)
    print("index:", "refreshed" if r.returncode == 0 else r.stderr.decode(errors="replace").strip())
    print("main ->", c[:8])


if __name__ == "__main__":
    main()
