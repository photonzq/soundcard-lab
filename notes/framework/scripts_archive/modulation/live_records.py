"""Copy the records of the modulation's live check (frontend/checks/genmod_live_check.py, framework_plan.md, Section
105) from the folder they were fetched into, into research_records/modulation/live_e2x2/local/ (git-ignored), with the
test computer's paths replaced by placeholders: <home> for the scratch HOME the programs were built in, <work> for the
work folder, <logs> for the check's temporary log folder.

  check_default.log -> genmod_live_check_48k.log        (the run with the analog loop asked for on output 1)
  check_loop5.log   -> genmod_live_check_48k_loop5.log  (the run with output 5's digital loop standing in for it)
  genmod_live.json  -> genmod_live_48k.json             (the lines measured in the first run, from --save)

Run:  python live_records.py <folder>"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent.parent / "research_records" / "modulation" / "live_e2x2" / "local"
NAMES = {"check_default.log": "genmod_live_check_48k.log", "check_loop5.log": "genmod_live_check_48k_loop5.log",
         "genmod_live.json": "genmod_live_48k.json"}
PLACEHOLDERS = [(r"/home/[^/\s\"]+/scm-work/genmod-live/home", "<home>"),
                (r"/home/[^/\s\"]+/scm-work/genmod-live", "<work>"),
                (r"/tmp/scm-genmod-live-[A-Za-z0-9_]+", "<logs>")]


def main():
    src = Path(sys.argv[1])
    OUT.mkdir(parents=True, exist_ok=True)
    for name, new in NAMES.items():
        text = (src / name).read_text(encoding="utf-8")
        for pattern, holder in PLACEHOLDERS:
            text = re.sub(pattern, holder, text)
        left = re.findall(r"/home/\S+|/tmp/\S+", text)
        (OUT / new).write_text(text, encoding="utf-8", newline="\n")
        print(f"{name} -> {OUT / new}: {len(text)} characters, paths left: {left[:3]}")


if __name__ == "__main__":
    main()
