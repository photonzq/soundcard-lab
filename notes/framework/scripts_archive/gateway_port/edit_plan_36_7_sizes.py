import sys
p = sys.argv[1]
s = open(p, encoding="utf-8").read()
rep = [
("A stored (uncompressed) zip writer of about a hundred lines replaces miniz, because\nthe Files page's archives hold float32 data that compresses poorly.",
 "A stored (uncompressed) ZIP64 writer of 130 lines (`record_zip.cpp`) replaces miniz,\nbecause the Files page's archives hold float32 data that compresses poorly."),
("sources add 992. This is about 2.7 times the 10 416 lines of Python they replace (Table 71 without the engine access),\nbeyond the factor of 1.2 to 1.8 assumed in Section 36.5. Python's array expressions and dictionaries became explicit\nloops and settings code.",
 "sources add 992. The gateway's lines are about 3.0 times the 9 527 lines of Python they replace (Table 71 without the\nengine access and the recorder), and the recorder's about 2.1 times its 472. Both lie beyond the factor of 1.2 to 1.8\nassumed in Section 36.5: Python's array expressions and dictionaries became explicit loops and settings code."),
("and the gateway's few calls to\n   Windows (the accent colours, starting the recorder, the named stop events).",
 "and the gateway's own Windows code,\n   which sits in `#ifdef _WIN32` blocks of eight files (opening the engine's mappings, folders, starting and stopping\n   the recorder, the console)."),
]
for a, b in rep:
    assert s.count(a) == 1, a[:40]
    s = s.replace(a, b)
open(p, "w", encoding="utf-8", newline="").write(s)
print("ok")
