"""frontend/checks/meters_page_check.js after the Meters page waits for its connection's first state (framework_plan.md,
Section 86.14): the histogram's, the trend log's and the harmonic fit's blocks deliver a first state (no layout held,
the histogram's settings number 0) after the page connects, so that the page sends what those blocks read. Keeps the
file's CRLF line ends; each old text must occur once. Run once, from frontend/checks.

Run:  python edit_meters_check_first_state.py   (in frontend/checks)
"""
from pathlib import Path

p = Path("meters_page_check.js")
t = p.read_bytes().decode("utf-8").replace("\r\n", "\n")
edits = [
    ("""    H.socket.onopen();
    const views = () => H.sent.filter(m => m.type === "views").pop();""",
     """    H.socket.onopen();
    // the first state: a gateway no page has set the histogram of (seq 0) gets this page's settings (plan Section 86.14)
    H.deliver({type: "state", status: "engine running", level: "ok", meters_layout: null,
               histogram: {bins: 256, lo: -1, hi: 1, window_s: 0, hold: false, seq: 0, message: ""}});
    const views = () => H.sent.filter(m => m.type === "views").pop();"""),
    ("""const L = openPage(lstore);
L.socket.onopen();
""", """const L = openPage(lstore);
L.socket.onopen();
L.deliver({type: "state", status: "engine running", level: "ok", meters_layout: null});  // the first state (86.14)
"""),
    ("""    const F = openPage(fstore);
    F.socket.onopen();
""", """    const F = openPage(fstore);
    F.socket.onopen();
    F.deliver({type: "state", status: "engine running", level: "ok", meters_layout: null});  // the first state (86.14)
"""),
]
for old, new in edits:
    assert t.count(old) == 1, (t.count(old), old[:60])
    t = t.replace(old, new)
p.write_bytes(t.replace("\n", "\r\n").encode("utf-8"))
print("edited")
