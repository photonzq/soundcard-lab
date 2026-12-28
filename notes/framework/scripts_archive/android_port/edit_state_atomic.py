"""Plan Section 159.55, claim 6: a program's state file is replaced in one step, written to a file beside it and renamed
over it, so that a reader never finds it empty while it is rewritten. Edits AppFiles.java, ProgramService.java and
RecorderService.java; every anchor must occur the stated number of times, else nothing is written; line endings kept.
Run from the repository's root."""
import sys
from pathlib import Path

EDITS = {
    "android/src/scm/app/AppFiles.java": [
        ("""    /** A small file's text, or "" if it cannot be read. */""",
         """    /**
     * Writes a program's state (state()), replacing the file in one step: the text goes to a file beside it, which is
     * then renamed over it, so that a reader finds the old state or the new one, never the empty file that a truncating
     * write leaves for a moment (framework_plan.md, Section 159.55, claim 6). A rename within one folder replaces the
     * target atomically on Linux's file systems; if it fails, the state is written in place as before.
     */
    static void writeState(File file, String text) {
        final File next = new File(file.getPath() + ".next");
        write(next, text, false);
        if (!next.renameTo(file)) write(file, text, false);
    }

    /** A small file's text, or "" if it cannot be read. */""", 1),
    ],
    "android/src/scm/app/ProgramService.java": [
        ("""AppFiles.write(files.state(program()), "running " + Process.myPid(), false);""",
         """AppFiles.writeState(files.state(program()), "running " + Process.myPid());""", 1),
        ("""AppFiles.write(files.state(name), "ended " + status, false);""",
         """AppFiles.writeState(files.state(name), "ended " + status);""", 1),
    ],
    "android/src/scm/app/RecorderService.java": [
        ("""AppFiles.write(state, "idle " + Process.myPid(), false);""",
         """AppFiles.writeState(state, "idle " + Process.myPid());""", 1),
        ("""AppFiles.write(state, "failed: the socket " + SOCKET + " could not be opened", false);""",
         """AppFiles.writeState(state, "failed: the socket " + SOCKET + " could not be opened");""", 1),
        ("""AppFiles.write(state, "running " + Process.myPid(), false);""",
         """AppFiles.writeState(state, "running " + Process.myPid());""", 1),
        ("""AppFiles.write(state, "ended " + status, false);""",
         """AppFiles.writeState(state, "ended " + status);""", 1),
    ],
}

out = {}
for path, edits in EDITS.items():
    data = Path(path).read_bytes().decode("utf-8")
    nl = "\r\n" if "\r\n" in data else "\n"
    for old, new, count in edits:
        o, n = old.replace("\n", nl), new.replace("\n", nl)
        if data.count(o) != count:
            sys.exit(f"{path}: anchor found {data.count(o)} times, nothing written: {old[:60]!r}")
        data = data.replace(o, n)
    out[path] = data
for path, data in out.items():
    Path(path).write_bytes(data.encode("utf-8"))
    print("written", path)
