"""frontend/checks/options_check.py: the engine's --pilot-search-s (framework_plan.md, Section 89.9) refused where it
would break the engine (negative, not finite, above 10^6 s) and taken otherwise (2, and 0.2, which searches 0.5 s).
Run from the repository's root."""
import pathlib

PAIRS = [
    ("""                       ("--poll-ms", "-1"), ("--poll-ms", "3e9")]:
        refused(a.engine, [opt, value], f"{opt} {value}: the value must be a finite number")
""",
     """                       ("--poll-ms", "-1"), ("--poll-ms", "3e9"), ("--pilot-search-s", "-1"),
                       ("--pilot-search-s", "nan"), ("--pilot-search-s", "2e6")]:
        refused(a.engine, [opt, value], f"{opt} {value}: the value must be a finite number")
"""),
    ("""                       ("--limit-dbfs", "6"), ("--limit-dbfs", "nan")]:
""",
     """                       ("--limit-dbfs", "6"), ("--limit-dbfs", "nan"), ("--pilot-search-s", "2"),
                       ("--pilot-search-s", "0.2")]:
"""),
]

p = pathlib.Path("frontend/checks/options_check.py")
raw = p.read_bytes()
crlf = b"\r\n" in raw
s = raw.decode("utf-8").replace("\r\n", "\n")
for old, new in PAIRS:
    if s.count(old) != 1:
        raise SystemExit(f"found {s.count(old)} times:\n{old}")
    s = s.replace(old, new)
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print("options_check.py:", len(PAIRS), "edits")
