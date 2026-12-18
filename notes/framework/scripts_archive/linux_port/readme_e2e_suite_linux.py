"""The scripts archive's index: the rows of e2e_suite_linux.sh after run_checks_linux.sh's. insert_rows(text) works on the
index's text; run as a script it edits the index in place. Run from the repository's root."""
import pathlib

ANCHOR_START = "| `linux_port/run_checks_linux.sh` |"
ROWS = [
    ("e2e_suite_linux.sh", "The end-to-end suite on the Linux test computer: PipeWire's default sink and source switched to the USB interface's for the run and put back after (also on failure), `run_checks_linux.sh` over every Python check, then `options_check.py` with the programs' paths, a status file beside the logs. Arguments: the log folder, the runner, optionally the Python program.", "Printed, one log per check"),
    ("notes_e2e_6791e2f.py", "Plan Section 37.5: the suite's run at 6791e2fd on the USB interface's loop, 45 of 56 passing and why the ten fail; Section 89.8's estimate of the PipeWire path corrected with the loop's gain in exclusive mode. Run from the repository root.", "Historical"),
    ("commit_e2e_6791e2f.py", "Commits these files, each blob from an ordinary read of the file and keeping its mode, the index as HEAD's plus these rows, through a temporary index. Run from the repository root.", "Historical"),
    ("readme_e2e_suite_linux.py", "These rows. Run from the repository root.", "Historical"),
]


def insert_rows(text):
    if "linux_port/e2e_suite_linux.sh" in text:
        raise SystemExit("the row is there already")
    lines = text.split("\n")
    at = [i for i, l in enumerate(lines) if l.startswith(ANCHOR_START)]
    if len(at) != 1:
        raise SystemExit("the runner's row not found once")
    rows = [f"| `linux_port/{n}` | {w} | {st} |" for n, w, st in ROWS]
    return "\n".join(lines[:at[0] + 1] + rows + lines[at[0] + 1:])


if __name__ == "__main__":
    p = pathlib.Path("notes/framework/scripts_archive/README.md")
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    t = insert_rows(raw.decode("utf-8").replace("\r\n", "\n"))
    p.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print(len(ROWS), "rows")
