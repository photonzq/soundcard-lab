"""framework_plan.md Section 38.8: the Linux package's check of the hang-up and Shut down, in place of the sentence that
it was still to be built, with both package checks' outputs in research_records/launcher_shutdown; and this script's
archive row. Run from the repository's root; it refuses to run twice.
"""
from pathlib import Path

PLAN = Path("notes/framework/framework_plan.md")
README = Path("notes/framework/scripts_archive/README.md")

OLD = """outright. The Linux package was not built yet: the Linux test computer was running a slip test of 50 openings of
1200 s.
"""
NEW = """outright. The Linux package passed its check in full as well: 3 s after the hang-up the launcher and the same engine and
gateway still ran and the page answered, `/shutdown` answered 200, the launcher ended 6.2 s after its start, the
engine printed `stopped` and the gateway logged `gateway stopped`, and nothing was ended outright
(`research_records/launcher_shutdown/package_check_linux.txt` and `package_check_windows.txt`).
"""

ROW = """| `launcher_shutdown/notes_shutdown_linux.py` | Plan Section 38.8: the Linux package's check of the hang-up and Shut down, and the two package checks' outputs as records. | Historical |
"""


def main():
    raw = PLAN.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    if NEW in s:
        raise SystemExit("already done")
    assert s.count(OLD) == 1
    s = s.replace(OLD, NEW)
    if crlf:
        s = s.replace("\n", "\r\n")
    PLAN.write_bytes(s.encode("utf-8"))
    raw = README.read_bytes()
    crlf = b"\r\n" in raw
    r = raw.decode("utf-8").replace("\r\n", "\n")
    anchor = "| `launcher_shutdown/notes_shutdown.py` |"
    i = r.index(anchor)
    j = r.index("\n", i) + 1
    r = r[:j] + ROW + r[j:]
    if crlf:
        r = r.replace("\n", "\r\n")
    README.write_bytes(r.encode("utf-8"))
    print("Section 38.8 updated and 1 row added")


if __name__ == "__main__":
    main()
