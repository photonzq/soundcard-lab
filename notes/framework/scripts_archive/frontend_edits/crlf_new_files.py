"""Gives new text files the line ends of the worktree's checkout (CRLF), so that they match the files around them.
Files that already end their lines with CRLF are left as they are; a lone CR is not expected and is left alone.

    python crlf_new_files.py <file> [<file> ...]"""
import sys
from pathlib import Path


def to_crlf(path):
    data = Path(path).read_bytes()
    lf = data.count(b"\n")
    crlf = data.count(b"\r\n")
    if lf == crlf:
        return f"{path}: already CRLF ({crlf} lines)"
    converted = data.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    Path(path).write_bytes(converted)
    return f"{path}: {lf - crlf} LF line ends made CRLF"


if __name__ == "__main__":
    for p in sys.argv[1:]:
        print(to_crlf(p))
