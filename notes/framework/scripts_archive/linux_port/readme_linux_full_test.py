"""The scripts archive's index: the rows of the Linux warning fixes and the full test run, after the rows of the lock-in
stream's fix in linux_port/. insert_rows(text) works on the index's text; run as a script it edits the index in place.
Run from the repository's root."""
import pathlib

ANCHOR = "| `linux_port/commit_lockin_stream_24.py` |"
ROWS = [
    ("fix_linux_warnings.py", "The Linux build's compiler warnings fixed where they arise: `add_ipv6` defined on Windows only, where it is called (`net`); `rec_trigger_check`'s stand-in engine refusing a mapping's name too long for the state's field instead of cutting it (`rec`). Argument: net or rec. Run from the repository root.", "Historical"),
    ("commit_linux_warnings.py", "Commits one fix of `fix_linux_warnings.py` (net or rec), each blob from an ordinary read of the file and keeping its mode, through a temporary index. Run from the repository root.", "Historical"),
    ("linux_full_test.sh", "Every test on the Linux test computer one after another: the development build from scratch with its checks (every compiler warning counted), the end-to-end suite (`e2e_suite_linux.sh`), the package built and checked (`packaging/package_check_linux.py`, whose launcher runs `fft_wisdom`); a status file beside the logs. Arguments: the log folder, the tools folder.", "Printed, logs in the folder"),
    ("readme_linux_full_test.py", "These rows. Run from the repository root.", "Historical"),
]


def insert_rows(text):
    if "linux_port/linux_full_test.sh" in text:
        raise SystemExit("the rows are there already")
    lines = text.split("\n")
    at = [i for i, l in enumerate(lines) if l.startswith(ANCHOR)]
    if len(at) != 1:
        raise SystemExit("the anchor row not found once")
    rows = [f"| `linux_port/{n}` | {w} | {st} |" for n, w, st in ROWS]
    return "\n".join(lines[:at[0] + 1] + rows + lines[at[0] + 1:])


if __name__ == "__main__":
    p = pathlib.Path("notes/framework/scripts_archive/README.md")
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    t = insert_rows(raw.decode("utf-8").replace("\r\n", "\n"))
    p.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print(len(ROWS), "rows")
