"""Commits plan Section 164 ("Recording gain and a louder WAV for playback in other programs", 164.1 to 164.3, Eq. 564,
Table 387) and its references [M24] to [M27] as they stand in the working copy of notes/framework/framework_plan.md, at
the user's word, without the other uncommitted parts of that file (another session's Section 165 and its references
[W31] to [W35] and [WB4] to [WB6], which it commits itself).

The working file's differences from HEAD must all be insertions. Each inserted block is taken or left whole: the block of
[M24] to [M27] is taken; the block that holds "## 164." is taken up to the line before "## 165." (blank lines before it
dropped); a block whose references are [W..] or [WB..] is left; any other block stops the script. The built text is then
checked to differ from HEAD by exactly the taken lines. Its blob goes through git's own conversion (hash-object --path),
is checked against the text and for NUL bytes, and is committed through a private index on the HEAD read at the start;
main moves only from that HEAD; the shared index then takes the new blob for this path.

    python commit_section_164.py <repository root> <private index path>
"""
import difflib
import os
import subprocess
import sys
import time

ROOT, PRIVATE = sys.argv[1], sys.argv[2]
PLAN = "notes/framework/framework_plan.md"
MSG = ("Plan Section 164: recording gain and a louder WAV for playback in other programs (164.1 what sets the level, "
       "164.2 where other recorders and editors put the gain, 164.3 a separate listening copy, proposed), with Eq. 564, "
       "Table 387 and the references [M24]-[M27], committed as it stood in the working copy, at the user's word; the "
       "working copy's other uncommitted parts of the plan are left out")


def git(*args, env=None, data=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], cwd=ROOT, env=env, input=data, capture_output=True)
    if r.returncode != 0:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def main():
    old = git("rev-parse", "HEAD").decode().strip()
    head = git("show", f"{old}:{PLAN}").decode("utf-8").replace("\r\n", "\n")
    work = open(os.path.join(ROOT, PLAN), encoding="utf-8", newline="").read().replace("\r\n", "\n")
    H, W = head.split("\n"), work.split("\n")
    out, taken, left = [], [], []
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, H, W, autojunk=False).get_opcodes():
        if op == "equal":
            out += H[i1:i2]
            continue
        if op != "insert":
            sys.exit(f"{op} at HEAD's lines {i1 + 1}-{i2}: only insertions are expected")
        block = W[j1:j2]
        refs = [line for line in block if line.startswith("- [")]
        if refs and all(line.startswith("- [M2") for line in refs):
            out += block
            taken.append(f"references {refs[0][2:7]} to {refs[-1][2:7]} ({len(block)} lines)")
        elif any(line.startswith("## 164. ") for line in block):
            cut = next((k for k, line in enumerate(block) if line.startswith("## 165. ")), len(block))
            part = block[:cut]
            while cut < len(block) and part and part[-1] == "":
                part.pop()
            out += part
            taken.append(f"Section 164 ({len(part)} lines)")
            if cut < len(block):
                left.append(f"Section 165 and after ({len(block) - len(part)} lines)")
        elif refs and all(line.startswith("- [W") for line in refs):
            left.append(f"references {refs[0][2:8]} to {refs[-1][2:8]} ({len(block)} lines)")
        else:
            sys.exit(f"an insertion at the working file's line {j1 + 1} is neither Section 164's nor known: {block[:2]}")
    text = "\n".join(out)
    if "## 164. Recording gain" not in text or "## 165." in text or "- [M27]" not in text or "- [W31]" in text:
        sys.exit("the built text does not hold Section 164 and [M24]-[M27] alone")
    added = sum(1 for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, H, out, autojunk=False).get_opcodes()
                if op != "equal" for _ in range(j2 - j1))
    print("taken:", "; ".join(taken), "| left:", "; ".join(left) or "none", f"| {added} lines added to HEAD's text")
    copy = os.path.join(os.path.dirname(os.path.abspath(PRIVATE)), "plan_164.md")
    open(copy, "w", encoding="utf-8", newline="").write(text)
    env = dict(os.environ, GIT_INDEX_FILE=PRIVATE)
    blob = git("hash-object", "-w", "--path", PLAN, copy, env=env).decode().strip()
    stored = git("cat-file", "-p", blob, env=env)
    if stored != text.encode("utf-8") or b"\0" in stored:
        sys.exit("the blob differs from the built text")
    git("read-tree", old, env=env)
    git("update-index", "--add", "--cacheinfo", f"100644,{blob},{PLAN}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    new = git("commit-tree", tree, "-p", old, "-m", MSG, env=env).decode().strip()
    git("update-ref", "refs/heads/main", new, old)
    for attempt in range(10):
        r = subprocess.run(["git", "--no-optional-locks", "update-index", "--add", "--cacheinfo",
                            f"100644,{blob},{PLAN}"], cwd=ROOT, capture_output=True)
        if r.returncode == 0:
            break
        time.sleep(3)
    else:
        sys.exit(f"main moved to {new[:8]}, but the shared index could not be written: {r.stderr.decode().strip()}")
    print(f"main {old[:8]} -> {new[:8]}")


if __name__ == "__main__":
    main()
