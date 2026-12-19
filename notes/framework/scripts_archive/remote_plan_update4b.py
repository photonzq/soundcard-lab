"""framework_plan.md, Section 50: the mentions of a program's session that remote_plan_update4.py left, brought to the
one remote page (the HiSLIP session number in Section 50.6 is the protocol's own and stays). Run from the repository's
root, after remote_plan_update4.py."""
from pathlib import Path


def patch(path, pairs):
    p = Path(path); raw = p.read_bytes().decode("utf-8"); nl = "\r\n" if "\r\n" in raw else "\n"
    s = raw.replace("\r\n", "\n")
    for o, n in pairs:
        assert s.count(o) == 1, (s.count(o), o[:90]); s = s.replace(o, n)
    p.write_bytes(s.replace("\n", nl).encode("utf-8")); print("patched", path)


patch("notes/framework/framework_plan.md", [
("""The remote layer needs from each such part one question, whether a run of this session is
still going;""",
 """The remote layer needs from each such part one question, whether a run the remote page
started is still going;"""),
("""every page's header would show that a program holds the instrument, and from where, and a session may take an""",
 """every page's header would show that a program holds the instrument, and from where, and the program may take an"""),
("""a load runs the preset loader as the session's request and answers with its report""",
 """a load runs the preset loader as the remote page's request and answers with its report"""),
("""one REST session per SCPI connection; it needs nothing from the gateway but the REST front end""",
 """its requests acting as the one remote page; it needs nothing from the gateway but the REST front end"""),
("""way only: each part that runs something answers whether a run of a given session is still going.""",
 """way only: each part that runs something answers whether a run the remote page started is still going."""),
("""| The lock | None; a session may lock the pages; the pages may break a lock |""",
 """| The lock | None; the program may lock the pages; the pages may break a lock |"""),
])
