"""Plan Section 147.6, the fixes as built (section147_6.md here), placed after Section 147; interfaces.md, Sections 8.3,
8.13 (new), 13.8, 36.2 to 36.4 and 36.7; preset_file_format.md, Sections 1, 2, 5.4, 6.3, 7.4 and 7.5; and this folder's
rows in scripts_archive/README.md. Each edit is a function of a file's text, so that the same edits apply to the working
files (no option) and, with --commit, to HEAD's blobs, committed with the scripts through a temporary index on top of
main (update-ref with the old HEAD as guard); other sessions' uncommitted edits stay out. Run from the repository's
root:

    python <this file>            (writes the edits into the working files)
    python <this file> --commit MESSAGE_FILE
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path.cwd()
PLAN = "notes/framework/framework_plan.md"
IFACE = "notes/framework/interfaces.md"
FORMAT = "notes/framework/preset_file_format.md"
README = "notes/framework/scripts_archive/README.md"
HERE = "notes/framework/scripts_archive/preset_robustness"
SCRIPTS = [f"{HERE}/section147_6.md", f"{HERE}/notes_section147_built.py", f"{HERE}/commit_files.py",
           f"{HERE}/build_targets.ps1", f"{HERE}/check_commit.ps1", f"{HERE}/fix_c_rows_once.py",
           f"{HERE}/fix_e_calibration_paths.py"]


def replace_once(text, old, new, where):
    n = text.count(old)
    if n != 1:
        sys.exit(f"{where}: anchor found {n} times: {old.splitlines()[0][:70]}")
    return text.replace(old, new)


def plan_edit(text):
    sub = (REPO / f"{HERE}/section147_6.md").read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n") + "\n"
    if "### 147.6 " in text:
        sys.exit("plan: a Section 147.6 is there already")
    i = text.index("## 147. ")
    j = text.find("\n## ", i + 8)
    if j < 0:
        return text.rstrip("\n") + "\n\n" + sub
    return text[:j + 1] + sub + "\n" + text[j + 1:]


IFACE_EDITS = [
    ("""remote page asked for, until the reply is sent, and the reply is among the answer's `messages`. A page message may be
1 MiB, on the WebSocket and on that route (it was 64 KiB): room for a request of some thousands of points, about 80 kB
for a gated impulse response's 1800.
""",
     """remote page asked for, until the reply is sent, and the reply is among the answer's `messages`. A page message may be
1 MiB, on the WebSocket and on that route (it was 64 KiB): room for a request of some thousands of points, about 80 kB
for a gated impulse response's 1800. Like every JSON the gateway reads, it may nest 64 levels at most, the message's
own object the first (framework_plan.md, Section 147.5, fix A); a deeper one is dropped as no message.
"""),
    ("""input", "amplitude limits: 0 to 1 FS", "overlap out of range" or, for a source, "1 to 4 tones". A reply holds at most 31
""",
     """input", "amplitude limits: 0 to 1 FS", "overlap out of range" or, for a source, "1 to 4 tones"; and since
framework_plan.md, Section 147.5, "time constant at most 10000 s", "mean longer than 2^26 frames" (a synchronous mean)
and "period: power of 2, 16 to 2^24" (a periodic noise's or a multitone's). A reply holds at most 31
"""),
    ("""## 9. Colours and fonts of the page
""",
     """### 8.13 An error inside the gateway

The gateway catches a C++ exception at four boundaries (framework_plan.md, Section 147.5, fix E): a task (`gw_spawn`),
a page message, an HTTP request (a route) and a pass of the main loop. What threw is abandoned and the gateway goes
on: a task ends, a message ends where it was, a request is answered 500 with the text "Not done: " and the error's
words, and the main loop goes on with its next pass. The console has one line, "WHERE stopped on an error and was
abandoned; the gateway goes on: WHAT", the same words at most once in 10 s. A preset's load that stops on an error is
answered as a refused load (Section 36.4). A stack overflow and a corrupted heap cannot be caught; the paths to them
that framework_plan.md, Section 147, found are closed where they start.

## 9. Colours and fonts of the page
"""),
    ("""list, and the report names the others in a note.
""",
     """list, and the report names the others in a note. The pattern is matched in one pass that goes back only to the last
`*`, so that its time grows with the name's length times its own.

What a file may hold is bounded (framework_plan.md, Sections 147.5 and 147.6): at most 16 MiB, a larger file being left
out of the list and refused unread; JSON nested 64 levels at most; the lock-in's first 8 demodulators, 2 PLLs and 2
fast demodulators, the items past them skipped with one line of the report; a row, an input or a control named twice
in one object loaded once, from its first entry, with one line for the others. A source's `burst_period` and
`burst_on` go to the gateway as a message of their own after the source's: numbers set the bursts, a period of 0 or
`null` turns them off, and a source that leaves both out keeps them; a source that is off keeps them, and they start
with it.
"""),
    ("""`snapshots/NAME/preset.json` the same without spaces |""",
     """`snapshots/NAME/preset.json` the same without spaces; 404 with the reason for a file larger than 16 MiB |"""),
    ("""and the refusals beginning "Not
saved", "Not deleted", "Not loaded" or "A preset is loading".""",
     """and the refusals beginning "Not
saved", "Not deleted", "Not loaded" or "A preset is loading". A load from the list refuses a file larger than
16 MiB ("Not loaded: NAME is larger than 16 MiB, the most a preset may be."), and a load that stops on an error inside
the gateway ends with "Not loaded: NAME stopped on an error (WHAT); what it set before stays." and takes the next load
(Section 8.13)."""),
    ("""back, the example's eight demodulators, the skips, the patterns, a snapshot's preset, Delete); plan, Section 86.17.
""",
     """back, the example's eight demodulators, the skips, the patterns, a snapshot's preset, Delete); plan, Section 86.17.
A malformed file's paths (plan Section 147): `preset_check.cpp`'s `check_nesting_limit`, `check_bounded_work`,
`check_preset_size`, `check_exception_boundary` and `check_sources_start`; `arb_table_check.cpp`'s `check_rf64_walk`
and `check_table_file_extent`; `arb_stream_check.cpp`'s rates; `calibration_check.cpp`'s name outside the code page;
the engine's `dsp_checks.cpp` (`check_lockin_limits`) and `command_checks.cpp` (`check_period_limit`); plan,
Section 147.6.
"""),
]

FORMAT_EDITS = [
    ("""does not appear has most likely a fault in its text (Section 2).""",
     """does not appear has most likely a fault in its text (Section 2). A file larger than 16 MiB is left out as well, and
a load from the list refuses it (framework_plan.md, Section 147.5)."""),
    ("""A file whose text is refused is answered on the reply line with "Not loaded: the file is not JSON." when loaded from""",
     """- **At most 64 levels of nesting.** Each object or list inside another counts as a level, the file's own object the
  first; a file nested deeper is refused whole, as one that is not JSON. A saved preset needs far fewer.

A file whose text is refused is answered on the reply line with "Not loaded: the file is not JSON." when loaded from"""),
    ("""Generator page when the source is switched on. Only Sources 1 to 6 take either.""",
     """Generator page when the source is switched on. Only Sources 1 to 6 take either. A WAV or RF64 table file is read only
up to the end of its data, and one whose data holds more frames than a table takes (4 194 304, about 87 s at 48 kHz)
is refused before it is read. A played file may state a sample rate from 1 Hz to 10 MHz; one outside is refused when
the source is switched on (framework_plan.md, Section 147.5)."""),
    ("""- **The first match in the list is taken**, so a pattern that is too wide may take another device: `*` alone takes""",
     """- **A pattern is matched in one pass** that goes back only to the last `*`, so that a pattern of many `*` takes no
  longer than its length times the name's.
- **The first match in the list is taken**, so a pattern that is too wide may take another device: `*` alone takes"""),
    ("""| `burst_period`, `burst_on` | Seconds: the bursts' period and on time |""",
     """| `burst_period`, `burst_on` | Seconds: the bursts' period and on time. They are sent after the source's other fields, so that a source that is off keeps them and they start with it. A period of 0 or `null` turns the bursts off; a source that leaves both out keeps its bursts |"""),
    ("""### 7.5 Lock-in
""",
     """A row named twice in `signals`, `filters` or `modulation`, or in the `paths` section's `tables` or `playback`
(names compared without regard to case), is loaded once, from its first entry; the report has one line for the
others.

### 7.5 Lock-in
"""),
    ("""### 7.6 Meters
""",
     """Items past these counts, a ninth demodulator or a third PLL or fast demodulator, are skipped with one line of the
report.

### 7.6 Meters
"""),
]

ROWS_AFTER = "| `preset_robustness/notes_section147.py` |"
ROWS = [
    "| `preset_robustness/section147_6.md` | The text of plan Section 147.6: the fixes as built, Table 349 (each path of "
    "Table 348 after the fixes), the corrections to Sections 147.3 and 147.4, and what the fixes leave. | Plan Section "
    "147.6 |",
    "| `preset_robustness/notes_section147_built.py` | Plan Section 147.6 after Section 147; interfaces.md, Sections 8.3, "
    "8.13, 13.8, 36.2 to 36.4 and 36.7; preset_file_format.md, Sections 1, 2, 5.4, 6.3, 7.4 and 7.5; these rows. Each "
    "edit a function of the text; `--commit` commits HEAD's blobs with the edits and the scripts through a temporary "
    "index. Run from the repository's root. | Historical |",
    "| `preset_robustness/commit_files.py` | Commits the files named, as read, on top of main through a temporary index, "
    "every other file as HEAD has it; NUL bytes refused, line endings through git's own conversion. Used for each of "
    "Section 147's fixes. Arguments: a message file and the files. | Reusable |",
    "| `preset_robustness/build_targets.ps1` | Builds named targets in the build folders build.ps1 configured, without "
    "configuring them again (build.ps1 puts the commit's hash into the version, so that every file compiles again after "
    "a commit), with four jobs, since the Drive checkout fails reads when many compilers read at once. Arguments: "
    "`-Project gateway` or `engine`, `-Targets`. | Reusable |",
    "| `preset_robustness/check_commit.ps1` | Builds a commit from an export on C: in build folders of its own and runs "
    "build.ps1 -RunChecks on it: every engine, gateway and page check on exactly what is committed, apart from other "
    "sessions' uncommitted files in the Drive checkout. Arguments: `-Repo`, `-Commit`, `-Log`. | Reusable |",
    "| `preset_robustness/fix_c_rows_once.py` | Fix C in `gateway/src/preset.cpp`: a row named twice in the "
    "Generator's signals, filters or modulation or in the paths' tables or played files loaded once, with one report "
    "line for the others. Run from the repository's root. | Historical |",
    "| `preset_robustness/fix_e_calibration_paths.py` | Fix E in `gateway/src/calibration.cpp`: the folder and the "
    "names in it through fs_path and fs_text, and the folder's walk with an error code. Run from the repository's "
    "root. | Historical |",
]


def iface_edit(text):
    if "### 8.13 An error inside the gateway" in text:
        sys.exit("interfaces.md: Section 8.13 is there already")
    for old, new in IFACE_EDITS:
        text = replace_once(text, old, new, "interfaces.md")
    return text


def format_edit(text):
    for old, new in FORMAT_EDITS:
        text = replace_once(text, old, new, "preset_file_format.md")
    return text


def readme_edit(text):
    lines = text.split("\n")
    if ROWS[0] in lines:
        sys.exit("README: the rows are there already")
    at = [k for k, ln in enumerate(lines) if ln.startswith(ROWS_AFTER)]
    if len(at) != 1:
        sys.exit("README: the anchor row not found once")
    lines[at[0] + 1:at[0] + 1] = ROWS
    return "\n".join(lines)


EDITS = {PLAN: plan_edit, IFACE: iface_edit, FORMAT: format_edit, README: readme_edit}


def git(*args, env=None, inp=None):
    r = subprocess.run(["git", *args], cwd=REPO, env=env, input=inp, capture_output=True)
    if r.returncode:
        sys.exit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def write_working():
    for path, fn in EDITS.items():
        p = REPO / path
        raw = p.read_bytes().decode("utf-8")
        crlf = "\r\n" in raw
        out = fn(raw.replace("\r\n", "\n"))
        p.write_bytes((out.replace("\n", "\r\n") if crlf else out).encode("utf-8"))
        print("written", path)


def commit(message_file):
    head = git("rev-parse", "HEAD").decode().strip()
    blobs = {path: fn(git("show", f"{head}:{path}").decode("utf-8")).encode("utf-8") for path, fn in EDITS.items()}
    for f in SCRIPTS:
        blobs[f] = (REPO / f).read_bytes().replace(b"\r\n", b"\n")
    for f, data in blobs.items():
        if b"\0" in data:
            sys.exit(f"{f}: NUL bytes, a stale read")
    fd, idx = tempfile.mkstemp(prefix="scm-index-")
    os.close(fd)
    os.remove(idx)
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    git("read-tree", head, env=env)
    for f, data in blobs.items():
        sha = git("hash-object", "-w", "--stdin", f"--path={f}", inp=data).decode().strip()
        git("update-index", "--add", "--cacheinfo", f"100644,{sha},{f}", env=env)
    tree = git("write-tree", env=env).decode().strip()
    msg = Path(message_file).read_text(encoding="utf-8")
    c = git("commit-tree", tree, "-p", head, "-F", "-", inp=msg.encode()).decode().strip()
    git("update-ref", "-m", "commit: plan Section 147.6", "refs/heads/main", c, head)
    os.remove(idx)
    print(head[:8], "->", c[:8])
    print(git("diff", "--stat", head, c).decode())


def main():
    if "--commit" in sys.argv[1:]:
        commit(sys.argv[sys.argv.index("--commit") + 1])
    else:
        write_working()


if __name__ == "__main__":
    main()
