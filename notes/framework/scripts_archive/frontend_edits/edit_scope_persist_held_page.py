"""Gateway and main page: the scope's persistence count gives the traces the picture holds (framework_plan.md,
Section 81). The gateway sets bit 19 on the scope's pictures (kind 7) as on the X-Y pictures (kind 9), with the slot's
frames_held after the rows touched; the page's heading shows that count ("persistence of 32 traces") and, from a
gateway without bit 19, the traces counted as before. page_logic_check.js gains the two cases. Each replacement must
match exactly once. Argument: the repository root.

    python edit_scope_persist_held_page.py <repository root>"""
import sys
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()


def edit(rel, pairs):
    p = ROOT / rel
    raw = p.read_bytes()
    crlf = b"\r\n" in raw
    s = raw.decode("utf-8").replace("\r\n", "\n")
    for old, new in pairs:
        n = s.count(old)
        if n != 1:
            raise SystemExit(f"{rel}: expected one match, found {n}: {old[:80]!r}")
        s = s.replace(old, new)
    if crlf:
        s = s.replace("\n", "\r\n")
    p.write_bytes(s.encode("utf-8"))
    print(f"{rel}: {len(pairs)} edits")


edit("gateway/src/main_page.cpp", [
    ("""    // 8: bits 0 to 15 are the engine's result flags, bit 16 the zero-run coding, bit 18 deflate); bit 19 on an X-Y
    // picture, which also carries the frames it holds.
    constexpr uint32_t kFlagFadeRows = 1u << 17, kFlagFramesHeld = 1u << 19;
    const uint32_t held_flag = kind == static_cast<uint32_t>(KIND_XY_PERSIST) ? kFlagFramesHeld : 0u;""",
     """    // 8: bits 0 to 15 are the engine's result flags, bit 16 the zero-run coding, bit 18 deflate); bit 19, which
    // carries what the picture holds: the X-Y picture's frames, the scope's traces (results layout 9, plan Section 81).
    constexpr uint32_t kFlagFadeRows = 1u << 17, kFlagFramesHeld = 1u << 19;
    const uint32_t held_flag = kFlagFramesHeld;"""),
    ("""    // then (bit 19) the frames the X-Y picture holds: those of the last length seconds, or every frame since the last
    // clear with an infinite length (PersistResultInfo's frames_held; interfaces.md, Section 33.5)""",
     """    // then (bit 19) what the picture holds: the X-Y picture's frames of the last length seconds, the scope's traces of
    // the last length (in traces or seconds), or every frame or trace since the last clear with an infinite length
    // (PersistResultInfo's frames_held; interfaces.md, Sections 24.5 and 33.5)"""),
])

edit("frontend/web/app.js", [
    ("""const FLAG_FRAMES_HELD = 1 << 19;  // an X-Y picture carries the frames it holds (interfaces.md, Section 33.5)""",
     """const FLAG_FRAMES_HELD = 1 << 19;  // a picture carries what it holds: frames (X-Y), traces (scope); Sections 24.5, 33.5"""),
    ("""        // With bit 19 (an X-Y picture), then the frames the picture holds, a 64-bit float (Section 33.5).""",
     """        // With bit 19, then what the picture holds, a 64-bit float: the X-Y picture's frames (Section 33.5), the
        // scope's traces (Section 24.5)."""),
    ("""// The persistence's count of traces in a box of its own in the scope's heading (interfaces.md, Section 24.5;
// ui_audit.md, MAIN-3), while the persistence is on: "-" until its first picture comes, the number in a fixed-width box.
function persistCount() {
    const on = !!persistChoice(), el = $("scope-persist");
    if (el.hidden !== !on) el.hidden = !on;
    if (!on) return;
    const pic = persistShown(), n = pic && !staleSince ? pic.records : null;""",
     """// The persistence's count of traces in a box of its own in the scope's heading (interfaces.md, Section 24.5;
// ui_audit.md, MAIN-3), while the persistence is on: "-" until its first picture comes, the number in a fixed-width box.
// The count is the traces the picture holds (bit 19; plan Section 81), which rises as traces come and stays level once
// new traces replace old ones; from a gateway without it, the traces counted since the last clear.
function persistCount() {
    const on = !!persistChoice(), el = $("scope-persist");
    if (el.hidden !== !on) el.hidden = !on;
    if (!on) return;
    const pic = persistShown();
    const n = pic && !staleSince ? (pic.framesHeld !== null && pic.framesHeld !== undefined ? pic.framesHeld : pic.records)
                                 : null;"""),
])

edit("frontend/checks/page_logic_check.js", [
    ("""    check("a coded picture of the settings in force is drawn (1 = shown)", run("persistShown() !== null") ? 1 : 0, 1, 0);
""",
     """    check("a coded picture of the settings in force is drawn (1 = shown)", run("persistShown() !== null") ? 1 : 0, 1, 0);
    // The heading's count (plan Section 81): from a gateway without bit 19 the traces counted; with bit 19 the traces
    // the picture holds, a 64-bit float after the rows touched, the bytes from offset 96.
    run("persistCount()");
    check(`the scope's count without bit 19: the traces counted, 321 ("${elements["scope-persist"].textContent}"; 1 = yes)`,
          elements["scope-persist"].textContent === "persistence of 321 traces" ? 1 : 0, 1, 0);
    {
        const body = code(bytes), buf = new ArrayBuffer(96 + body.length), dv = new DataView(buf);
        new Uint8Array(buf).set(new Uint8Array(picture(W, H, 2, bytes, true, seq), 0, 64));
        dv.setUint32(12, 65536 | (1 << 17) | (1 << 19), true);
        dv.setFloat64(48, 400, true);
        dv.setFloat64(64, 1, true); dv.setFloat64(72, 0, true); dv.setUint32(80, 0, true); dv.setUint32(84, H, true);
        dv.setFloat64(88, 32, true);
        new Uint8Array(buf, 96).set(body);
        deliver(buf);
    }
    run("persistCount()");
    const fh = run("persistFrame");
    check(`the scope's count with bit 19: the traces held, 32 of 400 counted ("${elements["scope-persist"].textContent}"; 1 = yes)`,
          elements["scope-persist"].textContent === "persistence of 32 traces" && fh.records === 400 &&
          fh.framesHeld === 32 && /persistence of 32 traces/.test(elements["scope-persist"].title) ? 1 : 0, 1, 0);
    check("  its bytes read after the count (bytes that differ)",
          Array.from(fh.bytes).reduce((a, v, i) => a + (v !== bytes[i]), 0), 0, 0);
"""),
])
