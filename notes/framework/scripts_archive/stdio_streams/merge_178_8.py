"""Plan 178.8 and section178_8.md told that the stdio change is merged (dd7f94ac), at the user's word. Argument: the
repository root."""
import re, sys, textwrap, pathlib
root = pathlib.Path(sys.argv[1])
reps = [
 ("It is built on the branch `stdio-streams` (a17a1aaa, on\nmain a259d160), not merged into main.",
  "It was built on the branch `stdio-streams` (a17a1aaa, on\nmain a259d160) and merged into main at the user's word as dd7f94ac, rebased onto e85cc0b6; main had changed\nonly in its notes since a259d160, so the code checked is the code merged."),
 ("The branch passes every check and keeps every feature that the checks reach; whether it goes into main is the user's\ndecision.",
  "The branch passes every check and keeps every feature that the checks reach; the user chose to merge it."),
]
for rel in ("notes/framework/framework_plan.md", "notes/framework/scripts_archive/stdio_streams/section178_8.md"):
    p = root / rel
    s = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in s
    s = s.replace("\r\n", "\n")
    for a, b in reps:
        if s.count(a) != 1:
            raise SystemExit(f"{rel}: {s.count(a)} matches for {a[:50]!r}")
        s = s.replace(a, b)
    # rewrap the first paragraph of 178.8 at 120 characters
    start = s.find("Section 178.7 found that most of the C++ runtime")
    end = s.find("\n\n", start)
    para = s[start:end]
    new = "\n".join(textwrap.wrap(" ".join(para.split()), 120, break_long_words=False, break_on_hyphens=False))
    assert new.split() == para.split()
    s = s[:start] + new + s[end:]
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print(rel, "ok")
