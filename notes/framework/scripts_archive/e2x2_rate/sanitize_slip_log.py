"""Takes the local paths out of a slip test's log before it goes into the records: the engine's path becomes a
description of the build, and the results file's path its bare name, the name it has in the records folder. Every
other character stays. Refuses if a local path remains afterwards.

    python sanitize_slip_log.py <log> <engine description> <results file name>"""
import re
import sys
from pathlib import Path


def main():
    path, engine, results = Path(sys.argv[1]), sys.argv[2], sys.argv[3]
    text = path.read_text(encoding="utf-8")
    text = re.sub(r"(  engine:  )\S.*", lambda m: m.group(1) + engine, text)
    text = re.sub(r"[A-Za-z]:\\[^ ]*\\" + re.escape(results), results, text)
    if re.search(r"[A-Za-z]:\\|/Users/|/home/", text):
        sys.exit("a local path remains: nothing written")
    path.write_text(text, encoding="utf-8", newline="\n")
    print("sanitized", path.name)


if __name__ == "__main__":
    main()
