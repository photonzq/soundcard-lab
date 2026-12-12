"""The coded persistence picture's flag moved from bit 8 to bit 16 (the user's choice): bits 0 to 15 of a binary
message's `flags` are left to what the engine's results carry (the engine's result flags grow upward, RESF_PARTIAL
took bit 8), the gateway's own flags start at bit 16. Gateway, page, page check, contract (Sections 8 and 24.5) and the
review note.

    python flag_bit16.py REPOSITORY_ROOT"""
import sys
from pathlib import Path

root = Path(sys.argv[1])


def edit(rel, pairs):
    p = root / rel
    raw = p.read_bytes().decode("utf-8")
    crlf = "\r\n" in raw
    s = raw.replace("\r\n", "\n")
    for old, new in pairs:
        if new in s:
            continue
        assert s.count(old) == 1, (rel, old[:70])
        s = s.replace(old, new)
    p.write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))
    print("edited", rel)


edit("gateway/src/main_page.cpp", [(
"""// A persistence picture whose bytes are zero-run coded (zero_runs.h; interfaces.md, Section 24.5); a bit above the
// engine's result flags, which the picture's message carries as they are.
constexpr uint32_t FLAG_ZERO_RUNS = 1u << 8;""",
"""// A persistence picture whose bytes are zero-run coded (zero_runs.h; interfaces.md, Section 24.5). The gateway's own
// flags start at bit 16 (Section 8): bits 0 to 15 are left to the engine's result flags, which the picture's message
// carries as they are and which grow upward (RESF_PARTIAL took bit 8).
constexpr uint32_t FLAG_ZERO_RUNS = 1u << 16;""")])

edit("frontend/web/app.js", [(
"""const FLAG_ZERO_RUNS = 256;  // a persistence picture's bytes are zero-run coded (interfaces.md, Section 24.5)""",
"""const FLAG_ZERO_RUNS = 1 << 16;  // a persistence picture's bytes are zero-run coded (interfaces.md, Sections 8, 24.5)""")])

edit("frontend/checks/page_logic_check.js", [
("""        dv.setUint32(12, coded ? 256 : 0, true); dv.setFloat64(16, -0.001, true); dv.setFloat64(24, 0.01 / w, true);""",
 """        dv.setUint32(12, coded ? 65536 : 0, true); dv.setFloat64(16, -0.001, true); dv.setFloat64(24, 0.01 / w, true);"""),
("""    check("a coded picture: flagged (flags & 256), its points W H (1 = yes)",
          (f.flags & 256) && f.points === W * H ? 1 : 0, 1, 0);""",
 """    check("a coded picture: flagged (bit 16, flags & 65536), its points W H (1 = yes)",
          (f.flags & 65536) && f.points === W * H ? 1 : 0, 1, 0);"""),
("""    check("an uncoded picture (no flag 256): its bytes as they came (bytes differing)",""",
 """    check("an uncoded picture (no bit 16): its bytes as they came (bytes differing)","""),
])

edit("notes/framework/interfaces.md", [
("""| 12 | `flags` | 32-bit unsigned | Bit 0: the values are minimum-maximum pairs (`points` is then twice the pixel count); bit 1, spectrum: the last row is the cross-spectrum of the pair (`channels` counts it) |""",
 """| 12 | `flags` | 32-bit unsigned | Bit 0: the values are minimum-maximum pairs (`points` is then twice the pixel count); bit 1, spectrum: the last row is the cross-spectrum of the pair (`channels` counts it). Bits 0 to 15 are for what the engine's results carry (a persistence picture passes the engine's result flags as they are); the gateway's own flags start at bit 16: bit 16, persistence picture, its bytes are zero-run coded (Section 24.5) |"""),
("""64-bit floats), then the bytes. When the header's `flags` has bit 8 (256) set, the bytes are zero-run coded""",
 """64-bit floats), then the bytes. When the header's `flags` has bit 16 (65536) set, the bytes are zero-run coded"""),
])

edit("notes/framework/performance_review.md", [(
"""The gateway codes each picture once for every page and sends it with bit 8 (256) of the frame's flags; a picture whose""",
"""The gateway codes each picture once for every page and sends it with bit 16 (65536) of the frame's flags; a picture whose""")])
