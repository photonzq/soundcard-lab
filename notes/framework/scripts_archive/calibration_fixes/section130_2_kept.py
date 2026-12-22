"""Plan Section 130.2 after the user's decision on the microphone case: the refusal stays for every curve, a microphone
file included. A microphone file overrides the pair's calibration and is imported after the ratio's input is cleared;
such a file usually holds no phase, so it cannot join the phase matching the ratio was imported for. The edit (edit_plan)
records that in the text and in Table 324's status column, and adds why a gain-only file cannot keep the phase match.
No number changes. The commit goes through a private index as commit_section130_2.py makes it: the plan and
scripts/README.md built from HEAD's text, this script from its working file, every committed blob checked, and the
shared index given the new blobs for these paths alone. The identity is the repository's own (git config).

  apply       edits the working plan and README
  prepare     writes the tree on HEAD and prints it with the diff's files
  finish T    commits tree T on the HEAD it was built from and moves main only from that HEAD

Run from the repository root.
"""
import os
import pathlib
import subprocess
import sys
import tempfile

PLAN = "notes/framework/framework_plan.md"
README = "notes/framework/scripts_archive/README.md"
SELF = "notes/framework/scripts_archive/calibration_fixes/section130_2_kept.py"
ANCHOR = "| `calibration_fixes/commit_section130_2.py` |"
ROW = ("| `calibration_fixes/section130_2_kept.py` | Plan Section 130.2 after the user's decision on the microphone "
       "case: the refusal kept for every curve, the user's reason, why a gain-only file cannot keep the phase match, "
       "and Table 324's status column; with its own commit through a private index. Arguments: `apply`, `prepare`, "
       "`finish T`. Run from the repository's root. | Historical |\n")
MSG = ("Plan Section 130.2: the user kept the refusal for every curve on a ratio's unity input, a microphone file "
       "included: a microphone file overrides the pair's calibration and is imported after the ratio's input is "
       "cleared, since such a file usually holds no phase and cannot join the pair's phase matching; Table 324's status "
       "column and the text record the decision\n")
STATE = pathlib.Path(".git") / "section130_2_kept_head"

EDITS = [
    # the microphone paragraph from its sentence on the old code to its end, wrapped as one stretch
    ("before the fix therefore did what the user would want, and the refusal as built blocks a legitimate step. After two\ninputs are matched by the splitter's ratio, a measurement microphone with its own file cannot go onto the unity input\nwithout clearing input 1, which gives up the match. Composing would be wrong for it: input 1's correction\n$1/(R\\,M)$ would make input 1 read $v\\,C_2/M$, a microphone's correction on an input with no microphone. The gateway\ntells the kinds apart only by the page's label. The page sends `mic` for a `.cal` file or a file with a sensitivity\nline (`micFile` in `calibration.js`), `loopback` for FRA and loopback curves, and `csv` for any other file, which may\nhold a sensor's response or an input's own. The check of the refusal uses a microphone file (Table 326), so it holds\nthe refusal as built and will change with the user's decision.\n",
     "before the fix therefore kept the two inputs matched in gain, and the refusal as built stops that step. After two inputs\nare matched by the splitter's ratio, a measurement microphone with its own file cannot go onto the unity input without\nclearing input 1, which gives up the match. The match in phase is another matter. A microphone file usually holds gain\nalone, so its equaliser is built from peaking and shelving sections, whose phase is the one that goes with their gain;\nthat is the microphone's phase only if the microphone is minimum phase. Input 2 then carries a phase that input 1 does\nnot, and the pair's phase match holds only as far as that assumption does. Composing would be wrong for it: input 1's\ncorrection $1/(R\\,M)$ would make input 1 read $v\\,C_2/M$, a microphone's correction on an input with no microphone. The\ngateway tells the kinds apart only by the page's label. The page sends `mic` for a `.cal` file or a file with a\nsensitivity line (`micFile` in `calibration.js`), `loopback` for FRA and loopback curves, and `csv` for any other file,\nwhich may hold a sensor's response or an input's own. The check of the refusal uses a microphone file (Table 326) and\nholds the refusal as built, which the user kept.\n"),
    # the decision
    ("The user accepted the refusal as built, on the account of this section before the microphone case was worked out.\nThat case was found while writing this justification; whether a microphone file may go onto the unity input, the\nthird or fourth row of Table 324, is the user's decision.",
     "The user first accepted the refusal on the account of this section before the microphone case was worked out, and\nkept it for every curve, the microphone file included, once that case was set out. A microphone file is to override\nthe pair's calibration rather than join it, and importing it after clearing the ratio's input is acceptable. Such a\nfile usually holds no phase, so it cannot take part in the phase matching that the ratio was imported for, and\ncalibrating the pair further with it makes no sense. The second row of Table 324 is therefore the one built and kept;\nthe third and fourth stay unbuilt."),
    ('| Replace, as before the fix | Right: the inputs stay matched and the microphone is corrected |',
     '| Replace, as before the fix | Matched in gain, the microphone corrected; matched in phase only as far as the microphone is minimum phase |'),
    ('| Blocks a microphone on the unity input | Built; accepted by the user before the microphone case was found |',
     "| Blocks a microphone on the unity input until the ratio's input is cleared | Built; kept by the user's decision, the microphone file included |"),
    ("| A `csv` file is refused even when it holds a sensor's response | Not built; the user's choice |",
     "| A `csv` file is refused even when it holds a sensor's response | Not built: the user kept the refusal |"),
    ("a `csv` file must be taken as one kind or the other | Not built; the user's choice |",
     'a `csv` file must be taken as one kind or the other | Not built: the user kept the refusal |'),
]


def edit_plan(text):
    if "kept it for every curve, the microphone file included" in text:
        raise SystemExit("the plan already holds this edit")
    for old, new in EDITS:
        if text.count(old) != 1:
            raise SystemExit(f"not found once: {old[:70]!r}")
        text = text.replace(old, new)
    return text


def edit_readme(text):
    if "section130_2_kept.py" in text:
        raise SystemExit("the README already has this row")
    lines = text.splitlines(keepends=True)
    at = [i for i, line in enumerate(lines) if line.startswith(ANCHOR)]
    if len(at) != 1:
        raise SystemExit("the README's commit_section130_2.py row was not found once")
    lines.insert(at[0] + 1, ROW)
    return "".join(lines)


def git(*args, data=None, env=None):
    r = subprocess.run(["git", "--no-optional-locks", *args], input=data, capture_output=True, env=env)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args[:3])} failed: {r.stderr.decode(errors='replace')}")
    return r.stdout


def lf(b):
    if b"\0" in b:
        raise SystemExit("a NUL byte: the file was read stale")
    return b.replace(b"\r\n", b"\n")


def apply():
    for path, edit in ((PLAN, edit_plan), (README, edit_readme)):
        p = pathlib.Path(path)
        raw = p.read_bytes()
        crlf = b"\r\n" in raw
        text = edit(lf(raw).decode("utf-8"))
        p.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))
        print("edited", path)


def wanted(head):
    head_text = lambda p: git("cat-file", "-p", f"{head}:{p}").decode("utf-8")
    return {PLAN: edit_plan(head_text(PLAN)).encode("utf-8"), README: edit_readme(head_text(README)).encode("utf-8"),
            SELF: lf(pathlib.Path(SELF).read_bytes())}


def blob(data):
    return git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()


def prepare():
    head = git("rev-parse", "HEAD").decode().strip()
    want = wanted(head)
    with tempfile.TemporaryDirectory() as tmp:
        env = dict(os.environ, GIT_INDEX_FILE=str(pathlib.Path(tmp) / "index"))
        git("read-tree", head, env=env)
        for path, data in want.items():
            git("update-index", "--add", "--cacheinfo", f"100644,{blob(data)},{path}", env=env)
        tree = git("write-tree", env=env).decode().strip()
    STATE.write_text(head + "\n")
    print("tree", tree, "on", head[:8])
    print(git("diff-tree", "-r", "--stat=150", head, tree).decode())


def finish(tree):
    head = STATE.read_text().strip()
    now = git("rev-parse", "HEAD").decode().strip()
    if now != head:
        raise SystemExit(f"main moved from {head[:8]} to {now[:8]}: prepare again")
    new = git("commit-tree", tree, "-p", head, "-F", "-", data=MSG.encode()).decode().strip()
    git("update-ref", "refs/heads/main", new, head)
    for path, data in wanted(head).items():
        if git("cat-file", "-p", f"{new}:{path}") != data:
            raise SystemExit(f"committed blob of {path} differs from its text")
        git("update-index", "--add", "--cacheinfo", f"100644,{blob(data)},{path}")
    STATE.unlink()
    print("commit", new[:8])


if __name__ == "__main__":
    if len(sys.argv) == 2 and sys.argv[1] == "apply":
        apply()
    elif len(sys.argv) == 2 and sys.argv[1] == "prepare":
        prepare()
    elif len(sys.argv) == 3 and sys.argv[1] == "finish":
        finish(sys.argv[2])
    else:
        raise SystemExit(__doc__)
