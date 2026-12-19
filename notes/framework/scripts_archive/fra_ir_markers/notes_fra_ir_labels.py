"""interfaces.md Section 13.3's sentence on the impulse plot's harmonic marks, after the plot labelled them H2 to H5 over
a backdrop of the plot's colour, labelled the peak's line H1 and titled its time axis "Time (ms) →". Applied to the
working tree and, with --stage, to HEAD's version of the file, which is then staged alone (git hash-object -w, git
update-index --cacheinfo), so that another session's uncommitted lines in the same file stay out of the commit. The
working tree keeps its CRLF line ends; HEAD's blob, as git stores it, LF.

Run:  python notes_fra_ir_labels.py REPOSITORY_ROOT [--stage]
"""
import subprocess
import sys
from pathlib import Path

REL = "notes/framework/interfaces.md"
OLD = ("plot marks each harmonic's place, $t_1$ plus `offset_ms`, with a dashed line labelled by its order where it lies in the\n"
       "view.")
NEW = ("plot marks each harmonic's place, $t_1$ plus `offset_ms`, with a dashed line labelled H2 to H5 by its order where it\n"
       "lies in the view, and labels the peak's solid line H1, the linear response; each label stands on a backdrop of the\n"
       "plot area's colour (`--plot`), so that no grid or gate line runs through it. The plot's time axis is titled with its\n"
       "direction, \"Time (ms) →\" (µs or s at other spans), so that the harmonics read as earlier than the peak.")


def apply(text):
    crlf = "\r\n" in text
    text = text.replace("\r\n", "\n")
    if text.count(OLD) != 1:
        raise SystemExit(f"{text.count(OLD)} matches for the old sentence")
    text = text.replace(OLD, NEW)
    return text.replace("\n", "\r\n") if crlf else text


def git(root, *args, data=None):
    return subprocess.run(["git", "--no-optional-locks", *args], cwd=root, input=data, capture_output=True,
                          check=True).stdout


def main():
    root = Path(sys.argv[1])
    path = root / REL
    path.write_bytes(apply(path.read_bytes().decode("utf-8")).encode("utf-8"))
    print("edited", REL)
    if "--stage" in sys.argv[2:]:
        blob = apply(git(root, "show", f"HEAD:{REL}").decode("utf-8")).encode("utf-8")
        sha = git(root, "hash-object", "-w", "--stdin", data=blob).decode().strip()
        mode = git(root, "ls-files", "-s", "--", REL).decode().split()[0]
        subprocess.run(["git", "update-index", "--cacheinfo", f"{mode},{sha},{REL}"], cwd=root, check=True)
        print("staged HEAD plus this edit", sha[:10])


if __name__ == "__main__":
    main()
