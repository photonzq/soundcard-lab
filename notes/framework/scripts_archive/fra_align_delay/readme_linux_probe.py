"""The scripts archive's index: the rows of the Linux loop's checks of the pilot (framework_plan.md, Section 89.8),
after the rows of the pilot's widened search, and the row of section89_8.md saying the text was rewritten with what
the probe found. insert_rows(text) works on the index's text; run as a script it edits the index in place. Run from
the repository's root."""
import pathlib

ROWS = [
    ("linux_search_check.sh", "On the Linux test computer: the build with its checks, then the FRA's stepped live checks (`fra_live_check`, `fra_partial_live_check`, `fra_points_live_check`) on the USB interface's loop through PipeWire, whose default sink and source are switched to the interface's for the checks and put back after. Logs and a status file in the folder given. They failed there with the search widened, which the probe below explains.", "Historical"),
    ("linux_path_probe.py", "With an engine running, Align delay (code 79) plays a 1 s pilot; the probe copies the rendered output and both inputs, finds the pilot in the output and correlates it with each input over every lag, printing the peak's lag, its quality against $6/\\sqrt{N}$, the largest correlation elsewhere and the input's rms in 0.5 s steps. Run on the computer under test from the repository's frontend folder.", "Historical"),
    ("linux_path_probe.sh", "Runs a probe script (by default `linux_path_probe.py`) on the Linux test computer: PipeWire's default sink and source switched to the USB interface's and put back after, the engine started in shared mode as the live checks start it, the probe run, the engine stopped.", "Historical"),
    ("linux_align_probe.py", "Section 89's remedy tried on a weak path: Align delay of the time given (3 s by default), the delay kept read back, then a stepped run of 8 points that uses it and plays no pilot. Run on the computer under test from the repository's frontend folder, through `linux_path_probe.sh`.", "Historical"),
    ("notes_linux_probe.py", "Replaces plan Section 89.8 with `section89_8.md` as rewritten: the path measured, the pilot too weak rather than late, Align delay of 3 s then a stepped run passed, the widened search's premise corrected. Run from the repository root.", "Historical"),
    ("commit_linux_probe.py", "Commits these files with each blob written from an ordinary read of the file, the index as HEAD's plus these rows, through a temporary index. Run from the repository root.", "Historical"),
    ("readme_linux_probe.py", "These rows. Run from the repository root.", "Historical"),
]
ANCHOR = "| `fra_align_delay/readme_pilot_search.py` | These rows. Run from the repository root. | Historical |\n"
OLD_89_8 = "| `fra_align_delay/section89_8.md` | The text of plan Section 89.8, as inserted. | Plan |\n"
NEW_89_8 = ("| `fra_align_delay/section89_8.md` | The text of plan Section 89.8, as inserted, then as rewritten with what "
            "the Linux loop's probe found (`notes_linux_probe.py`). | Plan |\n")


def insert_rows(text):
    if "fra_align_delay/readme_linux_probe.py" in text:
        raise SystemExit("the rows are there already")
    if text.count(ANCHOR) != 1 or text.count(OLD_89_8) != 1:
        raise SystemExit("the anchor rows not found once")
    rows = "".join(f"| `fra_align_delay/{n}` | {w} | {st} |\n" for n, w, st in ROWS)
    return text.replace(OLD_89_8, NEW_89_8).replace(ANCHOR, ANCHOR + rows)


if __name__ == "__main__":
    p = pathlib.Path("notes/framework/scripts_archive/README.md")
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    t = insert_rows(raw.decode("utf-8").replace("\r\n", "\n"))
    p.write_bytes((t.replace("\n", "\r\n") if crlf else t).encode("utf-8"))
    print(len(ROWS), "rows")
