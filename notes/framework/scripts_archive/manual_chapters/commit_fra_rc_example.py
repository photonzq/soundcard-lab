"""The commit of the manual's frequency-response and curve-fit examples from a real measurement, as the user chose
(2026-12-29: no room response for them, a real measurement from 100 Hz to 60 kHz with the automatic level and the
automatic refinement): Chapter 9's page, setup, list, exported Magnitude and Curve fit pictures retaken on an RC network
wired from an interface's output 1 to its input 1, a new figure of the Stimulus level, the captions with the run's
numbers, the impulse and gate pictures kept from the room with captions of their own; Chapter 24's example of a real
fit, its sentence on undamped resonances without the room's; the source map and the manual's README; fra_pictures.py
with its helpers, this script and their rows. Through a temporary index (main's tree with these paths alone replaced);
main moves only if no other commit came first.

The text files are committed as the working files only if HEAD still holds what their last commits wrote. The
pictures are committed as their bytes, checked against the SHA-1 of the take's files first, since git and the Drive
can read a picture's stale bytes. The archive's index is HEAD's version with these rows put in after Chapter 9's first
script's row, and the working index gets the same rows afterwards.

Run from the repository's root:
    python notes/framework/scripts_archive/manual_chapters/commit_fra_rc_example.py
"""
import hashlib
import os
import subprocess
import tempfile

# the commit that last wrote each edited text file
BASES = {
    "notes/manual/ch09_fra_page.md": "89276197",
    "notes/manual/ch24_curve_fit.md": "9815099e",
    "notes/manual/source_map.md": "89276197",
    "notes/manual/README.md": "9815099e",
}
# the pictures and the first ten characters of the SHA-1 of the take's files (copy_figures.py printed them)
PICTURES = {
    "notes/manual/figures/ch09_page.png": "bc1bbd9d96",
    "notes/manual/figures/ch09_setup.png": "b10af43b73",
    "notes/manual/figures/ch09_list.png": "d964a415b3",
    "notes/manual/figures/ch09_fit.png": "395ca53552",
    "notes/manual/figures/ch09_export_magnitude.png": "5228eca083",
    "notes/manual/figures/ch09_export_drive.png": "ead813cc68",
}
INDEX = "notes/framework/scripts_archive/README.md"
NEW_TEXT = ["notes/framework/scripts_archive/manual_chapters/" + name for name in (
    "fra_pictures.py", "ch09_rc_numbers.py", "ch09_header_crop.py", "copy_figures.py", "commit_fra_rc_example.py")]

ROW_AFTER = "| `manual_chapters/ch09_screenshots.py` |"
ROWS = (
    "| `manual_chapters/fra_pictures.py` | Pictures of the FRA page from a real measurement, for the manual or any later "
    "example: on a gateway already running (`--url`), or on another computer reached by SSH (`--ssh`), where it starts "
    "an engine and a gateway of their own instance from the installed package, both streams on one interface in "
    "exclusive mode at one rate, reaches the gateway through an SSH tunnel and stops both programs at the end; it "
    "starts nothing while an engine or a gateway runs there. On the page it sets the method, the input, the band, the "
    "points, the level or the automatic level, the refinement and Normalize; it waits past the interface's usual slips "
    "(`--quiet-start`), clears the streams' counters (`--clear-counters`), runs, and starts again from scratch when the "
    "input's runs of exact zeros grew during the run (`--slip-retries`); with `--fit` it fits with the dialog's "
    "defaults and adds the model to the list. It saves the plots' exports with their bars, screenshots of the page, "
    "the setup panel, the list and the fit dialog, and the result as JSON. Chapter 9's pictures: `--ssh USER@HOST "
    "--device E2x2 --rate 192000 --response 1 --low 100 --high 60000 --auto-level --refine --fit --export "
    "magnitude,phase,drive,snr,distortion,time --shots page,setup,list,fit --prefix ch09_ --quiet-start 35 "
    "--clear-counters --slip-retries 2`, through an RC network wired from output 1 to input 1 of the Linux test "
    "computer's E2x2. Arguments: the repository root and an output folder, then the options of its docstring. | "
    "Reusable |\n"
    "| `manual_chapters/ch09_rc_numbers.py` | The numbers that Chapter 9 and its source map quote from the RC "
    "network's stepped sine, read from the result `fra_pictures.py` saved: the points on the grid and those the "
    "refinement added in each interval, the grid's spacing and the gain's change across one interval, the gain at "
    "1 kHz and the slope by least squares, the phase as measured and unwrapped point to point, the SNR's range, and "
    "the drive's range and marks. Argument: the result's JSON. | Tool |\n"
    "| `manual_chapters/ch09_header_crop.py` | A quick look first typed inline: a page picture's header, cropped, to "
    "see that it holds no warning. Arguments: the picture, the crop's file and `--box`. | Tool |\n"
    "| `manual_chapters/copy_figures.py` | Copies pictures from a take's folder into the manual's figures and checks "
    "each copy byte for byte; first typed inline. Arguments: the take's folder, the figures folder and the names. | "
    "Tool |\n"
    "| `manual_chapters/commit_fra_rc_example.py` | The commit: Chapter 9's pictures and captions from the RC network, "
    "the Stimulus level's new figure, Chapter 24's example of a real fit and its sentence without the room's, the "
    "source map, the manual's README, these scripts and rows, through a temporary index from HEAD's blobs. | "
    "Historical |\n"
)

MESSAGE = (
    "Manual: the frequency-response and curve-fit examples from a real stepped sine through an RC network on an "
    "interface's loop, 100 Hz to 60 kHz at 192 kHz with the automatic level and refinement, as the user chose (no room "
    "response there): Chapter 9's page, setup, list, exported Magnitude and Curve fit pictures retaken, a new figure "
    "of the Stimulus level, captions with the run's numbers, the impulse and gate kept from the room with captions of "
    "their own; Chapter 24's example of a real fit; the source map and README; fra_pictures.py, a reusable script for "
    "such pictures on a gateway or on another computer by SSH, with its helpers"
)


def edit_index(text):
    if "`manual_chapters/fra_pictures.py`" not in text:
        assert text.count(ROW_AFTER) == 1, "the row of ch09_screenshots.py is not as expected"
        start = text.index(ROW_AFTER)
        end = text.index("\n", start) + 1
        text = text[:end] + ROWS + text[end:]
    return text


def git(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def text_of(path):
    raw = open(path, "rb").read()
    assert b"\0" not in raw, f"{path}: the working file reads with NUL bytes"
    return raw.replace(b"\r\n", b"\n")


def picture_of(path, sha_start):
    raw = open(path, "rb").read()
    assert raw.startswith(b"\x89PNG\r\n\x1a\n"), f"{path}: not a PNG"
    assert hashlib.sha1(raw).hexdigest().startswith(sha_start), f"{path}: not the take's bytes"
    return raw


def edit_working(path, edit):
    raw = open(path, "rb").read()
    assert b"\0" not in raw, f"{path}: the working file reads with NUL bytes"
    text = raw.decode("utf-8")
    crlf = "\r\n" in text
    new = edit(text.replace("\r\n", "\n"))
    open(path, "wb").write((new.replace("\n", "\r\n") if crlf else new).encode("utf-8"))


def main():
    head = git("rev-parse", "HEAD").decode().strip()
    assert git("symbolic-ref", "HEAD").decode().strip() == "refs/heads/main"
    for path, base in BASES.items():
        assert git("rev-parse", f"{head}:{path}") == git("rev-parse", f"{base}:{path}"), \
            f"{path}: changed on main since {base}; merge by hand"
    for path in NEW_TEXT:
        assert not git("ls-tree", head, "--", path).strip(), f"{path}: already on main; merge by hand"
    meant = {path: text_of(path) for path in NEW_TEXT + list(BASES)}
    meant.update({path: picture_of(path, sha) for path, sha in PICTURES.items()})
    meant[INDEX] = edit_index(git("show", f"{head}:{INDEX}").decode("utf-8")).encode("utf-8")
    fd, index = tempfile.mkstemp(prefix="fra-rc-index-")
    os.close(fd)
    os.remove(index)
    env = dict(os.environ, GIT_INDEX_FILE=index)
    try:
        git("read-tree", head, env=env)
        for path, data in meant.items():
            sha = git("hash-object", "-w", "--no-filters", "--stdin", data=data).decode().strip()
            listed = git("ls-tree", head, "--", path).decode().split()
            mode = listed[0] if listed else "100644"
            git("update-index", "--add", "--cacheinfo", f"{mode},{sha},{path}", env=env)
        tree = git("write-tree", env=env).decode().strip()
    finally:
        if os.path.exists(index):
            os.remove(index)
    commit = git("commit-tree", tree, "-p", head, "-m", MESSAGE).decode().strip()
    git("update-ref", "refs/heads/main", commit, head)
    edit_working(INDEX, edit_index)  # the working index after the commit, other sessions' lines kept
    git("reset", "-q", "--", *meant)
    bad = [p for p in meant if git("cat-file", "blob", f"{commit}:{p}") != meant[p]]
    changed = git("diff", "--name-only", head, commit).decode().split()
    print(f"main {head[:8]} -> {commit[:8]}; {len(meant)} paths, {len(changed)} changed; committed unlike meant: "
          f"{bad or 'none'}; outside the list: {sorted(set(changed) - set(meant)) or 'none'}")
    for path in meant:
        now = open(path, "rb").read() if path in PICTURES else text_of(path)
        print(f"{path}: the working file equals the committed version: {now == meant[path]}")


if __name__ == "__main__":
    main()
