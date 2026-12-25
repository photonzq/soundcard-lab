"""One-off edit of the repository's .gitignore: the local folder of plan Section 155's figure PDFs and printed outputs,
notes/framework/research_records/scope_interp/local/, after the last research_records line. Refuses to run twice.

Argument: the path of .gitignore.
"""
import sys

LINE = "notes/framework/research_records/scope_interp/local/"


def main():
    path = sys.argv[1]
    text = open(path, encoding="utf-8", newline="").read()
    nl = "\r\n" if "\r\n" in text else "\n"
    lines = text.split(nl)
    if LINE in lines:
        sys.exit("the line is there already")
    last = max(i for i, s in enumerate(lines) if s.startswith("notes/framework/research_records/"))
    lines.insert(last + 1, LINE)
    open(path, "w", encoding="utf-8", newline="").write(nl.join(lines))
    print("added after line", last + 1)


if __name__ == "__main__":
    main()
