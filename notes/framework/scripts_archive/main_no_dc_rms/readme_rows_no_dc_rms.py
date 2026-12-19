"""This folder's rows in scripts_archive/README.md: appended at the README's end in the working tree, and, with --stage,
staged as HEAD's README with these rows appended (git hash-object -w, git update-index --cacheinfo), so that another
session's uncommitted rows in the same file stay out of the commit.

Run:  python readme_rows_no_dc_rms.py REPOSITORY_ROOT [--stage]
"""
import subprocess
import sys
from pathlib import Path

README = "notes/framework/scripts_archive/README.md"
ROWS = """
## The main page's Measurements table without the DC and RMS rows (`main_no_dc_rms/`)

| Script | What it did | Status |
|---|---|---|
| `main_no_dc_rms/main_no_dc_rms_tip.py` | The Measurements tip's LaTeX source in `frontend_edits/info_tips_texts_main.py` after the DC and RMS rows left the waveform table: the mean and the rms kept as the symbols $\\bar{x}$ and $x_\\mathrm{rms}$ that the AC RMS, the RMS level and the crest factor are made from; written into `index.html` with `info_tips_apply.py --only m-wave-help`. | Historical |
| `main_no_dc_rms/readme_rows_no_dc_rms.py` | These rows, and with `--stage` HEAD's README with them alone. Argument: the repository root. | Historical |
"""


def git(root, *args, data=None):
    return subprocess.run(["git", "--no-optional-locks", *args], cwd=root, input=data, capture_output=True,
                          check=True).stdout


def main():
    root = Path(sys.argv[1])
    path = root / README
    work = path.read_bytes().decode("utf-8")
    heading = ROWS.strip("\n").split("\n")[0]
    if heading not in work:
        path.write_bytes((work.rstrip("\r\n") + "\r\n" + ROWS.replace("\n", "\r\n")).encode("utf-8"))
        print("rows appended to the working tree")
    if "--stage" in sys.argv[2:]:
        head = git(root, "show", f"HEAD:{README}").decode("utf-8")
        blob = (head.rstrip("\n") + "\n" + ROWS).encode("utf-8")
        sha = git(root, "hash-object", "-w", "--stdin", data=blob).decode().strip()
        mode = git(root, "ls-files", "-s", "--", README).decode().split()[0]
        subprocess.run(["git", "update-index", "--cacheinfo", f"{mode},{sha},{README}"], cwd=root, check=True)
        print("staged HEAD's README plus these rows", sha[:10])


if __name__ == "__main__":
    main()
