"""Copy the records of the modulation's live check (frontend/checks/genmod_live_check.py, framework_plan.md, Section
105) from the folder they were fetched into, into research_records/modulation/live_e2x2/local/ (git-ignored), with the
test computer's paths replaced by placeholders: <home> for the scratch HOME the programs were built in, <work> for the
work folder, <logs> for the check's temporary log folder.

  check.log        -> genmod_live_check_48k<suffix>.log   (the check's printed output; genmod_live_run.sh writes it)
  genmod_live.json -> genmod_live_48k<suffix>.json        (the lines measured, from --save)

The first run, with the analog cable out, had its two logs named check_default.log and check_loop5.log (the second
with output 5's digital loop standing in for the analog loop); its records are kept as genmod_live_check_48k_cable_out.log,
genmod_live_check_48k_cable_out_loop5.log and genmod_live_48k_cable_out.json.

Run:  python live_records.py <folder> [--suffix TEXT]"""
import argparse
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent.parent / "research_records" / "modulation" / "live_e2x2" / "local"
PLACEHOLDERS = [(r"/home/[^/\s\"]+/scm-work/genmod-live/home", "<home>"),
                (r"/home/[^/\s\"]+/scm-work/genmod-live", "<work>"),
                (r"/tmp/scm-genmod-live-[A-Za-z0-9_]+", "<logs>")]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder")
    ap.add_argument("--suffix", default="")
    a = ap.parse_args()
    src = Path(a.folder)
    OUT.mkdir(parents=True, exist_ok=True)
    for name, new in (("check.log", f"genmod_live_check_48k{a.suffix}.log"),
                      ("genmod_live.json", f"genmod_live_48k{a.suffix}.json")):
        text = (src / name).read_text(encoding="utf-8")
        for pattern, holder in PLACEHOLDERS:
            text = re.sub(pattern, holder, text)
        left = re.findall(r"/home/\S+|/tmp/\S+", text)
        (OUT / new).write_text(text, encoding="utf-8", newline="\n")
        print(f"{name} -> {OUT / new}: {len(text)} characters, paths left: {left[:3]}")


if __name__ == "__main__":
    main()
