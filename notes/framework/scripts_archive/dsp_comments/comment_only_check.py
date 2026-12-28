"""Checks that edits to C and C++ files changed comments only, against a git commit.

For each file: the text at the commit and the text on disk are both stripped of every // and /* */ comment (string,
character and raw-string literals are left alone, so that a "//" inside a string is not taken for a comment), and the
remaining code is compared token by token with all whitespace collapsed, so that new comment lines between code lines
and comments added after code on a line pass, and anything else fails. Also reported, for the lines that differ from
the commit: lines longer than 120 columns; a // comment that ends in a backslash, which would continue the comment
onto the next line and swallow it; and bytes outside ASCII that the commit's file did not have; and, for the whole
file, a mix of CRLF and LF line ends on disk (the commit stores LF, so CRLF against LF alone is no fault).
Prints one line per file and a summary; exits 1 if any file fails. Arguments: the repository root, the commit, then
the files' paths relative to the root.
"""
import re
import subprocess
import sys


def strip_comments(src):
    out = []
    i, n = 0, len(src)
    while i < n:
        c = src[i]
        nxt = src[i + 1] if i + 1 < n else ""
        if c == "/" and nxt == "/":
            while i < n and src[i] != "\n":
                if src[i] == "\\" and i + 1 < n and src[i + 1] == "\n":
                    i += 2
                    continue
                i += 1
            out.append(" ")
        elif c == "/" and nxt == "*":
            j = src.find("*/", i + 2)
            i = n if j < 0 else j + 2
            out.append(" ")
        elif c == "R" and nxt == '"' and (i == 0 or not (src[i - 1].isalnum() or src[i - 1] == "_")):
            m = re.match(r'R"([^ ()\\\t\n]{0,16})\(', src[i:])
            if m:
                end = ")" + m.group(1) + '"'
                j = src.find(end, i + m.end())
                j = n if j < 0 else j + len(end)
                out.append(src[i:j])
                i = j
            else:
                out.append(c)
                i += 1
        elif c in "\"'":
            j = i + 1
            while j < n and src[j] != c:
                j += 2 if src[j] == "\\" else 1
            out.append(src[i:j + 1])
            i = j + 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def tokens(code):
    return code.split()


def main():
    root, commit, paths = sys.argv[1], sys.argv[2], sys.argv[3:]
    failed = 0
    for p in paths:
        old_b = subprocess.run(["git", "--no-optional-locks", "show", f"{commit}:{p}"], cwd=root,
                               capture_output=True).stdout
        new_b = open(f"{root}/{p}", "rb").read()
        problems = []
        if old_b == new_b:
            print(f"unchanged  {p}")
            continue
        old_t = old_b.decode("utf-8", errors="replace")
        new_t = new_b.decode("utf-8", errors="replace")
        if tokens(strip_comments(old_t.replace("\r\n", "\n"))) != tokens(strip_comments(new_t.replace("\r\n", "\n"))):
            a = tokens(strip_comments(old_t.replace("\r\n", "\n")))
            b = tokens(strip_comments(new_t.replace("\r\n", "\n")))
            k = next((k for k in range(min(len(a), len(b))) if a[k] != b[k]), min(len(a), len(b)))
            problems.append(f"CODE CHANGED near token {k}: {' '.join(a[max(0, k - 5):k + 5])!r} -> "
                            f"{' '.join(b[max(0, k - 5):k + 5])!r}")
        # the commit holds LF (`* text=auto`) and the checkout may hold CRLF, so only a mix of the two on disk is a fault
        new_crlf, new_lf = new_b.count(b"\r\n"), new_b.count(b"\n")
        if 0 < new_crlf < new_lf:
            problems.append(f"mixed line ends on disk ({new_crlf} CRLF of {new_lf} lines)")
        old_lines = set(old_t.replace("\r\n", "\n").split("\n"))
        for no, line in enumerate(new_t.replace("\r\n", "\n").split("\n"), 1):
            if line in old_lines:
                continue
            if len(line) > 120:
                problems.append(f"line {no} is {len(line)} columns")
            if re.search(r"//.*\\\s*$", line):
                problems.append(f"line {no}: a // comment ends in a backslash")
            if any(ord(ch) > 127 for ch in line) and not any(b > 127 for b in old_b):
                problems.append(f"line {no}: non-ASCII character in a file that had none")
        if problems:
            failed += 1
            print(f"FAIL       {p}")
            for pr in problems[:30]:
                print(f"    {pr}")
        else:
            print(f"ok         {p} (+{new_t.count(chr(10)) - old_t.count(chr(10))} lines)")
    print(f"{len(paths)} files, {failed} failed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
