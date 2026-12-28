"""README.md's feature list brought up to the parity pass of plan Section 20 (35b1755b), as the user asked: the
background subtracted from the main page's spectrum and spectrogram (Section 172), the FRA page's import of FRD and
CSV responses and the Impedance page's import of ZMA files (Section 169), the normalized WAV copy of a recording
(Section 164.4) and the pictures of the plot panels (Section 170). Each line follows the README's own form, one bullet
per feature, and names the controls as the pages show them. Nothing else in README.md changes.

Then the commit through a temporary index (main's tree with these paths alone replaced), as the archived commit
scripts do; main moves only if no other commit came first.

Run from the repository's root:  python notes/framework/scripts_archive/readme_import_picture_bgsub.py
                                  (--preview OUT.md writes the README as it would be committed)
"""
import os
import subprocess
import sys
import tempfile

ROOT_README = "README.md"
INDEX = "notes/framework/scripts_archive/README.md"
SELF = "notes/framework/scripts_archive/readme_import_picture_bgsub.py"

SPECTRUM = ("- **Spectrum displays** include spectral density (`dBFS/√Hz`), octave and third-octave bands, and "
            "two-channel cross-spectrum averaging for uncorrelated-noise rejection.\n")
BACKGROUND = ("- **Background subtraction** (**Bkg** in the spectrum’s and the spectrogram’s headings, set with the "
              "gear beside it) measures the background over a chosen time, by its mean or its noise-corrected median, "
              "and subtracts it from the spectrum and the spectrogram as drawn, including their cursors, octave bands, "
              "band power and pictures. Save CSV, the Measurements panel and the 3D and zoom windows keep the raw "
              "levels.\n")

CURVE_FIT = ("- **Curve fitting and export** let you compare a rational pole–zero model with the measured response, "
             "save frequency points as CSV, export the impulse as WAV, and save the measurement and fitted model as "
             "MATLAB (`.m`) or Python (`.py`) scripts.\n")
IMPORT = ("- **Import…** reads FRD files, the FRA page’s own CSV files and generic text files of frequency, gain in dB "
          "and an optional phase into the measurement history. A file without phase receives the minimum phase of its "
          "gain, and an imported response offers the same overlays, time response and curve fitting as a measured "
          "one.\n")

ZMA_OLD = "live spot-frequency impedance tracking, CSV/ZMA export, and **Thiele–Small"
ZMA_NEW = ("live spot-frequency impedance tracking, CSV/ZMA export, ZMA import (**Import ZMA…**: the file stands in "
           "for the device sweep, Thiele–Small extraction included, until the next sweep or Clear), and **Thiele–Small")

EXPORT_OLD = "and export to **WAV / RF64**, **ZIP64**, and optional **HDF5**."
EXPORT_NEW = ("and export to **WAV / RF64**, **ZIP64**, and optional **HDF5**, plus a one-click **normalized WAV** "
              "copy for listening (**Normalize** on the Files page: 24-bit, peak at −1 dBFS, kept with its recording).")

PLOTS_OLD = "One-click **Snapshots** (CSV + `settings.json` + optional HDF5), per-plot CSV export,"
PLOTS_NEW = ("One-click **Snapshots** (CSV + `settings.json` + optional HDF5), per-plot CSV export, **plot pictures** "
             "(right-click any plot for a PNG with a bar showing the page, time, settings and cursor readout: **Save "
             "picture**, **Save to the data folder**, or **Copy picture** where the browser allows; saved files also "
             "carry these details as PNG text),")

ROW_AFTER = "| `parity_refresh_import_picture_bgsub.py` |"
ROW = ("| `readme_import_picture_bgsub.py` | README.md's feature list brought up to the parity pass of Section 20: "
       "the background subtraction (Section 172), the FRD/CSV and ZMA imports (Section 169), the normalized WAV copy "
       "(Section 164.4) and the plot pictures (Section 170), each with the pages' own control names; this row; and the "
       "commit through a temporary index. `--preview OUT.md` writes the README alone. | Historical |\n")

MESSAGE = (
    "README.md: the feature list brought up to the parity pass of plan Section 20, as the user asked: the background "
    "subtracted from the spectrum and the spectrogram (Section 172), the FRA page's import of FRD and CSV responses "
    "and the Impedance page's import of ZMA files (Section 169), the normalized WAV copy of a recording (Section "
    "164.4) and the pictures of the plot panels (Section 170)"
)


def insert_after(text, anchor, line):
    if line in text:
        return text
    assert text.count(anchor) == 1, f"{anchor[:50]!r} found {text.count(anchor)} times"
    return text.replace(anchor, anchor + line)


def replace_once(text, old, new):
    if new in text:
        return text
    assert text.count(old) == 1, f"{old[:50]!r} found {text.count(old)} times"
    return text.replace(old, new)


def edit_root_readme(text):
    text = insert_after(text, SPECTRUM, BACKGROUND)
    text = insert_after(text, CURVE_FIT, IMPORT)
    text = replace_once(text, ZMA_OLD, ZMA_NEW)
    text = replace_once(text, EXPORT_OLD, EXPORT_NEW)
    return replace_once(text, PLOTS_OLD, PLOTS_NEW)


def edit_index(text):
    if "`readme_import_picture_bgsub.py`" in text:
        return text
    assert text.count(ROW_AFTER) == 1, "the row of parity_refresh_import_picture_bgsub.py is not as expected"
    start = text.index(ROW_AFTER)
    end = text.index("\n", start) + 1
    return text[:end] + ROW + text[end:]


SHARED = {ROOT_README: edit_root_readme, INDEX: edit_index}


def git(*args, env=None, data=None):
    r = subprocess.run(["git", *args], capture_output=True, env=env, input=data)
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {r.stderr.decode(errors='replace')}")
    return r.stdout


def content(path):
    raw = open(path, "rb").read()
    assert b"\0" not in raw, f"{path}: the working file reads with NUL bytes"
    return raw.replace(b"\r\n", b"\n")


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
    meant = {SELF: content(SELF)}
    for path, edit in SHARED.items():
        meant[path] = edit(git("show", f"{head}:{path}").decode("utf-8")).encode("utf-8")
    fd, index = tempfile.mkstemp(prefix="readme-index-")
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
    for path, edit in SHARED.items():  # the working files after the commit, other sessions' lines kept
        edit_working(path, edit)
    git("reset", "-q", "--", *meant)
    bad = [p for p in meant if git("cat-file", "blob", f"{commit}:{p}") != meant[p]]
    changed = git("diff", "--name-only", head, commit).decode().split()
    print(f"main {head[:8]} -> {commit[:8]}; {len(meant)} paths, {len(changed)} changed; committed unlike meant: "
          f"{bad or 'none'}; outside the list: {sorted(set(changed) - set(meant)) or 'none'}")
    for path in meant:
        print(f"{path}: the working file equals the committed version: {content(path) == meant[path]}")


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--preview":
        new = edit_root_readme(git("show", f"HEAD:{ROOT_README}").decode("utf-8"))
        open(sys.argv[2], "w", encoding="utf-8", newline="\n").write(new)
        edit_index(git("show", f"HEAD:{INDEX}").decode("utf-8"))
        print("preview written; the index row applies to HEAD's version")
    else:
        main()
