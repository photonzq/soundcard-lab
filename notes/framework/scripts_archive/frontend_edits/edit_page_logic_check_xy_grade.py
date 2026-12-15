r"""frontend/checks/page_logic_check.js: checks of the main page's part of the X-Y window's colour grading
(framework_plan.md, Section 76.7; interfaces.md, Section 33.5): the stand-in window keeps what a post hands over; a
hello with settings sends them to the gateway once, asks for the views xy_persist and the scope; a picture of kind 9,
zero-run coded, posted to the window with its bytes decoded and handed over; the scope's view asked for with the tab
hidden while the window is open; a hello without settings, and the window going, turn it off. The anchors must occur
exactly once. Argument: the path of frontend/checks.

    python edit_page_logic_check_xy_grade.py <path to frontend/checks>"""
import sys
from pathlib import Path

p = Path(sys.argv[1]) / "page_logic_check.js"
raw = p.read_bytes().decode("utf-8")
crlf = "\r\n" in raw
s = raw.replace("\r\n", "\n")


def sub(old, new):
    global s
    n = s.count(old)
    if n != 1:
        raise SystemExit(f"anchor found {n} times: {old[:90]!r}")
    s = s.replace(old, new)


sub("""const xyWindow = {closed: false, focus() {}, postMessage: (m, origin) => xyPosted.push({m, origin})};""",
    """const xyWindow = {closed: false, focus() {},
                  postMessage: (m, origin, transfer) => xyPosted.push({m, origin, transfer})};""")
sub("""    xyWindow.closed = false;
    xyMessage({type: "scm-xy-bye"});
    run("xyWin = null");  // the later blocks run without the window, and without the clock, as before this block""",
    """    xyWindow.closed = false;
    xyMessage({type: "scm-xy-bye"});

    // The window's colour grading, computed in the engine (interfaces.md, Section 33.5).
    const grade = {on: true, length_by: "seconds", length: 2, width: 400, height: 300, x: 0, y: 1,
                   x_range: [-0.5, 0.5], y_range: [-0.25, 0.25], seq: 3};
    const count = type => sent.filter(q => q.type === type).length;
    const lastSent = type => sent.filter(q => q.type === type).at(-1);
    const nXY = count("xy_persist");
    xyMessage({type: "scm-xy-hello", grade});
    let g = lastSent("xy_persist");
    check("X–Y grading: a hello with settings sends them to the gateway (messages)", count("xy_persist") - nXY, 1, 0);
    check("X–Y grading: as the message xy_persist with every field (1 = yes)",
          g && g.on === true && g.width === 400 && g.height === 300 && g.x === 0 && g.y === 1 &&
          JSON.stringify(g.x_range) === "[-0.5,0.5]" && JSON.stringify(g.y_range) === "[-0.25,0.25]" &&
          g.seq === 3 && g.length_by === "seconds" && g.length === 2 ? 1 : 0, 1, 0);
    check("X–Y grading: the view xy_persist asked for (1 = yes)", lastSent("views").xy_persist === true ? 1 : 0, 1, 0);
    xyMessage({type: "scm-xy-hello", grade});
    check("X–Y grading: the same settings at the next hello send nothing more (messages)", count("xy_persist") - nXY, 1, 0);
    sandbox.document.hidden = true;
    docEvent("visibilitychange");
    check("X–Y: the tab hidden, the scope's view still asked for while the window is open (1 = yes)",
          lastSent("views").scope === true ? 1 : 0, 1, 0);
    sandbox.document.hidden = false;
    docEvent("visibilitychange");
    // A picture of kind 9, 8 x 4 bytes, zero-run coded: two zeros, three lit bytes (17, 255, 3), the rest zero; its
    // fade 0.9 and rate ln 255 / 2 per second, rows touched 0 and 1 (end), the page's seq 3.
    const lit = new Uint8Array(32);
    lit.set([17, 255, 3], 2);
    const coded = [2, 3, 17, 255, 3, 27, 0];
    const picBuf = new ArrayBuffer(88 + coded.length), pv = new DataView(picBuf);
    pv.setUint32(0, 9, true); pv.setUint32(4, 1, true); pv.setUint32(8, 32, true);
    pv.setUint32(12, (1 << 16) | (1 << 17), true); pv.setFloat64(16, -0.5, true); pv.setFloat64(24, 0.125, true);
    pv.setUint32(32, 8, true); pv.setUint32(36, 4, true); pv.setUint32(40, 5, true); pv.setUint32(44, 15, true);
    pv.setFloat64(48, 4800, true); pv.setFloat64(56, 3, true);
    pv.setFloat64(64, 0.9, true); pv.setFloat64(72, Math.log(255) / 2, true);
    pv.setUint32(80, 0, true); pv.setUint32(84, 1, true);
    new Uint8Array(picBuf, 88).set(coded);
    const nP = xyPosted.length;
    deliver(picBuf);
    const pm = xyPosted.at(-1);
    check("X–Y grading: a picture of kind 9 is posted to the window (1 = yes)",
          xyPosted.length - nP === 1 && pm.m.type === "scm-xy-picture" ? 1 : 0, 1, 0);
    check("X–Y grading: its 32 bytes decoded from the zero-run coding (bytes that differ)",
          pm.m.bytes && pm.m.bytes.length === 32 ? pm.m.bytes.reduce((k, v, i) => k + (v !== lit[i] ? 1 : 0), 0) : -1, 0, 0);
    check("X–Y grading: its size, seq, fade, rate, rows and X's range (1 = as sent)",
          pm.m.w === 8 && pm.m.h === 4 && pm.m.seq === 3 && Math.abs(pm.m.fade - 0.9) < 1e-12 &&
          Math.abs(pm.m.rate - Math.log(255) / 2) < 1e-12 && pm.m.rowFirst === 0 && pm.m.rowEnd === 1 &&
          pm.m.x0 === -0.5 && pm.m.dx === 0.125 ? 1 : 0, 1, 0);
    check("X–Y grading: posted to this page's origin, its bytes handed over (1 = yes)",
          pm.origin === "http://127.0.0.1:8765" && pm.transfer && pm.transfer[0] === pm.m.bytes.buffer ? 1 : 0, 1, 0);
    xyMessage({type: "scm-xy-hello", grade: null});
    g = lastSent("xy_persist");
    check("X–Y grading: a hello without settings turns it off at the gateway (1 = off sent)",
          count("xy_persist") - nXY === 2 && g.on === false ? 1 : 0, 1, 0);
    check("X–Y grading: off, the view xy_persist no longer asked for (1 = yes)",
          lastSent("views").xy_persist === false ? 1 : 0, 1, 0);
    const nP2 = xyPosted.length;
    deliver(picBuf);
    check("X–Y grading: off, a picture is not posted (pictures)", xyPosted.length - nP2, 0, 0);
    xyMessage({type: "scm-xy-hello", grade});
    xyMessage({type: "scm-xy-bye"});
    check("X–Y grading: the window going turns it off at the gateway (1 = off sent)",
          lastSent("xy_persist").on === false && count("xy_persist") - nXY === 4 ? 1 : 0, 1, 0);
    run("xyWin = null");  // the later blocks run without the window, and without the clock, as before this block""")
p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
print(f"patched {p}")
